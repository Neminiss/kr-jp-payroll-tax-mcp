"""Regression tests for the 2027-01-01 Orca audit fixes.

One test group per audit item (P0-1 … P1-13, P2-1 … P2-9 where code applies), so a
reappearance of any fixed bug fails a named test.
"""

from __future__ import annotations

import pytest

from krjp_payroll_mcp.core import sources as SRC
from krjp_payroll_mcp.core.compare import compare_offer
from krjp_payroll_mcp.core.jp_furusato import compute_furusato_limit
from krjp_payroll_mcp.core.jp_payroll import (
    PREFS,
    basic_deduction_income,
    calc_take_home,
    resident_basic_deduction,
    resolve_prefecture,
)
from krjp_payroll_mcp.core.kr_freelancer import (
    compute_freelancer,
    settle,
    yellow_cap,
)
from krjp_payroll_mcp.core.kr_gift import compute_gift_tax
from krjp_payroll_mcp.core.kr_housing_cgt import compute_housing_cgt
from krjp_payroll_mcp.core.kr_inheritance import compute_inheritance_tax, finance_deduction
from krjp_payroll_mcp.core.kr_payroll import calc_net_pay, child_credit
from krjp_payroll_mcp.core.kr_severance import compute_severance
from krjp_payroll_mcp.core.num import parse_date_ms


# --------------------------------------------------------------------------- #
# P0-1  offer comparison: ratios / FX keep their fractional value
# --------------------------------------------------------------------------- #
def test_p0_1_offer_comparison_keeps_ratios_and_fx():
    r = compare_offer(kr_annual_salary_krw=90_000_000, jp_annual_salary_jpy=8_000_000, jpy_krw_per_100=950.5)
    kr, jp, cmp_ = r["kr"], r["jp"], r["comparison"]
    # rates are fractions, not rounded to 1
    assert 0.5 < kr["employee_net_rate"] < 1
    assert 0.5 < jp["employee_net_rate"] < 1
    assert kr["employee_net_rate"] == pytest.approx(0.7889)
    assert jp["employee_net_rate"] == pytest.approx(0.7445)
    assert 0.3 < kr["net_to_employer_cost"] < 1
    assert 0.3 < jp["net_to_employer_cost"] < 1
    # the FX rate is preserved exactly (was 951)
    assert cmp_["jpy_krw_per_100"] == 950.5
    assert cmp_["gross_ratio_jp_over_kr"] == pytest.approx(0.8449)
    assert cmp_["net_ratio_jp_over_kr"] == pytest.approx(0.7974)
    # money amounts stay whole currency units
    assert isinstance(kr["employee_net_annual"], int)
    assert isinstance(jp["employer_total_cost"], int)
    # basis years are labelled per country
    assert kr["basis_year"] == 2027
    assert jp["basis_year"] == 2026 and jp["basis_label"] == "令和8年 (2026)"


def test_p0_1_offer_comparison_rejects_bad_fx():
    for bad in (float("nan"), float("inf"), float("-inf"), 0, -950, 10**9):
        with pytest.raises(ValueError):
            compare_offer(kr_annual_salary_krw=90_000_000, jp_annual_salary_jpy=8_000_000, jpy_krw_per_100=bad)


def test_p2_5_offer_comparison_includes_childcare_levy_and_notes():
    r = compare_offer(kr_annual_salary_krw=90_000_000, jp_annual_salary_jpy=8_000_000)
    levy = r["jp"]["employer_breakdown"]["childcare_levy_employer_jpy"]
    # 0.36% of the pension standard remuneration (令和8年度) — was missing before (P2-5)
    assert levy == pytest.approx(28_080, abs=1)
    assert any("0.36%" in a for a in r["assumptions"])
    assert "JP uses 令和8年 (2026) rates" in r["assumptions"][2]


# --------------------------------------------------------------------------- #
# P0-2  inheritance: financial-asset deduction (상증세법 §22)
# --------------------------------------------------------------------------- #
def test_p0_2_finance_deduction_brackets():
    assert finance_deduction(10_000_000) == 10_000_000       # <= 20M: in full
    assert finance_deduction(20_000_000) == 20_000_000
    assert finance_deduction(50_000_000) == 20_000_000       # max(20%, 20M)
    assert finance_deduction(100_000_000) == 20_000_000
    assert finance_deduction(500_000_000) == 100_000_000     # 20%
    assert finance_deduction(1_000_000_000) == 200_000_000   # 20%, capped at 200M
    assert finance_deduction(5_000_000_000) == 200_000_000   # cap 2억


def test_p0_2_inheritance_finance_deduction_in_result():
    r = compute_inheritance_tax(
        estate=3_000_000_000, financial_assets=1_000_000_000, children=2, has_spouse=True
    )
    assert r["finance_deduction_won"] == 200_000_000
    # 30억 상속, 금융 10억, 배우자+자녀 2: finance deduction 2억 (was 2천만)
    small = compute_inheritance_tax(
        estate=3_000_000_000, financial_assets=1_000_000_000, children=2, has_spouse=True
    )
    no_fin = compute_inheritance_tax(estate=3_000_000_000, financial_assets=0, children=2, has_spouse=True)
    # the extra 180M deduction lowers the tax
    assert small["final_tax_won"] < no_fin["final_tax_won"]


# --------------------------------------------------------------------------- #
# P0-3  yellow umbrella cap & child tax credit update
# --------------------------------------------------------------------------- #
def test_p0_3_yellow_cap_current_law():
    assert yellow_cap(40_000_000) == 6_000_000
    assert yellow_cap(40_000_001) == 5_000_000
    assert yellow_cap(60_000_000) == 5_000_000
    assert yellow_cap(60_000_001) == 4_000_000
    assert yellow_cap(100_000_000) == 4_000_000
    assert yellow_cap(100_000_001) == 2_000_000
    # the cap actually lifts the deduction when a 5.5M contribution is given at 45M biz income
    r = compute_freelancer(income=40_000_000, yellow=5_500_000, is_new=True)
    assert r["option_a_expense_rate"]["deduction_won"] == 1_500_000 + 5_500_000


def test_p0_3_child_tax_credit_current_law():
    assert child_credit(1, 2027) == 250_000
    assert child_credit(2, 2027) == 550_000
    assert child_credit(3, 2027) == 950_000
    assert child_credit(4, 2027) == 1_350_000
    assert child_credit(3, 2026) == 850_000  # 2026 tax year keeps the former 300,000
    r27 = calc_net_pay(60_000_000, tax_year=2027, children=3, child_tax_credit=True)
    r26 = calc_net_pay(60_000_000, tax_year=2026, children=3, child_tax_credit=True)
    assert r27["child_credit_won"] == 950_000
    assert r26["child_credit_won"] == 850_000


# --------------------------------------------------------------------------- #
# P0-4  housing: 2-year residence requirement for regulated-area acquisitions
# --------------------------------------------------------------------------- #
def test_p0_4_residence_requirement_blocks_exemption():
    blocked = compute_housing_cgt(
        sale_price=1_000_000_000,
        acquisition_price=600_000_000,
        acq_date_ms=parse_date_ms("2025-11-01"),
        sale_date_ms=parse_date_ms("2027-11-02"),
        residence_years=0,
        houses_owned=1,
        adjusted_area=True,
        acquired_in_adjusted_area=True,
    )
    assert blocked["residence_requirement_applied"] is True
    assert blocked["residence_requirement_met"] is False
    assert blocked["tax_exempt_one_house"] is False
    assert blocked["exemption_blocked_reason"] == "residence_under_2_years"
    assert blocked["total_tax_won"] > 0

    met = compute_housing_cgt(
        sale_price=1_000_000_000,
        acquisition_price=600_000_000,
        acq_date_ms=parse_date_ms("2025-11-01"),
        sale_date_ms=parse_date_ms("2027-11-02"),
        residence_years=2,
        houses_owned=1,
        adjusted_area=True,
        acquired_in_adjusted_area=True,
    )
    assert met["residence_requirement_met"] is True and met["tax_exempt_one_house"] is True
    assert met["total_tax_won"] == 0

    # acquired before 2017-08-03: the residence requirement does not apply (시행령 §154)
    old = compute_housing_cgt(
        sale_price=1_000_000_000,
        acquisition_price=600_000_000,
        acq_date_ms=parse_date_ms("2016-01-01"),
        sale_date_ms=parse_date_ms("2027-11-02"),
        residence_years=0,
        houses_owned=1,
        adjusted_area=True,
        acquired_in_adjusted_area=True,
    )
    assert old["residence_requirement_applied"] is False
    assert old["tax_exempt_one_house"] is True


# --------------------------------------------------------------------------- #
# P1-1  kr_net_pay: insurance-premium special deduction vs standard credit
# --------------------------------------------------------------------------- #
def test_p1_1_net_pay_uses_insurance_special_deduction():
    r = calc_net_pay(60_000_000, tax_year=2027)
    assert r["deduction_method"] == "insurance_special_deduction"
    assert r["insurance_premiums_annual_won"] == pytest.approx((179_750 + 179_750 * 0.1390 + 50_000) * 12)
    assert r["special_insurance_deduction_won"] == pytest.approx(r["insurance_premiums_annual_won"])
    assert r["standard_credit_won"] == 0  # special income deduction excludes 표준세액공제
    assert r["taxable_income_won"] == pytest.approx(42_750_000 - r["insurance_premiums_annual_won"])
    assert r["income_tax_annual_won"] == pytest.approx(4_033_976.55, abs=0.01)
    # the old code (standard credit route) produced ~363,542원/month; now ~336,165원/month
    assert r["income_tax_monthly_won"] == pytest.approx(336_164.71, abs=0.01)
    # annual net + deductions still adds up
    assert r["monthly_net_pay_won"] + r["monthly_deduction_won"] == pytest.approx(r["monthly_pay_won"])


def test_p1_1_net_pay_method_is_always_one_of_the_two_legal_routes():
    for salary in (25_000_000, 60_000_000, 120_000_000, 350_000_000):
        r = calc_net_pay(salary, tax_year=2027)
        assert r["deduction_method"] in ("insurance_special_deduction", "standard_tax_credit")
        if r["deduction_method"] == "standard_tax_credit":
            assert r["standard_credit_won"] == 130_000 and r["special_insurance_deduction_won"] == 0
        else:
            assert r["standard_credit_won"] == 0


# --------------------------------------------------------------------------- #
# P1-3  freelancer: expense-rate year, 3.4x cap for double-entry, penalty minimum
# --------------------------------------------------------------------------- #
def test_p1_3_freelancer_expense_rate_year_and_cap_multiplier():
    r = compute_freelancer(income=60_000_000, prev_income=40_000_000)
    assert r["expense_rate_basis_year"] == 2025
    assert "2025" in r["expense_rate_basis_note"]
    assert r["expense_rate_cap_multiplier"] == 2.8
    assert r["double_entry_obligated"] is False

    big = compute_freelancer(income=60_000_000, prev_income=75_000_000)
    assert big["double_entry_obligated"] is True
    assert big["expense_rate_cap_multiplier"] == 3.4

    opt_in = compute_freelancer(income=60_000_000, prev_income=40_000_000, double_entry=True)
    assert opt_in["expense_rate_cap_multiplier"] == 3.4


def test_p1_3_no_bookkeeping_penalty_minimum():
    s = settle(income=50_000_000, expense=49_500_000, family=1, yellow=0, has_wage=False, no_book_penalty=True)
    assert s["gross_tax_won"] == 0
    assert s["penalty_won"] == 35_000  # max(0, 0.07% x 50M)


# --------------------------------------------------------------------------- #
# P1-4  severance: 1-year eligibility counted on the calendar (leap year bug)
# --------------------------------------------------------------------------- #
def test_p1_4_leap_year_eligibility():
    short = compute_severance(
        hire_ms=parse_date_ms("2024-01-01"),
        last_ms=parse_date_ms("2024-12-30"),
        weekly_hours=40,
        monthly_wage=4_000_000,
    )
    assert short["service_days"] == 365
    assert short["eligible"] is False and short["severance_pay_won"] == 0
    assert short["eligible_from_date"] == "2025-01-01"

    ok = compute_severance(
        hire_ms=parse_date_ms("2024-01-01"),
        last_ms=parse_date_ms("2024-12-31"),
        weekly_hours=40,
        monthly_wage=4_000_000,
    )
    assert ok["service_days"] == 366
    assert ok["eligible"] is True and ok["severance_pay_won"] > 0

    feb = compute_severance(
        hire_ms=parse_date_ms("2023-03-01"),
        last_ms=parse_date_ms("2024-02-28"),
        weekly_hours=40,
        monthly_wage=4_000_000,
    )
    assert feb["eligible"] is False


# --------------------------------------------------------------------------- #
# P1-6  gift: marriage/childbirth deduction only from an ascendant
# --------------------------------------------------------------------------- #
def test_p1_6_marriage_deduction_only_for_ascendant_donor():
    not_ancestor = compute_gift_tax(relation="none", gift_amount=150_000_000, marriage_gift_used=100_000_000)
    assert not_ancestor["marriage_gift_deduction_won"] == 0
    assert not_ancestor["marriage_deduction_eligible"] is False
    assert not_ancestor["tax_base_won"] == 150_000_000
    assert not_ancestor["payable_tax_won"] == 20_000_000

    ancestor = compute_gift_tax(relation="ancestor", gift_amount=150_000_000, marriage_gift_used=100_000_000)
    assert ancestor["marriage_gift_deduction_won"] == 100_000_000
    assert ancestor["tax_base_won"] == 0
    assert ancestor["payable_tax_won"] == 0


# --------------------------------------------------------------------------- #
# P1-7  inheritance: tax minimum is tested on the tax base (§25②)
# --------------------------------------------------------------------------- #
def test_p1_7_inheritance_tax_minimum_on_tax_base():
    # lump-sum 500M -> tax base 3M -> tax 300,000 -> filing credit 3% -> 291,000 (was 0)
    r = compute_inheritance_tax(estate=503_000_000)
    assert r["tax_base_won"] == 3_000_000
    assert r["below_tax_minimum"] is False
    assert r["final_tax_won"] == 291_000

    # tax base 400,000 < 500,000 -> not imposed
    below = compute_inheritance_tax(estate=500_400_000)
    assert below["tax_base_won"] == 400_000
    assert below["below_tax_minimum"] is True
    assert below["final_tax_won"] == 0


# --------------------------------------------------------------------------- #
# P1-8  inheritance: §24 overall deduction cap and per-child minor deduction
# --------------------------------------------------------------------------- #
def test_p1_8_deduction_cap_subtracts_added_prior_gifts():
    r = compute_inheritance_tax(
        estate=300_000_000, prior_gift=1_000_000_000, prior_gift_deduction=100_000_000, children=2
    )
    # taxable estate 1.3B - (1.0B prior gifts - 0.1B gift deduction) = cap 400M (lump sum 500M cut)
    assert r["taxable_estate_won"] == 1_300_000_000
    assert r["deduction_cap_won"] == 400_000_000
    assert r["total_deduction_won"] == 400_000_000
    assert r["tax_base_won"] == 900_000_000


def test_p1_8_minor_deduction_per_child_ages():
    approx = compute_inheritance_tax(estate=2_000_000_000, children=2, minor_children=2, youngest_minor_age=5)
    exact = compute_inheritance_tax(estate=2_000_000_000, children=2, minor_children_ages=[5, 15])
    assert approx["minor_deduction_won"] == 280_000_000 and approx["minor_deduction_basis"] == "youngest_age_approximation"
    # 10M x (19-5) + 10M x (19-15) = 140M + 40M = 180M
    assert exact["minor_deduction_won"] == 180_000_000 and exact["minor_deduction_basis"] == "per_child_ages"
    assert exact["youngest_minor_age"] == 5


# --------------------------------------------------------------------------- #
# P1-9  housing: transfer_year follows sale_date; short-term + multi uses mode rate
# --------------------------------------------------------------------------- #
def test_p1_9_transfer_year_follows_sale_date():
    r = compute_housing_cgt(
        sale_price=2_500_000_000,
        acquisition_price=1_000_000_000,
        acq_date_ms=parse_date_ms("2016-01-01"),
        sale_date_ms=parse_date_ms("2029-06-01"),
        residence_years=10,
        houses_owned=1,
    )
    assert r["transfer_year"] == "2029"
    with pytest.raises(ValueError):
        compute_housing_cgt(
            sale_price=1,
            acquisition_price=1,
            acq_date_ms=parse_date_ms("2020-01-01"),
            sale_date_ms=parse_date_ms("2029-06-01"),
            transfer_year="2027",
        )


def test_p1_9_short_term_multi_surcharge_uses_mode_rate():
    # 2029: 45% + 30%p surpasses the 70% short-term rate -> surcharge rate 30%p is recorded
    r2029 = compute_housing_cgt(
        sale_price=5_000_000_000,
        acquisition_price=500_000_000,
        acq_date_ms=parse_date_ms("2028-11-01"),
        sale_date_ms=parse_date_ms("2029-05-01"),
        houses_owned=3,
        adjusted_area=True,
    )
    assert r2029["transfer_year"] == "2029"
    assert r2029["surcharge_extra_rate"] == pytest.approx(0.30)
    # 2027: +10%p cannot beat the 70% short-term rate -> short-term rate stays
    r2027 = compute_housing_cgt(
        sale_price=5_000_000_000,
        acquisition_price=500_000_000,
        acq_date_ms=parse_date_ms("2026-11-01"),
        sale_date_ms=parse_date_ms("2027-05-01"),
        houses_owned=3,
        adjusted_area=True,
    )
    assert r2027["transfer_year"] == "2027"
    assert r2027["surcharge_extra_rate"] == 0.0


# --------------------------------------------------------------------------- #
# P1-10  JP basic deduction taper (income tax and resident tax)
# --------------------------------------------------------------------------- #
def test_p1_10_jp_basic_deduction_taper():
    assert basic_deduction_income(4_890_000) == 1_040_000
    assert basic_deduction_income(6_550_000) == 670_000
    assert basic_deduction_income(23_500_000) == 620_000
    assert basic_deduction_income(24_000_000) == 480_000
    assert basic_deduction_income(24_500_000) == 320_000
    assert basic_deduction_income(25_000_000) == 160_000
    assert basic_deduction_income(28_050_000) == 0
    assert [resident_basic_deduction(x) for x in (24_000_000, 24_200_000, 24_600_000, 25_100_000)] == [
        430_000, 290_000, 150_000, 0
    ]
    # annual salary 30M (給与所得 28.05M): basic deduction 0 (was 620,000)
    r = calc_take_home(annual_salary_jpy=30_000_000)
    assert r["basic_deduction_jpy"] == 0


# --------------------------------------------------------------------------- #
# P1-11  JP approximations and prefecture parsing
# --------------------------------------------------------------------------- #
def test_p1_11_prefecture_parsing_and_pension_floor():
    assert resolve_prefecture("12") == 12
    assert resolve_prefecture("京都") == 25 and resolve_prefecture("京都府") == 25
    assert resolve_prefecture("北海道") == 0
    with pytest.raises(ValueError):
        resolve_prefecture("京")
    with pytest.raises(ValueError):
        resolve_prefecture("北海")
    with pytest.raises(ValueError):
        resolve_prefecture("47")

    low = calc_take_home(annual_salary_jpy=800_000)["social_insurance"]
    assert low["standard_monthly_jpy"] == 60_000      # health floor 58,000 -> monthly 66,666 floored 60,000
    assert low["pension_standard_monthly_jpy"] == 88_000  # pension floor 88,000 (was 58,000/60,000)

    # 調整控除: 合計課税所得 200万円超 with dependent differences -> floor 2,500 yen
    r = calc_take_home(
        annual_salary_jpy=10_000_000, bonus_pct=30, age_bracket="40to64", prefecture=26,
        spouse_deduction_jpy=480_000, dependents_general=2, dependents_specific=1, other_deductions_jpy=500_000,
    )
    assert r["resident_adjustment_jpy"] == 2_500


# --------------------------------------------------------------------------- #
# P2-1  citation fixes
# --------------------------------------------------------------------------- #
def test_p2_1_sources_cite_correct_articles():
    gift = " ".join(SRC.KR_GIFT)
    assert "제53조의2" in gift and "제45조의5" not in gift
    assert "제47조 제2항" in gift and "제57조(10년" not in gift
    assert "제57조(세대생략" in gift and "제57조의2" not in gift
    inherit = " ".join(SRC.KR_INHERITANCE)
    assert "제18조(기초공제" in inherit and "제19조(배우자" in inherit and "제20조(그 밖의" in inherit
    assert "제22조(금융재산" in inherit and "제20조의2" not in inherit and "제27조(세대생략" in inherit
    assert "제24조" in inherit and "제25조 제2항" in inherit
    sev = " ".join(SRC.KR_SEVERANCE)
    assert "근로기준법 제37조" in sev and "제2조 제2항" in sev
    free = " ".join(SRC.KR_FREELANCER)
    assert "제56조의2" in free and "제147조의2" not in free and "제86조의3" in free


# --------------------------------------------------------------------------- #
# P2-2  47 prefectures exhaustive + offer/social-insurance regression values
# --------------------------------------------------------------------------- #
OFFICIAL_R8 = {
    "北海道": 10.28, "青森県": 9.85, "岩手県": 9.51, "宮城県": 10.10, "秋田県": 10.01,
    "山形県": 9.75, "福島県": 9.50, "茨城県": 9.52, "栃木県": 9.82, "群馬県": 9.68,
    "埼玉県": 9.67, "千葉県": 9.73, "東京都": 9.85, "神奈川県": 9.92, "新潟県": 9.21,
    "富山県": 9.59, "石川県": 9.70, "福井県": 9.71, "山梨県": 9.55, "長野県": 9.63,
    "岐阜県": 9.80, "静岡県": 9.61, "愛知県": 9.93, "三重県": 9.77, "滋賀県": 9.88,
    "京都府": 9.89, "大阪府": 10.13, "兵庫県": 10.12, "奈良県": 9.91, "和歌山県": 10.06,
    "鳥取県": 9.86, "島根県": 9.94, "岡山県": 10.05, "広島県": 9.78, "山口県": 10.15,
    "徳島県": 10.24, "香川県": 10.02, "愛媛県": 9.98, "高知県": 10.05, "福岡県": 10.11,
    "佐賀県": 10.55, "長崎県": 10.06, "熊本県": 10.08, "大分県": 10.08, "宮崎県": 9.77,
    "鹿児島県": 10.13, "沖縄県": 9.44,
}


def test_p2_2_all_47_prefectures_match_official_r8_rates():
    assert len(PREFS) == 47
    table = {jp: rate for jp, rate, _ in PREFS}
    assert table == OFFICIAL_R8
    assert table["新潟県"] == min(table.values())     # lowest is Niigata 9.21%, not Okinawa
    for name in OFFICIAL_R8:
        assert resolve_prefecture(name) in range(47)


def test_p2_2_kr_social_insurance_and_offer_regression_values():
    from krjp_payroll_mcp.core.kr_payroll import calc_social_insurance

    si = calc_social_insurance(5_000_000, tax_year=2027)
    assert si["employee"]["total_won"] == pytest.approx(504_735.25)
    assert si["employer"]["total_won"] == pytest.approx(552_235.25)
    r = compare_offer(kr_annual_salary_krw=90_000_000, jp_annual_salary_jpy=8_000_000, jpy_krw_per_100=950)
    assert r["kr"]["employee_net_annual"] == 70_999_123
    assert r["jp"]["employee_net_annual"] == 5_956_020
    assert r["kr"]["employer_total_cost"] == 106_894_235
    assert r["jp"]["employer_total_cost"] == 9_232_948


# --------------------------------------------------------------------------- #
# P2-3  boundaries
# --------------------------------------------------------------------------- #
def test_p2_3_boundaries():
    # 1-house exemption at exactly 1.2B won; one won more is prorated
    exact = compute_housing_cgt(
        sale_price=1_200_000_000, acquisition_price=500_000_000,
        acq_date_ms=parse_date_ms("2019-01-01"), sale_date_ms=parse_date_ms("2027-06-01"),
        residence_years=5, houses_owned=1,
    )
    assert exact["tax_exempt_one_house"] is True and exact["total_tax_won"] == 0
    over = compute_housing_cgt(
        sale_price=1_200_000_001, acquisition_price=500_000_000,
        acq_date_ms=parse_date_ms("2019-01-01"), sale_date_ms=parse_date_ms("2027-06-01"),
        residence_years=5, houses_owned=1,
    )
    assert over["tax_exempt_one_house"] is False and over["high_value_house"] is True

    # 10-year aggregation boundary: 9,999,999 not counted, 10,000,000 counted
    assert compute_gift_tax(relation="descendant", gift_amount=200_000_000, prior_gift=9_999_999)["prior_gift_counted"] is False
    assert compute_gift_tax(relation="descendant", gift_amount=200_000_000, prior_gift=10_000_000)["prior_gift_counted"] is True

    # 30억 long-residence basic deduction boundary (<= 3B and >= 10 years residence)
    at_cap = compute_housing_cgt(
        sale_price=3_000_000_000, acquisition_price=1_000_000_000,
        acq_date_ms=parse_date_ms("2016-01-01"), sale_date_ms=parse_date_ms("2029-06-01"),
        residence_years=10, houses_owned=1,
    )
    assert at_cap["basic_deduction_won"] == 25_000_000
    above = compute_housing_cgt(
        sale_price=3_000_000_001, acquisition_price=1_000_000_000,
        acq_date_ms=parse_date_ms("2016-01-01"), sale_date_ms=parse_date_ms("2029-06-01"),
        residence_years=10, houses_owned=1,
    )
    assert above["basic_deduction_won"] == 2_500_000

    # 2026-12-31 vs 2027-01-01 payment boundary for freelancer withholding
    y26 = compute_freelancer(income=60_000_000, payment_year=2026)["withholding"]["total_rate"]
    y27 = compute_freelancer(income=60_000_000, payment_year=2027)["withholding"]["total_rate"]
    assert y26 == pytest.approx(0.033) and y27 == pytest.approx(0.022)

    # leap-day hire: 2024-02-29 + 1 year -> 2025-02-28
    feb29 = compute_severance(
        hire_ms=parse_date_ms("2024-02-29"), last_ms=parse_date_ms("2025-02-26"),
        weekly_hours=40, monthly_wage=4_000_000,
    )
    assert feb29["eligible_from_date"] == "2025-02-28" and feb29["eligible"] is False
    feb29_ok = compute_severance(
        hire_ms=parse_date_ms("2024-02-29"), last_ms=parse_date_ms("2025-02-27"),
        weekly_hours=40, monthly_wage=4_000_000,
    )
    assert feb29_ok["eligible"] is True

    # 12-31 hire, 01-01 retire: 1 day, not eligible
    one_day = compute_severance(
        hire_ms=parse_date_ms("2026-12-31"), last_ms=parse_date_ms("2026-12-31"),
        weekly_hours=40, monthly_wage=4_000_000,
    )
    assert one_day["service_days"] == 1 and one_day["eligible"] is False


# --------------------------------------------------------------------------- #
# P2-4  input validation at the core level
# --------------------------------------------------------------------------- #
def test_p2_4_core_input_validation():
    with pytest.raises(ValueError):
        compute_freelancer(income=60_000_000, payment_year=1990)
    with pytest.raises(ValueError):
        compute_freelancer(income=60_000_000, payment_year=2099)
    for bad in (10**320, float("nan"), float("inf"), -1, 2e11):
        with pytest.raises(ValueError):
            compute_furusato_limit(annual_salary_jpy=6_000_000, donation_jpy=bad)
    with pytest.raises(ValueError):
        compute_housing_cgt(
            sale_price=1, acquisition_price=1,
            acq_date_ms=parse_date_ms("2020-01-01"), sale_date_ms=parse_date_ms("2024-06-01"),
        )
