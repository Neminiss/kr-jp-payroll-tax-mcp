"""Golden-vector tests: every Python engine must reproduce the hub's JavaScript calculator.

The golden vectors in tests/golden_vectors.json were produced by scripts/generate_golden.py,
which runs the original browser JS (deploy/jeolse-etf-hub/tools/*, deploy/neminiss.github.io/jp/tools/*)
under quickjs. No Node or hub files are needed to run these tests.

Where the 2027-01-01 audit found a statutory bug in the hub JS itself, the generator replaced
that vector's expected values with the corrected statutory result and marked it
``"statutory_fixed": true`` (see scripts/generate_golden.py "Statutory refresh"). Those
vectors are regression locks on the corrected law values, not JS parity.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from krjp_payroll_mcp.core.jp_furusato import compute_furusato_limit
from krjp_payroll_mcp.core.jp_payroll import calc_take_home
from krjp_payroll_mcp.core.kr_freelancer import compute_freelancer
from krjp_payroll_mcp.core.kr_gift import compute_gift_tax
from krjp_payroll_mcp.core.kr_housing_cgt import compute_housing_cgt
from krjp_payroll_mcp.core.kr_inheritance import compute_inheritance_tax
from krjp_payroll_mcp.core.kr_payroll import calc_net_pay
from krjp_payroll_mcp.core.kr_severance import compute_severance
from krjp_payroll_mcp.core.num import iso_date, parse_date_ms

GOLDEN = json.loads((Path(__file__).parent / "golden_vectors.json").read_text(encoding="utf-8"))


def vectors(tool: str):
    return [v for v in GOLDEN if v["tool"] == tool]


def approx(actual, expected, label):
    if isinstance(expected, bool) or isinstance(actual, bool):
        assert actual == expected, label
        return
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        assert math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-6), (
            f"{label}: python={actual} js={expected}"
        )
        return
    assert actual == expected, f"{label}: python={actual!r} js={expected!r}"


def check_mapping(py: dict, js: dict, mapping: dict[str, str], scenario: str):
    for py_key, path in mapping.items():
        target = py
        for part in py_key.split("."):
            target = target[part]
        expected = js
        for part in path.split("."):
            expected = expected[part]
        approx(target, expected, f"{scenario}:{py_key} vs js.{path}")


def test_kr_net_pay_parity():
    mapping = {
        "salary_won": "salaryWon",
        "taxable_gross_won": "gross",
        "meal_tax_free_annual_won": "mealFree",
        "monthly_pay_won": "monthlyPay",
        "np_monthly_won": "np",
        "health_monthly_won": "health",
        "ltc_monthly_won": "ltc",
        "np_base_monthly_won": "npBase",
        "labor_deduction_won": "deduction",
        "personal_deduction_won": "personal",
        "taxable_income_won": "taxable",
        "calculated_tax_won": "calcTax",
        "earned_credit_raw_won": "creditRaw",
        "earned_credit_won": "credit",
        "income_tax_annual_won": "decided",
        "local_income_tax_annual_won": "local",
        "income_tax_monthly_won": "monthIncomeTax",
        "local_income_tax_monthly_won": "monthLocal",
    }
    emp_dependent = {
        "employment_monthly_won": "emp",
        "monthly_deduction_won": "monthDeduction",
        "monthly_net_pay_won": "net",
        "annual_net_pay_won": "netAnnual",
        "effective_deduction_rate": "effective",
    }
    for v in vectors("kr_net_pay"):
        i, js = v["input"], v["js"]
        py = calc_net_pay(
            i["annual_salary_krw"],
            tax_year=int(i["year"]),
            monthly_meal_allowance_krw=i["meal"] * 10000,
            dependents=i["deps"],
            children=i["children"],
            child_tax_credit=i["childTax"],
        )
        check_mapping(py, js, mapping, v["scenario"])
        if v.get("statutory_fixed"):
            # corrected statutory values (insurance-premium deduction, 2027 employment rate)
            check_mapping(py, js, emp_dependent, v["scenario"])
        elif i["year"] == "2026":
            check_mapping(py, js, emp_dependent, v["scenario"])
        else:
            # 2027: the hub's 2027 row still used the 2026 employment rate (0.9%); the
            # 2027 rate was enacted on 2026-12-31 (2.0% total -> 1.0% employee), so only
            # the employment-insurance-dependent values differ, by exactly 0.1% of monthly base.
            diff = py["employment_monthly_won"] - js["emp"]
            assert math.isclose(diff, py["monthly_base_won"] * 0.001, rel_tol=1e-9)
            assert math.isclose(
                js["net"] - py["monthly_net_pay_won"], diff, rel_tol=1e-9
            )


def test_kr_severance_parity():
    mapping = {
        "service_days": "days",
        "average_wage_period_days": "periodDays",
        "base_3m_won": "base3m",
        "bonus_add_won": "bonusAdd",
        "leave_pay_add_won": "leaveAdd",
        "wage_total_3m_won": "wageTotal",
        "average_daily_wage_won": "avgDaily",
        "ordinary_daily_wage_won": "ordinaryDaily",
        "monthly_hours": "monthlyHours",
        "ordinary_wage_applied": "useOrdinary",
        "applied_daily_wage_won": "appliedDaily",
        "eligible": "eligible",
        "severance_pay_won": "severance",
        "late_days": "lateDays",
        "late_interest_won": "lateInterest",
        "tax.years": "years",
        "tax.service_deduction_won": "tax.deduction",
        "tax.annual_converted_won": "tax.annual",
        "tax.conversion_deduction_won": "tax.convDed",
        "tax.tax_base_won": "tax.base",
        "tax.annual_tax_won": "tax.annualTax",
        "tax.income_tax_won": "tax.tax",
        "tax.local_income_tax_won": "tax.local",
        "tax.total_won": "tax.total",
        "tax.net_won": "tax.net",
    }
    for v in vectors("kr_severance_pay"):
        i, js = v["input"], v["js"]
        py = compute_severance(
            hire_ms=parse_date_ms(i["hire"]),
            last_ms=parse_date_ms(i["last"]),
            weekly_hours=i["hours"],
            monthly_wage=i["wage"],
            wage_3m=i["w3"],
            annual_bonus=i["bonus"],
            annual_leave_pay=i["leave"],
            include_bonus_in_ordinary=i["ord_bonus"],
            paid_ms=parse_date_ms(i["paid"]) if i["paid"] else None,
        )
        check_mapping(py, js, mapping, v["scenario"])
        assert py["retire_date"] == iso_date(js["retireT"])
        assert py["average_wage_period_start"] == iso_date(js["periodStart"])
        assert py["payment_deadline"] == iso_date(js["deadlineT"])


def test_kr_freelancer_parity():
    mapping = {
        "simple_expense_rate_eligible": "simpleOk",
        "expected_expense_won": "expectedExpense",
        "no_book_penalty_applied": "noBookPenaltyBase",
        "option_a_expense_rate.business_income_won": "a.bizIncome",
        "option_a_expense_rate.deduction_won": "a.deduction",
        "option_a_expense_rate.tax_base_won": "a.base",
        "option_a_expense_rate.gross_tax_won": "a.gross",
        "option_a_expense_rate.credit_won": "a.credit",
        "option_a_expense_rate.penalty_won": "a.penalty",
        "option_a_expense_rate.decided_tax_won": "a.decided",
        "option_a_expense_rate.local_income_tax_won": "a.local",
        "option_a_expense_rate.total_tax_won": "a.total",
        "option_b_bookkeeping.business_income_won": "b.bizIncome",
        "option_b_bookkeeping.gross_tax_won": "b.gross",
        "option_b_bookkeeping.credit_won": "b.credit",
        "option_b_bookkeeping.total_tax_won": "b.total",
        "withholding.total_won": "withheld",
        "withholding.income_tax_won": "withheldNatl",
        "withholding.local_income_tax_won": "withheldLocal",
        "refund_option_a_won": "refundA",
        "refund_option_b_won": "refundB",
    }
    for v in vectors("kr_freelancer_tax"):
        i, js = v["input"], v["js"]
        # the hub silently falls back to the default job for an unknown code; our API rejects
        # unknown codes with the valid list, so the parity case uses the fallback code.
        job = i["job"] if i["job"] != "999999" else "940909"
        py = compute_freelancer(
            income=i["income"],
            job_code=job,
            prev_income=i["prevIncome"],
            is_new=i["isNew"],
            expense=i["expense"],
            family=i["family"],
            yellow=i["yellow"],
            has_wage=i["hasWage"],
            double_entry=i["doubleEntry"],
            payment_year=2026,
        )
        check_mapping(py, js, mapping, v["scenario"])


def test_kr_gift_parity():
    mapping = {
        "deduction_limit_won": "limit",
        "prior_gift_counted": "priorCounts",
        "prior_gift_added_won": "priorAdd",
        "net_gifted_value_won": "giftNet",
        "taxable_value_won": "taxValue",
        "remaining_deduction_won": "available",
        "deduction_applied_won": "deduction",
        "marriage_gift_deduction_won": "marriage",
        "tax_base_won": "base",
        "bracket_rate": "bracket.rate",
        "calculated_tax_won": "calculated",
        "generation_skip_rate": "skipRate",
        "generation_skip_surcharge_won": "skipAmount",
        "prior_tax_credit_won": "paidCredit",
        "filing_credit_won": "filingCredit",
        "payable_tax_won": "payable",
        "effective_rate": "effective",
        "below_tax_minimum": "taxMin",
    }
    for v in vectors("kr_gift_tax"):
        i, js = v["input"], v["js"]
        py = compute_gift_tax(
            relation=i["relation"],
            gift_amount=i["gift"],
            minor=i["minor"],
            generation_skip=i["generation"],
            debt=i["debt"],
            marriage_gift_used=i["marriageUsed"],
            prior_gift=i["priorGift"],
            prior_deduction_used=i["priorDeduction"],
            prior_tax_base=i["priorTaxBase"],
            prior_tax_paid=i["priorTax"],
            filed_on_time=i["file"],
        )
        check_mapping(py, js, mapping, v["scenario"])
        approx(py["calculated_tax_won"] + py["generation_skip_surcharge_won"], js["beforePaid"], v["scenario"] + ":beforePaid")


def test_kr_inheritance_parity():
    mapping = {
        "taxable_estate_won": "taxableEstate",
        "basic_deduction_won": "basic",
        "children_deduction_won": "childrenDed",
        "minor_deduction_won": "minorDed",
        "elderly_deduction_won": "elderDed",
        "personal_deductions_won": "personal",
        "base_deduction_won": "baseDed",
        "base_deduction_mode": "baseMode",
        "lump_sum_deduction_won": "lumpSum",
        "spouse_only": "spouseOnly",
        "finance_deduction_won": "finDed",
        "house_deduction_won": "houseDed",
        "spouse_deduction_won": "spouseDed",
        "spouse_deduction_limit_won": "spouseLimit",
        "spouse_inherited_won": "spouseGot",
        "spouse_legal_share": "spouseShare",
        "total_deduction_won": "totalDed",
        "tax_base_won": "taxBase",
        "gross_tax_won": "gross",
        "generation_skip_surcharge_won": "surcharge",
        "gift_tax_credit_won": "giftCredit",
        "filing_credit_won": "reportCredit",
        "final_tax_won": "finalTax",
        "effective_rate": "effectiveRate",
    }
    for v in vectors("kr_inheritance_tax"):
        i, js = v["input"], v["js"]
        py = compute_inheritance_tax(
            estate=i["estate"],
            debt=i["debt"],
            prior_gift=i["gift"],
            gift_tax_paid=i["giftTaxPaid"],
            financial_assets=i["finance"],
            children=i["children"],
            minor_children=i["minors"],
            youngest_minor_age=i["minorAge"],
            elderly_dependents=i["elders"],
            has_spouse=i["hasSpouse"],
            spouse_inherited=i["spouseGot"],
            cohabiting_house=i["house"],
            generation_skip=i["skipGeneration"],
        )
        check_mapping(py, js, mapping, v["scenario"])
        approx(py["estate_won"] - py["debt_won"], js["afterDebt"], v["scenario"] + ":afterDebt")


def test_kr_housing_cgt_parity():
    mapping = {
        "hold_months": "holdMonths",
        "hold_years": "holdYears",
        "reside_months": "resideMonths",
        "reside_years": "resideYears",
        "gain_won": "gain",
        "tax_exempt_one_house": "isExempt",
        "high_value_house": "isHighValue",
        "high_value_ratio": "highRatio",
        "taxable_gain_won": "taxableGain",
        "surcharge_applicable": "isSurcharge",
        "short_term": "isShort",
        "long_term_deduction.hold": "lt.hold",
        "long_term_deduction.reside": "lt.reside",
        "long_term_deduction.rate": "lt.rate",
        "long_term_deduction.label": "lt.label",
        "long_term_deduction_won": "ltAmount",
        "long_term_cap_applied": "ltLimited",
        "capital_gain_income_won": "incomeAmount",
        "basic_deduction_won": "deduction",
        "basic_deduction_kind": "deductionKind",
        "tax_base_won": "base",
        "surcharge_extra_rate": "surchargeExtra",
        "applied_rate_label": "applied",
        "income_tax_before_relief_won": "tax",
        "relief_won": "reliefAmount",
        "relief_label": "reliefLabel",
        "income_tax_won": "taxAfter",
        "local_income_tax_won": "local",
        "total_tax_won": "total",
        "effective_rate": "effective",
    }
    for v in vectors("kr_housing_capital_gains"):
        i, js = v["input"], v["js"]
        py = compute_housing_cgt(
            sale_price=i["sale"],
            acquisition_price=i["acq"],
            costs=i["cost"],
            acq_date_ms=parse_date_ms(i["acqT"]),
            sale_date_ms=parse_date_ms(i["saleT"]),
            residence_years=i["resideMonths"] / 12,
            houses_owned=int(i["houses"]),
            adjusted_area=i["adjusted"],
            transfer_year=i["mode_key"],
            relief=i["relief"],
        )
        check_mapping(py, js, mapping, v["scenario"])


def test_jp_take_home_parity():
    mapping = {
        "salary_deduction_jpy": "salaryDeduction",
        "salary_income_jpy": "salaryIncome",
        "social_insurance.bonus_jpy": "social.bonus",
        "social_insurance.monthly_pay_jpy": "social.monthlyPay",
        "social_insurance.standard_monthly_jpy": "social.stdMonthly",
        "social_insurance.health_insurance_jpy": "social.kenko",
        "social_insurance.childcare_support_jpy": "social.shien",
        "social_insurance.long_term_care_jpy": "social.kaigo",
        "social_insurance.employees_pension_jpy": "social.nenkin",
        "social_insurance.employment_insurance_jpy": "social.koyo",
        "social_insurance.total_jpy": "social.total",
        "social_insurance.prefecture": "social.prefName",
        "basic_deduction_jpy": "basicDeduction",
        "spouse_deduction_jpy": "spouseDeduction",
        "dependent_general_deduction_jpy": "depGeneralDeduction",
        "dependent_specific_deduction_jpy": "depSpecificDeduction",
        "taxable_income_jpy": "taxableIncome",
        "income_tax_rate": "bracket.rate",
        "income_tax_base_jpy": "incomeTaxBase",
        "reconstruction_surtax_jpy": "fukko",
        "income_tax_total_jpy": "incomeTaxTotal",
        "resident_spouse_deduction_jpy": "residentSpouse",
        "resident_dependent_general_jpy": "residentDepGen",
        "resident_dependent_specific_jpy": "residentDepSpec",
        "resident_taxable_income_jpy": "taxableResident",
        "resident_adjustment_jpy": "adjust",
        "resident_income_levy_jpy": "shotokuWari",
        "resident_per_capita_jpy": "kintou",
        "resident_tax_total_jpy": "residentTotal",
        "take_home_annual_jpy": "takeHome",
        "take_home_monthly_jpy": "takeHomeMonthly",
        "net_rate": "netRate",
        "total_burden_jpy": "totalBurden",
    }
    for v in vectors("jp_take_home"):
        i, js = v["input"], v["js"]
        py = calc_take_home(
            annual_salary_jpy=i["annual"],
            bonus_pct=i["bonusPct"],
            age_bracket=i["ageBracket"],
            prefecture=i["pref"],
            spouse_deduction_jpy=i["spouse"],
            dependents_general=i["depGeneral"],
            dependents_specific=i["depSpecific"],
            other_deductions_jpy=i["other"],
        )
        check_mapping(py, js, mapping, v["scenario"])


def test_jp_furusato_parity():
    mapping = {
        "salary_income_jpy": "salaryIncome",
        "salary_deduction_jpy": "salaryDeduction",
        "social_insurance_estimate_jpy": "social",
        "income_base_deduction_jpy": "baseInc",
        "resident_base_deduction_jpy": "baseRes",
        "income_taxable_jpy": "incomeTaxable",
        "resident_taxable_jpy": "residentTaxable",
        "marginal_income_tax_rate": "taxRate",
        "resident_income_levy_jpy": "levy",
        "donation_limit_jpy": "limit",
        "donation_used_jpy": "donation",
        "income_tax_deduction_jpy": "incomePart",
        "resident_basic_deduction_jpy": "residentBasic",
        "resident_special_deduction_jpy": "residentSpecial",
        "total_deduction_jpy": "totalDeduction",
        "self_cost_jpy": "selfCost",
    }
    for v in vectors("jp_furusato_limit"):
        i, js = v["input"], v["js"]
        py = compute_furusato_limit(
            annual_salary_jpy=i["income"],
            spouse=bool(i["spouse"]),
            dependents_general=i["general"],
            dependents_specific=i["specific"],
            other_deductions_jpy=i["other"],
            donation_jpy=i["donationRaw"],
        )
        check_mapping(py, js, mapping, v["scenario"])
