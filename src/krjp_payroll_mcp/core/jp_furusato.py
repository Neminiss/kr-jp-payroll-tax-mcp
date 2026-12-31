"""Japan — ふるさと納税 donation limit (控除上限額) for 令和8年 (2026) income.

Ported 1:1 from the hub's JP furusato-tax calculator.

Basis: 地方税法第37条・第314条の6 (調整控除), 総務省 ふるさと納税の控除限度額
(所得割額 × 20% ÷ (90% − 所得税の限界税率 × 1.021) + 2,000円),
令和8年分 所得税の速算表・給与所得控除・基礎控除 (104万/67万/62万円).
"""

from __future__ import annotations

import math

from .jp_payroll import basic_deduction_income, resident_basic_deduction
from .num import clamp

RULES = {
    "salary_deduction_min": 740_000,
    "social_rate": 0.15,
    "spouse_inc": 380_000,
    "spouse_res": 330_000,
    "general_inc": 380_000,
    "general_res": 330_000,
    "specific_inc": 630_000,
    "specific_res": 450_000,
    "base_res": 430_000,
    "human_diff_base": 50_000,
    "human_diff_spouse": 50_000,
    "human_diff_general": 50_000,
    "human_diff_specific": 180_000,
    "fukko": 1.021,
    "resident_rate": 0.10,
    "self_share": 2_000,
}

INCOME_TAX_BRACKETS = [
    (1_950_000, 0.05),
    (3_300_000, 0.10),
    (6_950_000, 0.20),
    (9_000_000, 0.23),
    (18_000_000, 0.33),
    (40_000_000, 0.40),
    (math.inf, 0.45),
]


def salary_income(salary: float) -> float:
    if not salary > 0:
        return 0.0
    if salary < 741_000:
        return 0.0
    if salary < 2_200_000:
        return max(0.0, salary - 740_000)
    if salary <= 3_600_000:
        return salary - (salary * 0.30 + 80_000)
    if salary <= 6_600_000:
        return salary - (salary * 0.20 + 440_000)
    if salary <= 8_500_000:
        return salary - (salary * 0.10 + 1_100_000)
    return salary - 1_950_000


def income_base_deduction(total_income: float) -> float:
    """Shared with jp_payroll (令和8年分 基礎控除, 2,350万円超は逓減)."""
    return basic_deduction_income(total_income)


def resident_base_deduction(total_income: float) -> float:
    """Shared with jp_payroll (住民税 基礎控除, 2,400万円超は逓減)."""
    return resident_basic_deduction(total_income)


def income_tax_rate(taxable: float) -> float:
    for cap, rate in INCOME_TAX_BRACKETS:
        if taxable < cap:
            return rate
    return 0.45


def compute_furusato_limit(
    *,
    annual_salary_jpy: float,
    spouse: bool = False,
    dependents_general: int = 0,
    dependents_specific: int = 0,
    other_deductions_jpy: float = 0,
    donation_jpy: float | None = None,
) -> dict:
    salary = max(0.0, float(annual_salary_jpy))
    income = salary_income(salary)
    deduction = max(0.0, salary - income)
    social = salary * RULES["social_rate"]

    spouse = bool(spouse)
    spouse_inc = RULES["spouse_inc"] if spouse else 0
    spouse_res = RULES["spouse_res"] if spouse else 0
    general = int(clamp(round(dependents_general), 0, 5))
    specific = int(clamp(round(dependents_specific), 0, 5))
    general_inc = general * RULES["general_inc"]
    general_res = general * RULES["general_res"]
    specific_inc = specific * RULES["specific_inc"]
    specific_res = specific * RULES["specific_res"]
    other = max(0.0, float(other_deductions_jpy))

    base_inc = income_base_deduction(income)
    base_res = resident_base_deduction(income)

    income_taxable_raw = income - social - spouse_inc - general_inc - specific_inc - base_inc - other
    income_taxable = max(0.0, math.floor(income_taxable_raw / 1000) * 1000)

    resident_taxable_raw = income - social - spouse_res - general_res - specific_res - base_res - other
    resident_taxable = max(0.0, math.floor(resident_taxable_raw / 1000) * 1000)

    rate_adjustment = (
        RULES["human_diff_base"]
        + max(0.0, base_inc - 480_000)
        + (RULES["human_diff_spouse"] if spouse else 0)
        + general * RULES["human_diff_general"]
        + specific * RULES["human_diff_specific"]
    )
    rate_base = max(0.0, resident_taxable - rate_adjustment)
    tax_rate = income_tax_rate(rate_base)

    human_diff = (
        RULES["human_diff_base"]
        + (RULES["human_diff_spouse"] if spouse else 0)
        + general * RULES["human_diff_general"]
        + specific * RULES["human_diff_specific"]
    )
    if resident_taxable <= 2_000_000:
        adjustment = min(human_diff, resident_taxable) * 0.05
    else:
        adjustment = max(2_500, (human_diff - max(0.0, resident_taxable - 2_000_000)) * 0.05)
    adjustment = min(adjustment, resident_taxable * RULES["resident_rate"])
    levy_before = resident_taxable * RULES["resident_rate"]
    levy = max(0.0, levy_before - adjustment)

    special_rate = 0.90 - tax_rate * RULES["fukko"]
    limit_raw = RULES["self_share"] + levy * 0.20 / special_rate if levy > 0 else 0.0
    limit = math.floor(limit_raw / 1000) * 1000

    entered = donation_jpy is not None
    if entered:
        try:
            donation = float(donation_jpy)
        except (OverflowError, ValueError, TypeError) as exc:
            raise ValueError("donation_jpy must be a finite number up to 1e11") from exc
        if not math.isfinite(donation) or donation < 0 or donation > 1e11:
            raise ValueError("donation_jpy must be between 0 and 1e11 (100 billion yen)")
    else:
        donation = float(limit)
    base = max(0.0, donation - RULES["self_share"])
    income_part = base * tax_rate * RULES["fukko"]
    resident_basic = base * RULES["resident_rate"]
    resident_special_raw = base * special_rate
    resident_special_cap = levy * 0.20
    resident_special = min(resident_special_raw, resident_special_cap)
    total_deduction = income_part + resident_basic + resident_special
    self_cost = donation - total_deduction

    return {
        "annual_salary_jpy": salary,
        "salary_income_jpy": income,
        "salary_deduction_jpy": deduction,
        "social_insurance_estimate_jpy": social,
        "income_base_deduction_jpy": base_inc,
        "resident_base_deduction_jpy": base_res,
        "income_taxable_jpy": income_taxable,
        "resident_taxable_jpy": resident_taxable,
        "marginal_income_tax_rate": tax_rate,
        "resident_income_levy_jpy": levy,
        "donation_limit_jpy": limit,
        "donation_used_jpy": donation,
        "donation_entered": entered,
        "income_tax_deduction_jpy": income_part,
        "resident_basic_deduction_jpy": resident_basic,
        "resident_special_deduction_jpy": resident_special,
        "total_deduction_jpy": total_deduction,
        "self_cost_jpy": self_cost,
    }
