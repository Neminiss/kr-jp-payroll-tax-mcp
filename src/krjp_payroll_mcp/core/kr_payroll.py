"""South Korea — employee take-home pay and the four social insurances.

Ported from the 절세ETF허브 salary-net / four-insurance calculators (2026 rules) and
updated for the rates confirmed for 2027:

* National Pension: employee/employer 4.75% (2026) -> 5.00% (2027), law 20903 (2025-04-02),
  base income monthly cap 6,590,000 / floor 410,000 (2026-07-01 ~ 2027-06-30).
* Health insurance: 7.19% total (employee 3.595%) — 2027 frozen (보건복지부 2026-09-08).
* Long-term care: 13.14% of health premium (2026) -> 13.90% (2027, 영 제37003호, 2027-01-01).
* Employment insurance (unemployment benefit part): 1.8% total (employee 0.9%, 2026)
  -> 2.0% total (employee 1.0%, 대통령령 제37053호, 2027-01-01).
* Income tax is an annualised year-end settlement estimate.  It compares the two legal
  routes and keeps the one that costs less (P1-1):
    (a) 보험료 특별소득공제 (소득세법 제52조) for the employee's health / long-term-care /
        employment insurance premiums - no 표준세액공제 in that case (제59조의4), or
    (b) no insurance deduction + 표준세액공제 130,000원.
* Child tax credit (소득세법 제59조의2①3호): 1 child 250,000 / 2 children 550,000 /
  3 or more 550,000 + 400,000 for each child over 2 (amended 2026-04-21, in force for
  tax year 2027; tax year 2026 uses the former 300,000 per child over 2).
"""

from __future__ import annotations

from .num import clamp

NP_MIN_MONTHLY = 410_000
NP_MAX_MONTHLY = 6_590_000

MIN_WAGE_HOURLY = {2026: 10_320, 2027: 10_700}

KR_RATES: dict[int, dict[str, float]] = {
    2026: {
        "np": 0.0475,
        "health_emp": 0.03595,
        "ltc_ratio": 0.1314,
        "employment_emp": 0.009,
        "employment_employer_unemployment": 0.009,
    },
    2027: {
        "np": 0.05,
        "health_emp": 0.03595,
        "ltc_ratio": 0.1390,
        "employment_emp": 0.010,
        "employment_employer_unemployment": 0.010,
    },
}

SUPPORTED_KR_YEARS = tuple(sorted(KR_RATES))


def _rates(tax_year: int) -> dict[str, float]:
    if tax_year not in KR_RATES:
        raise ValueError(
            f"tax_year {tax_year} is not supported; choose one of {list(SUPPORTED_KR_YEARS)}"
        )
    return KR_RATES[tax_year]


def labor_deduction(gross: float) -> float:
    """Earned-income deduction (소득세법 제47조) — annual gross income."""
    if gross <= 5_000_000:
        d = gross * 0.70
    elif gross <= 15_000_000:
        d = 3_500_000 + (gross - 5_000_000) * 0.40
    elif gross <= 45_000_000:
        d = 7_500_000 + (gross - 15_000_000) * 0.15
    elif gross <= 100_000_000:
        d = 12_000_000 + (gross - 45_000_000) * 0.05
    else:
        d = 14_750_000 + (gross - 100_000_000) * 0.02
    return min(d, 20_000_000)


def base_tax(taxable: float) -> float:
    """Income tax brackets (소득세법 제55조), 2023~ structure."""
    if taxable <= 0:
        return 0.0
    if taxable <= 14_000_000:
        return taxable * 0.06
    if taxable <= 50_000_000:
        return 840_000 + (taxable - 14_000_000) * 0.15
    if taxable <= 88_000_000:
        return 6_240_000 + (taxable - 50_000_000) * 0.24
    if taxable <= 150_000_000:
        return 15_360_000 + (taxable - 88_000_000) * 0.35
    if taxable <= 300_000_000:
        return 37_060_000 + (taxable - 150_000_000) * 0.38
    if taxable <= 500_000_000:
        return 94_060_000 + (taxable - 300_000_000) * 0.40
    if taxable <= 1_000_000_000:
        return 174_060_000 + (taxable - 500_000_000) * 0.42
    return 384_060_000 + (taxable - 1_000_000_000) * 0.45


def tax_credit_limit(gross: float) -> float:
    """Earned-income tax credit cap (소득세법 제59조의2)."""
    if gross <= 33_000_000:
        return 740_000
    if gross <= 70_000_000:
        return max(660_000, 740_000 - (gross - 33_000_000) * 0.008)
    if gross <= 120_000_000:
        return max(500_000, 660_000 - (gross - 70_000_000) * 0.5)
    return max(200_000, 500_000 - (gross - 120_000_000) * 0.5)


def child_credit(children: int, tax_year: int = 2027) -> float:
    """소득세법 제59조의2①3호 자녀세액공제.

    3명 이상: 연 55만원 + 2명을 초과하는 1명당 연 40만원 (2026-04-21 개정, 2027 귀속분부터).
    2026 귀속분은 종전 30만원.
    """
    if children <= 0:
        return 0
    if children == 1:
        return 250_000
    if children == 2:
        return 550_000
    per_child = 400_000 if tax_year >= 2027 else 300_000
    return 550_000 + (children - 2) * per_child


def calc_net_pay(
    salary_won: float,
    *,
    tax_year: int = 2027,
    monthly_meal_allowance_krw: float = 0,
    dependents: int = 1,
    children: int = 0,
    child_tax_credit: bool = False,
) -> dict:
    """Annualised net-pay estimate for a Korean employee (see module docstring)."""
    rates = _rates(tax_year)
    salary_won = max(0.0, float(salary_won))

    meal_monthly = clamp(float(monthly_meal_allowance_krw), 0, 1_000_000)
    meal_free = min(meal_monthly, 200_000) * 12
    meal_taxable = max(0.0, meal_monthly - 200_000) * 12

    gross = max(0.0, salary_won - meal_free)
    monthly_pay = salary_won / 12
    monthly_base = gross / 12

    np_base = clamp(monthly_base, NP_MIN_MONTHLY, NP_MAX_MONTHLY)
    np = np_base * rates["np"] if monthly_base > 0 else 0.0
    health = monthly_base * rates["health_emp"] if monthly_base > 0 else 0.0
    ltc = health * rates["ltc_ratio"]
    emp = monthly_base * rates["employment_emp"] if monthly_base > 0 else 0.0

    deduction = labor_deduction(gross)
    personal = 1_500_000 * max(1, int(dependents))
    np_annual = np * 12
    base_taxable = max(0.0, gross - deduction - personal - np_annual)
    child = child_credit(int(children), tax_year) if child_tax_credit else 0

    def _earned_credit(calc: float) -> tuple[float, float]:
        raw = calc * 0.55 if calc <= 1_300_000 else 715_000 + (calc - 1_300_000) * 0.30
        return raw, min(raw, tax_credit_limit(gross))

    # (a) insurance-premium special income deduction (소득세법 제52조) — 표준세액공제 불가
    insurance_annual = (health + ltc + emp) * 12
    taxable_insurance = max(0.0, base_taxable - insurance_annual)
    calc_tax_insurance = base_tax(taxable_insurance)
    credit_raw_ins, credit_ins = _earned_credit(calc_tax_insurance)
    decided_insurance = max(0.0, calc_tax_insurance - (credit_ins + child))

    # (b) no special income deduction, with 표준세액공제 130,000원
    calc_tax_standard = base_tax(base_taxable)
    credit_raw_std, credit_std = _earned_credit(calc_tax_standard)
    standard_credit = 130_000
    decided_standard = max(0.0, calc_tax_standard - (credit_std + standard_credit + child))

    if decided_insurance < decided_standard:
        method = "insurance_special_deduction"
        special_insurance_deduction = insurance_annual
        taxable = taxable_insurance
        calc_tax = calc_tax_insurance
        credit_raw, credit = credit_raw_ins, credit_ins
        standard_applied = 0
        credit_total = credit + child
        decided = decided_insurance
    else:
        method = "standard_tax_credit"
        special_insurance_deduction = 0.0
        taxable = base_taxable
        calc_tax = calc_tax_standard
        credit_raw, credit = credit_raw_std, credit_std
        standard_applied = standard_credit
        credit_total = credit + standard_applied + child
        decided = decided_standard
    local = decided * 0.1

    month_income_tax = decided / 12
    month_local = local / 12
    month_deduction = np + health + ltc + emp + month_income_tax + month_local
    net = monthly_pay - month_deduction

    return {
        "salary_won": salary_won,
        "taxable_gross_won": gross,
        "meal_tax_free_annual_won": meal_free,
        "meal_taxable_annual_won": meal_taxable,
        "monthly_pay_won": monthly_pay,
        "monthly_base_won": monthly_base,
        "np_base_monthly_won": np_base,
        "np_monthly_won": np,
        "health_monthly_won": health,
        "ltc_monthly_won": ltc,
        "employment_monthly_won": emp,
        "labor_deduction_won": deduction,
        "personal_deduction_won": personal,
        "np_deduction_annual_won": np_annual,
        "insurance_premiums_annual_won": insurance_annual,
        "special_insurance_deduction_won": special_insurance_deduction,
        "deduction_method": method,
        "taxable_income_won": taxable,
        "calculated_tax_won": calc_tax,
        "earned_credit_raw_won": credit_raw,
        "earned_credit_won": credit,
        "standard_credit_won": standard_applied,
        "child_credit_won": child,
        "credit_total_won": credit_total,
        "income_tax_annual_won": decided,
        "local_income_tax_annual_won": local,
        "income_tax_monthly_won": month_income_tax,
        "local_income_tax_monthly_won": month_local,
        "monthly_deduction_won": month_deduction,
        "monthly_net_pay_won": net,
        "annual_deduction_won": month_deduction * 12,
        "annual_net_pay_won": net * 12,
        "effective_deduction_rate": (
            (np * 12 + health * 12 + ltc * 12 + emp * 12 + decided + local) / salary_won
            if salary_won > 0
            else 0.0
        ),
        "rates": dict(rates),
    }


def calc_social_insurance(
    monthly_gross_krw: float,
    *,
    tax_year: int = 2027,
    industrial_accident_pct: float = 0.7,
    stability_employment_pct: float = 0.25,
) -> dict:
    """The four insurances (and optional employer-only items) for one month of wages.

    ``industrial_accident_pct`` (산재보험) and ``stability_employment_pct``
    (고용안정·직업능력개발사업, employers under 150 workers: 0.25%) are employer-only and
    industry/size dependent; the defaults are common values and are labelled as
    assumptions in the response.
    """
    rates = _rates(tax_year)
    monthly = max(0.0, float(monthly_gross_krw))
    np_base = clamp(monthly, NP_MIN_MONTHLY, NP_MAX_MONTHLY)

    np = np_base * rates["np"] if monthly > 0 else 0.0
    health = monthly * rates["health_emp"] if monthly > 0 else 0.0
    ltc = health * rates["ltc_ratio"]
    emp = monthly * rates["employment_emp"] if monthly > 0 else 0.0

    employer_stability = monthly * stability_employment_pct / 100
    employer_accident = monthly * industrial_accident_pct / 100

    employee_total = np + health + ltc + emp
    employer_total = (
        np
        + health
        + ltc
        + monthly * rates["employment_employer_unemployment"]
        + employer_stability
        + employer_accident
    )
    return {
        "monthly_wage_krw": monthly,
        "np_base_monthly_krw": np_base,
        "employee": {
            "national_pension_won": np,
            "health_insurance_won": health,
            "long_term_care_won": ltc,
            "employment_insurance_won": emp,
            "total_won": employee_total,
        },
        "employer": {
            "national_pension_won": np,
            "health_insurance_won": health,
            "long_term_care_won": ltc,
            "employment_insurance_unemployment_part_won": monthly
            * rates["employment_employer_unemployment"],
            "employment_stability_part_won": employer_stability,
            "industrial_accident_won": employer_accident,
            "total_won": employer_total,
        },
        "total_monthly_won": employee_total + employer_total,
        "rates": dict(rates),
    }
