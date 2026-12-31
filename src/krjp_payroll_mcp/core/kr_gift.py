"""South Korea — gift tax (증여세), 2026 rules.

Ported 1:1 from the hub's gift-tax calculator.

Basis: 상속세 및 증여세법 제53조 (증여재산공제), 제47조 제2항 (10년 합산),
제53조의2 (혼인·출산 증여재산공제 — 직계존속으로부터 받은 증여에만 적용),
제56조 (세율), 제55조 제2항 (과세최저한), 제57조 (세대생략 할증 과세),
제69조 (신고세액공제).
"""

from __future__ import annotations

import math

from .num import js_round

DEDUCTION = {
    "spouse": 600_000_000,
    "ancestor": 50_000_000,
    "ancestor_minor": 20_000_000,
    "descendant": 50_000_000,
    "relative": 10_000_000,
    "none": 0,
}
MARRIAGE_CAP = 100_000_000
TAX_MIN_BASE = 500_000

BRACKETS = [
    (100_000_000, 0.10, 0),
    (500_000_000, 0.20, 10_000_000),
    (1_000_000_000, 0.30, 60_000_000),
    (3_000_000_000, 0.40, 160_000_000),
    (math.inf, 0.50, 460_000_000),
]


def bracket(base: float) -> tuple[float, float, float]:
    for limit, rate, nu in BRACKETS:
        if base <= limit:
            return limit, rate, nu
    return BRACKETS[-1]


def calc_tax(base: float) -> int:
    if base <= 0:
        return 0
    _, rate, nu = bracket(base)
    return max(0, js_round(base * rate - nu))


def deduction_limit(relation: str, minor: bool) -> float:
    if relation == "ancestor":
        return DEDUCTION["ancestor_minor"] if minor else DEDUCTION["ancestor"]
    if relation not in DEDUCTION:
        raise ValueError("relation must be one of spouse, ancestor, descendant, relative, none")
    return DEDUCTION[relation]


def compute_gift_tax(
    *,
    relation: str,
    gift_amount: float,
    minor: bool = False,
    generation_skip: bool = False,
    debt: float = 0,
    marriage_gift_used: float = 0,
    prior_gift: float = 0,
    prior_deduction_used: float = 0,
    prior_tax_base: float = 0,
    prior_tax_paid: float = 0,
    filed_on_time: bool = False,
) -> dict:
    limit = deduction_limit(relation, minor)
    prior_counts = prior_gift >= 10_000_000
    prior_add = prior_gift if prior_counts else 0

    gift_net = max(0.0, gift_amount - debt)
    tax_value = gift_net + prior_add

    available = max(0.0, limit - prior_deduction_used)
    deduction = min(tax_value, available)

    # 혼인·출산 증여재산공제(제53조의2)는 직계존속(부모·조부모)이 증여하는 경우에만 적용된다.
    marriage_eligible = relation == "ancestor"
    marriage_room = max(0.0, tax_value - deduction)
    marriage = (
        min(min(marriage_gift_used, MARRIAGE_CAP), marriage_room) if marriage_eligible else 0.0
    )

    base = max(0.0, tax_value - deduction - marriage)
    calculated = calc_tax(base)

    skip_rate = 0.0
    skip_amount = 0
    if generation_skip and relation == "ancestor":
        skip_rate = 0.40 if (minor and gift_net + prior_add > 2_000_000_000) else 0.30
        skip_amount = js_round(calculated * skip_rate)

    before_paid = calculated + skip_amount
    paid_credit = 0
    if prior_counts and prior_tax_paid > 0 and base > 0:
        ratio = min(1.0, prior_tax_base / base) if prior_tax_base > 0 else 0.0
        paid_credit = js_round(min(prior_tax_paid, calculated * ratio))

    after_paid = max(0.0, before_paid - paid_credit)
    filing_credit = js_round(after_paid * 0.03) if filed_on_time else 0
    payable = max(0.0, after_paid - filing_credit)
    if base < TAX_MIN_BASE:
        payable = 0
    payable = math.floor(payable / 10) * 10

    _, rate, nu = bracket(base)
    return {
        "deduction_limit_won": limit,
        "prior_gift_counted": prior_counts,
        "prior_gift_added_won": prior_add,
        "net_gifted_value_won": gift_net,
        "taxable_value_won": tax_value,
        "remaining_deduction_won": available,
        "deduction_applied_won": deduction,
        "marriage_gift_deduction_won": marriage,
        "marriage_deduction_eligible": marriage_eligible,
        "marriage_gift_requested_won": max(0.0, min(marriage_gift_used, MARRIAGE_CAP)),
        "tax_base_won": base,
        "bracket_rate": rate,
        "bracket_quick_deduction_won": nu,
        "calculated_tax_won": calculated,
        "generation_skip_rate": skip_rate,
        "generation_skip_surcharge_won": skip_amount,
        "prior_tax_credit_won": paid_credit,
        "filing_credit_won": filing_credit,
        "payable_tax_won": payable,
        "effective_rate": payable / gift_amount if gift_amount > 0 else 0.0,
        "below_tax_minimum": base < TAX_MIN_BASE,
    }
