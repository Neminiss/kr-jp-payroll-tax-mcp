"""South Korea — inheritance tax (상속세), 2026 rules.

Ported 1:1 from the hub's inheritance-tax calculator.

Basis: 상속세 및 증여세법 제22조 (기초공제·인적공제·일괄공제), 제21조 (배우자공제),
제20조의2 (금융재산공제), 제23조의2 (동거주택 상속공제), 제56조 (세율),
제69조 (신고세액공제), 제27조 (과세최저한).
"""

from __future__ import annotations

import math

EOK = 100_000_000

BRACKETS = [
    (100_000_000, 0.10, 0),
    (500_000_000, 0.20, 10_000_000),
    (1_000_000_000, 0.30, 60_000_000),
    (3_000_000_000, 0.40, 160_000_000),
    (math.inf, 0.50, 460_000_000),
]


def gross_tax(base: float) -> float:
    if not base > 0:
        return 0.0
    for cap, rate, cut in BRACKETS:
        if base <= cap:
            return max(0.0, base * rate - cut)
    return 0.0


def finance_deduction(net: float) -> float:
    if not net > 0:
        return 0.0
    if net <= 20_000_000:
        return net
    if net <= 100_000_000:
        return net * 0.20
    return 20_000_000


def spouse_share(children: int) -> float:
    return 1.5 / (children + 1.5)


def compute_inheritance_tax(
    *,
    estate: float,
    debt: float = 0,
    prior_gift: float = 0,
    gift_tax_paid: float = 0,
    financial_assets: float = 0,
    children: int = 0,
    minor_children: int = 0,
    youngest_minor_age: int = 0,
    elderly_dependents: int = 0,
    has_spouse: bool = False,
    spouse_inherited: float = 0,
    cohabiting_house: float = 0,
    generation_skip: bool = False,
) -> dict:
    estate = max(0.0, estate)
    debt = max(0.0, debt)
    prior_gift = max(0.0, prior_gift)
    gift_tax_paid = max(0.0, gift_tax_paid)

    after_debt = max(0.0, estate - debt)
    taxable_estate = after_debt + prior_gift

    basic = 2 * EOK
    children_ded = children * 50_000_000
    minor_ded = 0.0
    if minor_children > 0:
        remain = max(0, 19 - youngest_minor_age)
        minor_ded = minor_children * 10_000_000 * remain
    elder_ded = elderly_dependents * 50_000_000
    personal = basic + children_ded + minor_ded + elder_ded

    lump_sum = 5 * EOK
    spouse_only = has_spouse and children == 0 and elderly_dependents == 0
    if spouse_only:
        base_ded = personal
        base_mode = "배우자 단독 — 일괄공제 불가(인적공제만)"
    elif personal >= lump_sum:
        base_ded = personal
        base_mode = "인적공제 합계가 일괄공제보다 큼"
    else:
        base_ded = lump_sum
        base_mode = "일괄공제 5억원 적용"

    fin_ded = min(finance_deduction(financial_assets), taxable_estate)
    house_ded = min(cohabiting_house, 6 * EOK)

    spouse_ded = 0.0
    spouse_limit = 0.0
    spouse_got = 0.0
    share = 0.0
    if has_spouse:
        share = spouse_share(children)
        spouse_limit = min(30 * EOK, after_debt * share)
        spouse_got = spouse_inherited if spouse_inherited > 0 else after_debt * share
        if spouse_got <= 0 or spouse_got < 5 * EOK:
            spouse_ded = 5 * EOK
        else:
            spouse_ded = min(spouse_got, spouse_limit)
        spouse_ded = min(spouse_ded, taxable_estate)

    total_ded = min(base_ded + fin_ded + house_ded + spouse_ded, taxable_estate)
    tax_base = max(0.0, taxable_estate - total_ded)

    gross = gross_tax(tax_base)
    if gross < 500_000:
        gross = 0.0

    surcharge = gross * 0.30 if (generation_skip and gross > 0) else 0.0

    gift_credit = min(gift_tax_paid, gross + surcharge)
    after_gift = max(0.0, gross + surcharge - gift_credit)
    report_credit = after_gift * 0.03
    final_tax = max(0.0, after_gift - report_credit)
    final_tax = math.floor(final_tax / 10) * 10

    return {
        "estate_won": estate,
        "debt_won": debt,
        "prior_gift_added_won": prior_gift,
        "taxable_estate_won": taxable_estate,
        "basic_deduction_won": basic,
        "children_deduction_won": children_ded,
        "minor_deduction_won": minor_ded,
        "elderly_deduction_won": elder_ded,
        "personal_deductions_won": personal,
        "base_deduction_won": base_ded,
        "base_deduction_mode": base_mode,
        "spouse_only": spouse_only,
        "lump_sum_deduction_won": lump_sum,
        "finance_deduction_won": fin_ded,
        "house_deduction_won": house_ded,
        "spouse_deduction_won": spouse_ded,
        "spouse_deduction_limit_won": spouse_limit,
        "spouse_inherited_won": spouse_got,
        "spouse_legal_share": share,
        "total_deduction_won": total_ded,
        "tax_base_won": tax_base,
        "gross_tax_won": gross,
        "generation_skip_surcharge_won": surcharge,
        "gift_tax_credit_won": gift_credit,
        "filing_credit_won": report_credit,
        "final_tax_won": final_tax,
        "effective_rate": final_tax / estate if estate > 0 else 0.0,
    }
