"""South Korea — inheritance tax (상속세), 2026–2027 rules.

Based on the 상속세 및 증여세법 (법률 제22150호, 2027-01-01 시행):
제18조 (기초공제), 제19조 (배우자 상속공제), 제20조 (그 밖의 인적공제 — 자녀·미성년자·연로자),
제21조 (일괄공제), 제22조 (금융재산 상속공제), 제23조의2 (동거주택 상속공제),
제24조 (공제 적용의 한도), 제25조 (과세표준 및 과세최저한), 제26조 (세율),
제27조 (세대생략 할증), 제69조 (신고세액공제).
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
    """금융재산 상속공제 (상증세법 제22조).

    순금융재산 2,000만원 이하: 전액 / 2,000만원 초과: max(순금융재산×20%, 2,000만원),
    상한 2억원.  (The former code reversed the brackets and capped at 20M.)
    """
    if not net > 0:
        return 0.0
    if net <= 20_000_000:
        return net
    return min(max(net * 0.20, 20_000_000), 200_000_000)


def spouse_share(children: int) -> float:
    return 1.5 / (children + 1.5)


def compute_inheritance_tax(
    *,
    estate: float,
    debt: float = 0,
    prior_gift: float = 0,
    gift_tax_paid: float = 0,
    prior_gift_deduction: float = 0,
    financial_assets: float = 0,
    children: int = 0,
    minor_children: int = 0,
    youngest_minor_age: int = 0,
    minor_children_ages: list[int] | None = None,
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
    prior_gift_deduction = max(0.0, prior_gift_deduction)

    after_debt = max(0.0, estate - debt)
    taxable_estate = after_debt + prior_gift

    basic = 2 * EOK
    children_ded = children * 50_000_000
    if minor_children_ages:
        ages = [int(a) for a in minor_children_ages if 0 <= int(a) <= 18]
        minor_count = len(ages)
        # 상증세법 제20조: 미성년 자녀 1명당 1,000만원 × (19 − 나이)
        minor_ded = float(sum(10_000_000 * (19 - age) for age in ages))
        minor_basis = "per_child_ages"
        youngest = min(ages) if ages else 0
    else:
        minor_count = minor_children
        youngest = youngest_minor_age
        remain = max(0, 19 - youngest_minor_age)
        minor_ded = minor_children * 10_000_000 * remain
        minor_basis = "youngest_age_approximation" if minor_children > 0 else "none"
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

    # 상증세법 제24조 공제 적용의 한도: 과세가액 − (가산한 사전증여재산 − 그 증여에 대한
    # 증여재산공제). 제3호 한도는 상속세 과세가액이 5억원을 초과할 때만 적용한다.
    prior_gift_added_net = max(0.0, prior_gift - prior_gift_deduction)
    if taxable_estate > 5 * EOK:
        deduction_cap = max(0.0, taxable_estate - prior_gift_added_net)
    else:
        deduction_cap = taxable_estate
    deduction_cap = min(deduction_cap, taxable_estate)

    total_ded = min(base_ded + fin_ded + house_ded + spouse_ded, deduction_cap)
    tax_base = max(0.0, taxable_estate - total_ded)

    # 상증세법 제25조 제2항: 과세표준이 50만원 미만이면 부과하지 않는다.
    below_tax_minimum = tax_base < 500_000
    gross = 0.0 if below_tax_minimum else gross_tax(tax_base)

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
        "prior_gift_deduction_won": min(prior_gift_deduction, prior_gift),
        "taxable_estate_won": taxable_estate,
        "basic_deduction_won": basic,
        "children_deduction_won": children_ded,
        "minor_deduction_won": minor_ded,
        "minor_children_count": minor_count,
        "minor_deduction_basis": minor_basis,
        "youngest_minor_age": youngest,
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
        "deduction_cap_won": deduction_cap,
        "total_deduction_won": total_ded,
        "tax_base_won": tax_base,
        "below_tax_minimum": below_tax_minimum,
        "gross_tax_won": gross,
        "generation_skip_surcharge_won": surcharge,
        "gift_tax_credit_won": gift_credit,
        "filing_credit_won": report_credit,
        "final_tax_won": final_tax,
        "effective_rate": final_tax / estate if estate > 0 else 0.0,
    }
