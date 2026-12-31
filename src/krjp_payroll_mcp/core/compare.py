"""Korea vs Japan — total employment cost and employee net for a gross offer.

Combines the verified employee engines (kr_payroll.calc_net_pay, jp_payroll.calc_take_home)
with employer-side statutory contributions on explicitly labelled assumptions
(industrial-accident / workers-comp rates, stability fund, JP retirement reserve).
"""

from __future__ import annotations

import math
from typing import Any

from .jp_payroll import RATES as JP_RATES
from .jp_payroll import calc_take_home
from .kr_payroll import calc_net_pay, calc_social_insurance
from .num import js_round

# Ratios, rates and the FX rate must keep their fractional value.  Only money amounts are
# rounded to whole currency units (P0-1: rounding these to ints produced 1 / 951).
_RATIO_KEYS = {
    "employee_net_rate",
    "net_to_employer_cost",
    "gross_ratio_jp_over_kr",
    "net_ratio_jp_over_kr",
    "jpy_krw_per_100",
    "high_value_ratio",
}
_RATIO_DIGITS = 4


def _round_money(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: _round_money(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_round_money(v, key) for v in value]
    if isinstance(value, float):
        if key in _RATIO_KEYS:
            return round(value, _RATIO_DIGITS)
        if key.endswith("_won") or key.endswith("_jpy") or key.endswith("_krw") or key in (
            "gross_annual",
            "employee_income_tax",
            "employee_social_insurance",
            "employee_net_annual",
            "employee_net_monthly",
            "employer_social_insurance",
            "employer_severance_reserve",
            "employer_total_cost",
        ):
            return js_round(value)
        return round(value, _RATIO_DIGITS)
    return value


def compare_offer(
    *,
    kr_annual_salary_krw: float,
    jp_annual_salary_jpy: float,
    kr_tax_year: int = 2027,
    kr_monthly_meal_allowance_krw: float = 0,
    kr_dependents: int = 1,
    kr_children: int = 0,
    kr_child_tax_credit: bool = False,
    kr_industrial_accident_pct: float = 0.7,
    kr_stability_employment_pct: float = 0.25,
    jp_bonus_pct: float = 0,
    jp_age_bracket: str = "lt40",
    jp_prefecture: int | str | None = "東京都",
    jp_spouse_deduction_jpy: int = 0,
    jp_dependents_general: int = 0,
    jp_dependents_specific: int = 0,
    jp_other_deductions_jpy: float = 0,
    jp_workers_comp_pct: float = 0.3,
    jp_employment_insurance_employer_pct: float = JP_RATES["koyo_employer"],
    jp_childcare_levy_pct: float = 0.36,
    jp_retirement_reserve_pct: float = 0.0,
    jpy_krw_per_100: float | None = None,
) -> dict:
    # ---- Korea ----------------------------------------------------------
    kr = calc_net_pay(
        kr_annual_salary_krw,
        tax_year=kr_tax_year,
        monthly_meal_allowance_krw=kr_monthly_meal_allowance_krw,
        dependents=kr_dependents,
        children=kr_children,
        child_tax_credit=kr_child_tax_credit,
    )
    kr_si = calc_social_insurance(
        kr["monthly_base_won"],
        tax_year=kr_tax_year,
        industrial_accident_pct=kr_industrial_accident_pct,
        stability_employment_pct=kr_stability_employment_pct,
    )
    kr_employer_si_annual = kr_si["employer"]["total_won"] * 12
    kr_severance_reserve = kr["salary_won"] / 12 if kr["salary_won"] > 0 else 0.0
    kr_employer_cost = kr["salary_won"] + kr_employer_si_annual + kr_severance_reserve

    # ---- Japan ----------------------------------------------------------
    jp = calc_take_home(
        annual_salary_jpy=jp_annual_salary_jpy,
        bonus_pct=jp_bonus_pct,
        age_bracket=jp_age_bracket,
        prefecture=jp_prefecture,
        spouse_deduction_jpy=jp_spouse_deduction_jpy,
        dependents_general=jp_dependents_general,
        dependents_specific=jp_dependents_specific,
        other_deductions_jpy=jp_other_deductions_jpy,
    )
    soc = jp["social_insurance"]
    jp_employer_matched = (
        soc["health_insurance_jpy"]
        + soc["childcare_support_jpy"]
        + soc["long_term_care_jpy"]
        + soc["employees_pension_jpy"]
    )
    jp_employer_employment = jp["annual_salary_jpy"] * jp_employment_insurance_employer_pct / 100
    jp_employer_workers_comp = jp["annual_salary_jpy"] * jp_workers_comp_pct / 100
    # 子ども・子育て拠出金 — employer-only, 0.36% of the 厚生年金 standard remuneration.
    jp_employer_childcare_levy = (
        soc.get("pension_standard_remuneration_jpy", 0.0) * jp_childcare_levy_pct / 100
    )
    jp_retirement_reserve = jp["annual_salary_jpy"] * jp_retirement_reserve_pct / 100
    jp_employer_si = (
        jp_employer_matched
        + jp_employer_employment
        + jp_employer_workers_comp
        + jp_employer_childcare_levy
    )
    jp_employer_cost = jp["annual_salary_jpy"] + jp_employer_si + jp_retirement_reserve

    kr_side = {
        "currency": "KRW",
        "basis_year": kr_tax_year,
        "gross_annual": kr["salary_won"],
        "employee_income_tax": kr["income_tax_annual_won"] + kr["local_income_tax_annual_won"],
        "employee_social_insurance": (
            kr["np_monthly_won"] + kr["health_monthly_won"] + kr["ltc_monthly_won"] + kr["employment_monthly_won"]
        )
        * 12,
        "employee_net_annual": kr["annual_net_pay_won"],
        "employee_net_monthly": kr["monthly_net_pay_won"],
        "employee_net_rate": kr["annual_net_pay_won"] / kr["salary_won"] if kr["salary_won"] > 0 else 0.0,
        "employer_social_insurance": kr_employer_si_annual,
        "employer_severance_reserve": kr_severance_reserve,
        "employer_total_cost": kr_employer_cost,
        "net_to_employer_cost": kr["annual_net_pay_won"] / kr_employer_cost if kr_employer_cost > 0 else 0.0,
        "employer_breakdown": kr_si["employer"],
    }
    jp_side = {
        "currency": "JPY",
        "basis_year": 2026,
        "basis_label": "令和8年 (2026)",
        "gross_annual": jp["annual_salary_jpy"],
        "employee_income_tax": jp["income_tax_total_jpy"] + jp["resident_tax_total_jpy"],
        "employee_social_insurance": soc["total_jpy"],
        "employee_net_annual": jp["take_home_annual_jpy"],
        "employee_net_monthly": jp["take_home_monthly_jpy"],
        "employee_net_rate": jp["net_rate"],
        "employer_social_insurance": jp_employer_si,
        "employer_retirement_reserve": jp_retirement_reserve,
        "employer_total_cost": jp_employer_cost,
        "net_to_employer_cost": jp["take_home_annual_jpy"] / jp_employer_cost if jp_employer_cost > 0 else 0.0,
        "employer_breakdown": {
            "matched_health_childcare_ltc_pension_jpy": jp_employer_matched,
            "employment_insurance_employer_jpy": jp_employer_employment,
            "workers_comp_jpy": jp_employer_workers_comp,
            "childcare_levy_employer_jpy": jp_employer_childcare_levy,
        },
        "prefecture": soc["prefecture"],
    }

    comparison: dict = {}
    if jpy_krw_per_100 is not None:
        rate = float(jpy_krw_per_100)
        if not math.isfinite(rate) or rate <= 0 or rate >= 100_000:
            raise ValueError("jpy_krw_per_100 must be a finite number between 0 and 100000 (KRW per 100 JPY)")
        jp_in_krw = {
            "gross_annual_krw": jp_side["gross_annual"] * rate / 100,
            "employee_net_annual_krw": jp_side["employee_net_annual"] * rate / 100,
            "employer_total_cost_krw": jp_side["employer_total_cost"] * rate / 100,
        }
        comparison = {
            "jpy_krw_per_100": rate,
            "jp_in_krw": jp_in_krw,
            "gross_ratio_jp_over_kr": (jp_in_krw["gross_annual_krw"] / kr_side["gross_annual"])
            if kr_side["gross_annual"] > 0
            else None,
            "net_ratio_jp_over_kr": (jp_in_krw["employee_net_annual_krw"] / kr_side["employee_net_annual"])
            if kr_side["employee_net_annual"] > 0
            else None,
        }

    return {
        "kr": _round_money(kr_side),
        "jp": _round_money(jp_side),
        "comparison": _round_money(comparison),
        "assumptions": [
            f"KR employer: 4대보험 employer share + 고용안정·직업능력개발 {kr_stability_employment_pct}% + 산재 {kr_industrial_accident_pct}% (industry-specific input) + 퇴직급여 충당 1/12 of annual salary (simplified; the severance tool uses the statutory average-wage formula)",
            f"JP employer: 50/50 split of health/childcare/ltc/pension + 子ども・子育て拠出金 {jp_childcare_levy_pct}% of standard remuneration + 雇用保険 employer {jp_employment_insurance_employer_pct}% + 労災 {jp_workers_comp_pct}% (industry-specific input) + retirement reserve {jp_retirement_reserve_pct}% (not statutory)",
            "KR employee tax is the annualised settlement estimate from kr_net_pay (not the monthly NTS withholding table); JP uses 令和8年 (2026) rates (health/prefecture rates 令和8年度)",
        ],
    }
