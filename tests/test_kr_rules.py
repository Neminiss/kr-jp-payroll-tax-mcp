"""Rule-level unit tests for the KR/JP engines (2027 changes, caps, validation)."""

from __future__ import annotations

import math

import pytest

from krjp_payroll_mcp.core.jp_furusato import compute_furusato_limit
from krjp_payroll_mcp.core.jp_payroll import (
    PREFS,
    calc_take_home,
    resolve_prefecture,
)
from krjp_payroll_mcp.core.kr_freelancer import compute_freelancer, resolve_job, withholding_rate
from krjp_payroll_mcp.core.kr_gift import compute_gift_tax
from krjp_payroll_mcp.core.kr_housing_cgt import compute_housing_cgt, short_won
from krjp_payroll_mcp.core.kr_inheritance import compute_inheritance_tax
from krjp_payroll_mcp.core.kr_payroll import (
    NP_MAX_MONTHLY,
    NP_MIN_MONTHLY,
    calc_net_pay,
    calc_social_insurance,
)
from krjp_payroll_mcp.core.kr_severance import compute_severance, tax_service_years
from krjp_payroll_mcp.core.num import parse_date_ms


# --------------------------------------------------------------------------- #
# KR payroll
# --------------------------------------------------------------------------- #
def test_kr_2027_rates_differ_from_2026():
    r26 = calc_net_pay(60_000_000, tax_year=2026)["rates"]
    r27 = calc_net_pay(60_000_000, tax_year=2027)["rates"]
    assert r26["np"] == 0.0475 and r27["np"] == 0.05
    assert r26["ltc_ratio"] == 0.1314 and r27["ltc_ratio"] == 0.1390
    assert r26["employment_emp"] == 0.009 and r27["employment_emp"] == 0.010
    assert r27["health_emp"] == 0.03595  # frozen


def test_kr_net_pay_2027_changes_only_insurance():
    y26 = calc_net_pay(60_000_000, tax_year=2026)
    y27 = calc_net_pay(60_000_000, tax_year=2027)
    # the larger 2027 national pension (5.0% vs 4.75%) is fully deductible, so taxable income
    # and income tax go down; health/LTC/employment deductions go up
    assert y27["np_deduction_annual_won"] > y26["np_deduction_annual_won"]
    assert y27["taxable_income_won"] < y26["taxable_income_won"]
    assert y27["income_tax_annual_won"] < y26["income_tax_annual_won"]
    assert y27["np_monthly_won"] > y26["np_monthly_won"]
    assert y27["ltc_monthly_won"] > y26["ltc_monthly_won"]
    assert y27["employment_monthly_won"] > y26["employment_monthly_won"]
    assert y27["health_monthly_won"] == pytest.approx(y26["health_monthly_won"])
    assert y27["monthly_net_pay_won"] < y26["monthly_net_pay_won"]
    # monthly net + deductions == monthly pay
    assert y27["monthly_net_pay_won"] + y27["monthly_deduction_won"] == pytest.approx(
        y27["monthly_pay_won"]
    )
    # annual net = 12 × monthly net
    assert y27["annual_net_pay_won"] == pytest.approx(y27["monthly_net_pay_won"] * 12)
    assert 0.15 < y27["effective_deduction_rate"] < 0.35


def test_kr_net_pay_zero_salary_is_zero():
    r = calc_net_pay(0)
    assert r["monthly_net_pay_won"] == 0
    assert r["effective_deduction_rate"] == 0


def test_kr_net_pay_meal_allowance_is_tax_free_up_to_200k():
    without = calc_net_pay(60_000_000, tax_year=2027, monthly_meal_allowance_krw=0)
    with_200k = calc_net_pay(60_000_000, tax_year=2027, monthly_meal_allowance_krw=200_000)
    over = calc_net_pay(60_000_000, tax_year=2027, monthly_meal_allowance_krw=400_000)
    assert with_200k["taxable_gross_won"] == 60_000_000 - 2_400_000
    assert with_200k["taxable_income_won"] < without["taxable_income_won"]
    # above the 200k cap, the excess becomes taxable again
    assert over["meal_taxable_annual_won"] == (400_000 - 200_000) * 12
    assert over["taxable_gross_won"] == with_200k["taxable_gross_won"]


def test_kr_net_pay_unsupported_year():
    with pytest.raises(ValueError):
        calc_net_pay(60_000_000, tax_year=2024)


def test_kr_social_insurance_hand_calculation_2027():
    r = calc_social_insurance(5_000_000, tax_year=2027)
    # NP 5% of 5,000,000 = 250,000; health 3.595% = 179,750; LTC = health × 13.90% = 24,985.25;
    # employment 1.0% = 50,000
    assert r["employee"]["national_pension_won"] == pytest.approx(250_000)
    assert r["employee"]["health_insurance_won"] == pytest.approx(179_750)
    assert r["employee"]["long_term_care_won"] == pytest.approx(179_750 * 0.1390)
    assert r["employee"]["employment_insurance_won"] == pytest.approx(50_000)
    assert r["employee"]["total_won"] == pytest.approx(504_735.25)
    # employer: same NP/health/LTC + employment 50,000 + stability 0.25% (12,500) + accident 0.7% (35,000)
    assert r["employer"]["employment_stability_part_won"] == pytest.approx(12_500)
    assert r["employer"]["industrial_accident_won"] == pytest.approx(35_000)
    assert r["employer"]["total_won"] == pytest.approx(504_735.25 + 12_500 + 35_000)
    assert r["total_monthly_won"] == pytest.approx(r["employee"]["total_won"] + r["employer"]["total_won"])


def test_kr_social_insurance_np_caps():
    high = calc_social_insurance(10_000_000, tax_year=2027)
    assert high["np_base_monthly_krw"] == NP_MAX_MONTHLY
    assert high["employee"]["national_pension_won"] == pytest.approx(NP_MAX_MONTHLY * 0.05)
    # health uses the full wage, not the capped base
    assert high["employee"]["health_insurance_won"] == pytest.approx(10_000_000 * 0.03595)

    low = calc_social_insurance(100_000, tax_year=2026)
    assert low["np_base_monthly_krw"] == NP_MIN_MONTHLY
    assert low["employee"]["national_pension_won"] == pytest.approx(NP_MIN_MONTHLY * 0.0475)


# --------------------------------------------------------------------------- #
# KR severance
# --------------------------------------------------------------------------- #
def test_severance_eligibility_thresholds():
    # exactly 1 year and 15h/week is eligible
    ok = compute_severance(
        hire_ms=parse_date_ms("2025-01-01"),
        last_ms=parse_date_ms("2025-12-31"),
        weekly_hours=15,
        monthly_wage=3_000_000,
    )
    assert ok["service_days"] == 365 and ok["eligible"] is True and ok["severance_pay_won"] > 0

    # 1 day short is not
    short = compute_severance(
        hire_ms=parse_date_ms("2025-01-02"),
        last_ms=parse_date_ms("2025-12-31"),
        weekly_hours=40,
        monthly_wage=3_000_000,
    )
    assert short["service_days"] == 364 and short["eligible"] is False and short["severance_pay_won"] == 0
    assert short["tax"]["total_won"] == 0


def test_severance_invalid_dates():
    with pytest.raises(ValueError):
        compute_severance(
            hire_ms=parse_date_ms("2026-01-01"),
            last_ms=parse_date_ms("2025-01-01"),
            monthly_wage=3_000_000,
        )


def test_severance_ordinary_wage_floor():
    # 40h/week part-time style monthly wage: ordinary daily = monthly / 209 × 8
    r = compute_severance(
        hire_ms=parse_date_ms("2020-01-01"),
        last_ms=parse_date_ms("2026-12-31"),
        weekly_hours=40,
        monthly_wage=4_000_000,
        annual_bonus=6_000_000,
        annual_leave_pay=1_200_000,
        include_bonus_in_ordinary=True,
    )
    assert r["monthly_hours"] == 209
    assert r["ordinary_daily_wage_won"] == pytest.approx((4_000_000 + 500_000) / 209 * 8)
    assert r["wage_total_3m_won"] == pytest.approx(12_000_000 + 1_500_000 + 300_000)
    assert r["ordinary_wage_applied"] is True
    assert r["applied_daily_wage_won"] == math.ceil(r["ordinary_daily_wage_won"] * 100) / 100
    assert r["severance_pay_won"] == round(r["applied_daily_wage_won"] * 30 * r["service_days"] / 365)
    assert r["irp_deposit_required"] is None or isinstance(r["irp_deposit_required"], bool)


def test_severance_late_interest_and_irp():
    r = compute_severance(
        hire_ms=parse_date_ms("2018-07-01"),
        last_ms=parse_date_ms("2026-07-01"),
        weekly_hours=40,
        monthly_wage=8_000_000,
        paid_ms=parse_date_ms("2026-08-20"),
    )
    assert r["severance_pay_won"] > 3_000_000 and r["irp_deposit_required"] is True
    assert r["late_days"] == 35  # retire 2026-07-02 + 14 days = 2026-07-16 -> paid 2026-08-20
    assert r["late_interest_won"] == math.floor(r["severance_pay_won"] * 0.20 * 35 / 365)


def test_tax_service_years_rounds_up_partial_year():
    years = tax_service_years(parse_date_ms("2020-01-01"), parse_date_ms("2025-12-01"))
    assert years == 6


# --------------------------------------------------------------------------- #
# KR freelancer
# --------------------------------------------------------------------------- #
def test_withholding_rate_2027_change():
    assert withholding_rate(2026, "general") == (0.03, 0.003)
    assert withholding_rate(2027, "general") == (0.02, 0.002)
    assert withholding_rate(2027, "exempt_3pct") == (0.03, 0.003)
    assert withholding_rate(2028, "general") == (0.02, 0.002)
    with pytest.raises(ValueError):
        withholding_rate(2027, "other")


def test_freelancer_withholding_2027_general_vs_exempt():
    gen = compute_freelancer(income=60_000_000, payment_year=2027)
    ex = compute_freelancer(income=60_000_000, payment_year=2027, income_kind="exempt_3pct")
    old = compute_freelancer(income=60_000_000, payment_year=2026)
    assert gen["withholding"]["total_rate"] == pytest.approx(0.022)
    assert gen["withholding"]["total_won"] == 1_320_000
    assert gen["withholding"]["net_received_won"] == 58_680_000
    assert ex["withholding"]["total_won"] == 1_980_000
    assert old["withholding"]["total_won"] == 1_980_000
    # the May settlement itself is the same tax; only the withheld amount (refund) changes
    assert gen["option_a_expense_rate"]["total_tax_won"] == old["option_a_expense_rate"]["total_tax_won"]
    assert gen["refund_option_a_won"] == gen["withholding"]["total_won"] - gen["option_a_expense_rate"]["total_tax_won"]
    assert gen["refund_option_a_won"] < old["refund_option_a_won"]


def test_freelancer_job_lookup_and_unknown_job():
    code, job = resolve_job(None, "컴퓨터프로그래머")
    assert code == "940909" and job["basic"] == 64.1
    with pytest.raises(ValueError) as err:
        resolve_job("000000", None)
    assert "940909" in str(err.value)


def test_freelancer_bookkeeping_option_can_win_with_expenses():
    r = compute_freelancer(income=60_000_000, expense=40_000_000, double_entry=True)
    assert r["option_b_bookkeeping"]["total_tax_won"] < r["option_a_expense_rate"]["total_tax_won"]
    assert r["better_option"] == "B"


# --------------------------------------------------------------------------- #
# KR gift / inheritance / housing CGT
# --------------------------------------------------------------------------- #
def test_gift_spouse_deduction_600m():
    r = compute_gift_tax(relation="spouse", gift_amount=500_000_000)
    assert r["payable_tax_won"] == 0
    r2 = compute_gift_tax(relation="spouse", gift_amount=800_000_000, filed_on_time=True)
    assert r2["tax_base_won"] == 200_000_000
    assert r2["calculated_tax_won"] == 30_000_000  # 20% × 200M − 10M
    assert r2["payable_tax_won"] == round(30_000_000 * 0.97 / 10) * 10


def test_gift_generation_skip_rate_and_validation():
    normal = compute_gift_tax(relation="ancestor", gift_amount=1_000_000_000)
    skip = compute_gift_tax(relation="ancestor", gift_amount=1_000_000_000, generation_skip=True)
    assert skip["generation_skip_rate"] == 0.30
    assert skip["generation_skip_surcharge_won"] == round(normal["calculated_tax_won"] * 0.30)
    with pytest.raises(ValueError):
        compute_gift_tax(relation="friend", gift_amount=1_000_000)


def test_inheritance_basic_and_lump_sum():
    r = compute_inheritance_tax(estate=400_000_000, children=1, has_spouse=False)
    # personal deductions: 200M basic + 50M child = 250M < lump sum 500M → lump sum 500M
    assert r["base_deduction_mode"].startswith("일괄공제")
    assert r["base_deduction_won"] == 500_000_000
    assert r["final_tax_won"] == 0

    # spouse only: no lump sum, only personal deduction 200M; the spouse deduction is the
    # inherited amount capped at min(3B, statutory share × estate) = 1B here
    s = compute_inheritance_tax(estate=1_000_000_000, has_spouse=True)
    assert s["spouse_only"] is True
    assert s["base_deduction_won"] == 200_000_000
    assert s["spouse_deduction_won"] == 1_000_000_000
    assert s["final_tax_won"] == 0

    # a small spouse share still gets the 500M floor
    floor = compute_inheritance_tax(estate=800_000_000, children=2, has_spouse=True, spouse_inherited=300_000_000)
    assert floor["spouse_deduction_won"] == 500_000_000


def test_housing_cgt_one_house_exempt_and_taxable():
    exempt = compute_housing_cgt(
        sale_price=1_000_000_000,
        acquisition_price=600_000_000,
        acq_date_ms=parse_date_ms("2018-05-01"),
        sale_date_ms=parse_date_ms("2027-03-01"),
        residence_years=8,
        houses_owned=1,
        transfer_year="2027",
    )
    assert exempt["tax_exempt_one_house"] is True and exempt["total_tax_won"] == 0

    short = compute_housing_cgt(
        sale_price=800_000_000,
        acquisition_price=700_000_000,
        costs=10_000_000,
        acq_date_ms=parse_date_ms("2026-10-01"),
        sale_date_ms=parse_date_ms("2027-04-01"),
        houses_owned=2,
        transfer_year="2027",
    )
    assert short["short_term"] is True and short["hold_months"] == 6
    # base = 90M − 2.5M = 87.5M; short-term 70% -> 61,250,000; local 10%
    assert short["tax_base_won"] == 87_500_000
    assert short["income_tax_won"] == math.floor(87_500_000 * 0.70)
    assert short["total_tax_won"] == short["income_tax_won"] + math.floor(short["income_tax_won"] * 0.10)


def test_housing_cgt_validation_and_helpers():
    with pytest.raises(ValueError):
        compute_housing_cgt(sale_price=1, acquisition_price=1, transfer_year="2030")
    with pytest.raises(ValueError):
        compute_housing_cgt(sale_price=1, acquisition_price=1, relief="veteran")
    with pytest.raises(ValueError):
        compute_housing_cgt(sale_price=1, acquisition_price=1, houses_owned=4)
    assert short_won(300_000_000) == "3억원"
    assert short_won(25_000_000) == "2,500만원"


# --------------------------------------------------------------------------- #
# JP
# --------------------------------------------------------------------------- #
def test_jp_prefecture_resolution():
    assert resolve_prefecture("東京都") == 12
    assert resolve_prefecture("Tokyo") == 12
    assert resolve_prefecture("tokyo") == 12
    assert resolve_prefecture(26) == 26
    assert resolve_prefecture("大阪府") == 26 and PREFS[26][0] == "大阪府"
    assert resolve_prefecture("東京") == 12
    assert resolve_prefecture(None) == 12
    with pytest.raises(ValueError):
        resolve_prefecture("Atlantis")


def test_jp_take_home_validation_and_relationships():
    r = calc_take_home(annual_salary_jpy=6_000_000, prefecture="Tokyo")
    assert r["take_home_annual_jpy"] + r["total_burden_jpy"] == pytest.approx(6_000_000)
    assert r["social_insurance"]["total_jpy"] == (
        r["social_insurance"]["health_insurance_jpy"]
        + r["social_insurance"]["childcare_support_jpy"]
        + r["social_insurance"]["long_term_care_jpy"]
        + r["social_insurance"]["employees_pension_jpy"]
        + r["social_insurance"]["employment_insurance_jpy"]
    )
    older = calc_take_home(annual_salary_jpy=6_000_000, age_bracket="40to64")
    assert older["social_insurance"]["long_term_care_jpy"] > 0
    assert r["social_insurance"]["long_term_care_jpy"] == 0
    assert older["take_home_annual_jpy"] < r["take_home_annual_jpy"]

    with pytest.raises(ValueError):
        calc_take_home(annual_salary_jpy=6_000_000, spouse_deduction_jpy=100_000)
    with pytest.raises(ValueError):
        calc_take_home(annual_salary_jpy=6_000_000, age_bracket="50")


def test_jp_furusato_limit_is_round_thousand_and_donation_breakdown():
    r = compute_furusato_limit(annual_salary_jpy=6_000_000)
    assert r["donation_limit_jpy"] % 1000 == 0
    assert r["donation_limit_jpy"] > 50_000
    assert r["self_cost_jpy"] == pytest.approx(2000, abs=2000)  # within the standard ~2,000 yen rule

    d = compute_furusato_limit(annual_salary_jpy=6_000_000, donation_jpy=100_000)
    assert d["donation_entered"] is True
    assert d["self_cost_jpy"] == pytest.approx(100_000 - d["total_deduction_jpy"])
    # beyond the limit the out-of-pocket cost exceeds the 2,000 yen self share
    assert d["self_cost_jpy"] > 2_000


def test_jp_furusato_zero_for_low_income():
    r = compute_furusato_limit(annual_salary_jpy=1_000_000)
    assert r["income_taxable_jpy"] == 0 and r["resident_taxable_jpy"] == 0
    assert r["donation_limit_jpy"] == 0
