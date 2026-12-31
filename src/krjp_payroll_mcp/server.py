"""MCP server entry point — KR·JP Payroll & Tax Engine.

Transport:
* HTTP (Streamable HTTP, ``/mcp``) — what MCPize hosts and remote clients connect to.
* stdio (``--stdio``) — for Claude Desktop / Cursor / local inspectors.

Every tool is deterministic: no LLM calls, no network calls, no storage of caller data.
"""

from __future__ import annotations

import logging
import sys
from os import getenv
from typing import Annotated, Any, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import __version__
from .access import require_pro
from .core import sources as SRC
from .core.compare import compare_offer
from .core.jp_furusato import compute_furusato_limit
from .core.jp_payroll import PREFS, calc_take_home
from .core.jp_payroll import RATES as JP_RATES
from .core.kr_freelancer import JOBS, compute_freelancer
from .core.kr_gift import compute_gift_tax
from .core.kr_housing_cgt import compute_housing_cgt
from .core.kr_inheritance import compute_inheritance_tax
from .core.kr_payroll import (
    KR_RATES,
    MIN_WAGE_HOURLY,
    NP_MAX_MONTHLY,
    NP_MIN_MONTHLY,
    calc_net_pay,
    calc_social_insurance,
)
from .core.kr_severance import compute_severance
from .core.num import js_round, parse_date_ms

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=getenv("LOG_LEVEL", "INFO"),
)

DISCLAIMER = (
    "General information only — an estimate from published statutory rates, not tax, legal or "
    "payroll advice. Confirm against the official notice or a licensed professional before filing."
)

INSTRUCTIONS = """Deterministic payroll and tax calculators for South Korea (2027 rates) and Japan (令和8年 / 2026 rates).
Use this server when a user asks about Korean or Japanese pay, deductions, severance, freelancer tax, gift/inheritance tax, housing capital gains tax, furusato nozei limits, or the cost of employing someone in Korea vs Japan.
All money is in the country's currency unit: KRW (won, e.g. 60000000 = 60,000,000원) and JPY (yen, e.g. 6000000 = ¥6,000,000). Pass plain integers.
Call kr_jp_statutory_rates first if you need the rate tables or effective dates.
Every response carries basis_year, sources and a disclaimer; quote the basis year when you present numbers.
Free tools (5): kr_jp_statutory_rates, kr_net_pay, kr_social_insurance, jp_take_home, jp_furusato_limit.
[PRO] tools (6, PRO plan required): kr_severance_pay, kr_freelancer_tax, kr_gift_tax, kr_inheritance_tax, kr_housing_capital_gains, kr_jp_offer_comparison."""

mcp = FastMCP(
    "KR·JP Payroll & Tax Engine",
    version=__version__,
    instructions=INSTRUCTIONS,
    mask_error_details=True,
)

TOOL_ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

# float-valued money fields that should keep their fractional part
_FLOAT_MONEY_KEYS = {"applied_daily_wage_won", "average_daily_wage_won", "ordinary_daily_wage_won"}
_WON_RANGE = (0, 10**13)
_YEN_RANGE = (0, 10**13)


def _round_money(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _round_money(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_round_money(v) for v in value]
    return value


def _clean(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: _clean(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v, key) for v in value]
    if isinstance(value, float):
        if key.endswith("_won") or key.endswith("_jpy"):
            if key in _FLOAT_MONEY_KEYS:
                return value
            return int(js_round(value))
        return round(value, 6)
    return value


def _ok(tool: str, result: dict, *, basis_year: Any, sources: list[str], notes: list[str] | None = None) -> dict:
    return {
        "ok": True,
        "tool": tool,
        "basis_year": basis_year,
        "result": _clean(result),
        "sources": sources,
        "notes": notes or [],
        "disclaimer": DISCLAIMER,
    }


def _date(text: str, field: str):
    ms = parse_date_ms(text)
    if ms is None:
        raise ToolError(f"{field} must be an ISO date (YYYY-MM-DD) like 2026-03-01 (got {text!r})")
    return ms


# --------------------------------------------------------------------------- #
# Health endpoint (MCPize / keep-alive)
# --------------------------------------------------------------------------- #
@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "healthy", "server": "kr-jp-payroll-tax", "version": __version__})


# --------------------------------------------------------------------------- #
# FREE tools
# --------------------------------------------------------------------------- #
@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_jp_statutory_rates(
    country: Annotated[
        Literal["KR", "JP", "ALL"],
        Field(description="Which country's rate tables to return: KR, JP, or ALL (default)."),
    ] = "ALL",
) -> dict[str, Any]:
    """Return the statutory rate tables behind every calculator in this server.

    Use it to quote rates, effective dates and caps, or to check which tax year is current.
    KR: national pension, health, long-term care, employment insurance (2026 and 2027),
    national-pension base income range, minimum wage, business-income withholding rates,
    and the supported tax years. JP: 協会けんぽ 令和8年度 health rate for all 47 prefectures,
    long-term care, childcare support, employees' pension, employment insurance, income-tax
    brackets and deductions.
    """
    data: dict[str, Any] = {}
    if country in ("KR", "ALL"):
        data["KR"] = {
            "supported_years": sorted(KR_RATES),
            "default_year": 2027,
            "rates": {str(y): KR_RATES[y] for y in sorted(KR_RATES)},
            "np_base_monthly_range_won": [NP_MIN_MONTHLY, NP_MAX_MONTHLY],
            "np_base_range_effective": "2026-07-01 ~ 2027-06-30",
            "minimum_wage_hourly_won": {str(y): v for y, v in MIN_WAGE_HOURLY.items()},
            "business_income_withholding": {
                "2026": {"general": 0.033, "medical_insurance_door_to_door_delivery": 0.033},
                "2027": {"general": 0.022, "medical_insurance_door_to_door_delivery": 0.033},
                "basis": "소득세법 제129조 제1항 제3호 / 법률 제22151호 부칙 제16조 (지급일 기준)",
            },
            "note": "KR_RATES values are employee shares except *_employer_* entries; np is the employee share (employer pays the same). KR employer 산재/고용안정 rates are industry/size assumptions supplied as inputs.",
            "income_tax_estimate_method": "Annualised year-end settlement estimate: compares 보험료 특별소득공제 (건강·장기요양·고용보험료, 소득세법 제52조; no 표준세액공제) with 표준세액공제 130,000원 and keeps the lower tax; monthly withholding (간이세액표) differs.",
            "child_tax_credit_won": {"1": 250000, "2": 550000, "3_or_more": "550000 + 400000 per child over 2 (tax year 2027+; 300000 for 2026)"},
        }
    if country in ("JP", "ALL"):
        data["JP"] = {
            "basis_year": 2026,
            "basis_label": "令和8年 (2026)",
            "rates": dict(JP_RATES),
            "health_insurance_by_prefecture_pct": {jp: rate for jp, rate, _ in PREFS},
            "prefecture_order": [jp for jp, _, _ in PREFS],
            "income_tax_brackets": [
                {"taxable_income_upper_jpy": None if cap == float("inf") else cap, "rate": rate, "deduction_jpy": ded}
                for cap, rate, ded in [
                    (1_949_000, 0.05, 0),
                    (3_299_000, 0.10, 97_500),
                    (6_949_000, 0.20, 427_500),
                    (8_999_000, 0.23, 636_000),
                    (17_999_000, 0.33, 1_536_000),
                    (39_999_000, 0.40, 2_796_000),
                    (float("inf"), 0.45, 4_796_000),
                ]
            ],
            "note": "Health, long-term care, childcare support and pension rates are totals; employee and employer each pay half. Employment insurance rates are split as worker 0.5% / employer 0.85%. Standard monthly remuneration is approximated by flooring the monthly wage to 10,000 yen (floors: health 58,000, pension 88,000 yen).",
            "upcoming_2027_changes": [
                "協会けんぽ 令和9年度 rates: March 2027 (2027-03分〜)",
                "雇用保険 令和9年度 rates: 2027-04-01〜",
                "厚生年金 standard remuneration ceiling: 680,000 yen from September 2027 (2027-09〜)",
                "令和9年分 所得税: the 令和9年度 tax reform outline (2026-12) keeps the 令和8年 rates/deductions; revisit after the 2027-03 rates are published",
            ],
        }
    return _ok(
        "kr_jp_statutory_rates",
        data,
        basis_year={"KR": 2027, "JP": 2026},
        sources=SRC.KR_NET_PAY + SRC.JP_TAKE_HOME,
        notes=["Rates change every January (KR) and every April/January (JP); check effective dates before relying on them."],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_net_pay(
    annual_salary_krw: Annotated[
        int, Field(ge=0, le=_WON_RANGE[1], description="Gross annual salary in KRW (won), before deductions. e.g. 60000000 for 60,000,000원/year.")
    ],
    tax_year: Annotated[int, Field(description="Tax year: 2027 (default, current) or 2026.")] = 2027,
    monthly_meal_allowance_krw: Annotated[
        int, Field(ge=0, le=1_000_000, description="Monthly non-taxable meal allowance in KRW (meal allowance is tax-free up to 200,000원/month). Default 0."),
    ] = 0,
    dependents: Annotated[int, Field(ge=1, le=10, description="Number of people in the basic-deduction household, including the person (1 = single). Default 1.")] = 1,
    children: Annotated[int, Field(ge=0, le=10, description="Number of children for the child tax credit (only used when child_tax_credit=true). Default 0.")] = 0,
    child_tax_credit: Annotated[bool, Field(description="Apply the child tax credit (자녀세액공제). Default false.")] = False,
) -> dict[str, Any]:
    """South Korea — take-home pay for a salaried employee (연봉 실수령액).

    Returns monthly and annual national pension, health insurance, long-term care, employment
    insurance, income tax and local income tax, and the monthly net pay. Use for questions like
    "What is the monthly take-home on a 60 million won salary in 2027?" or "How much income tax
    does a Korean employee pay?".
    The income tax is an annualised year-end settlement estimate: earned-income deduction,
    basic deduction, pension deduction, and whichever is cheaper between the insurance-premium
    special income deduction (건강·장기요양·고용보험료, 소득세법 제52조 — no standard credit) and
    the 130,000원 standard tax credit. Monthly payroll withholding uses the NTS simplified
    table (간이세액표) and can differ by tens of thousands of won per month.
    """
    try:
        result = calc_net_pay(
            annual_salary_krw,
            tax_year=tax_year,
            monthly_meal_allowance_krw=monthly_meal_allowance_krw,
            dependents=dependents,
            children=children,
            child_tax_credit=child_tax_credit,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_net_pay",
        result,
        basis_year=tax_year,
        sources=SRC.KR_NET_PAY,
        notes=[
            "Annualised year-end settlement estimate (annual deductions taken once, divided by 12); monthly withholding (간이세액표) can differ by tens of thousands of won per month.",
            "Income tax keeps the lower of: insurance-premium special income deduction (건강·장기요양·고용보험료, 소득세법 제52조; no 표준세액공제) or no insurance deduction + 표준세액공제 130,000원 — see result.deduction_method.",
            "health/long-term-care/employment insurance are computed on monthly gross excluding tax-free meal allowance.",
            "Result field names: result.income_tax_annual_won includes only income tax; local income tax (10%) is in result.local_income_tax_annual_won.",
        ] + (
            [
                f"children={children} was given but child_tax_credit=false, so the child tax credit (자녀세액공제) was NOT applied."
            ]
            if children > 0 and not child_tax_credit
            else []
        ),
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_social_insurance(
    monthly_gross_krw: Annotated[
        int, Field(ge=0, le=_WON_RANGE[1], description="Monthly gross wage in KRW (won). e.g. 5000000 for 5,000,000원/month.")
    ],
    tax_year: Annotated[int, Field(description="Tax year: 2027 (default, current) or 2026.")] = 2027,
    industrial_accident_pct: Annotated[
        float, Field(ge=0, le=20, description="Employer-only 산재보험 (industrial accident) rate in percent, industry-specific. Default 0.7 (assumption)."),
    ] = 0.7,
    stability_employment_pct: Annotated[
        float, Field(ge=0, le=1, description="Employer-only 고용안정·직업능력개발 rate in percent (0.25 for employers under 150 workers). Default 0.25."),
    ] = 0.25,
) -> dict[str, Any]:
    """South Korea — the four social insurances (4대보험) for one month of wages, employee and employer side.

    Returns national pension (capped at the 6,590,000원 base range), health insurance,
    long-term care, employment insurance, plus employer-only stability and industrial accident
    items, with employee/employer totals. Use for "What are the 4 insurances on a 5M won salary?"
    or "How much does an employer pay on top of a Korean salary?".
    """
    try:
        result = calc_social_insurance(
            monthly_gross_krw,
            tax_year=tax_year,
            industrial_accident_pct=industrial_accident_pct,
            stability_employment_pct=stability_employment_pct,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_social_insurance",
        result,
        basis_year=tax_year,
        sources=SRC.KR_SOCIAL_INSURANCE,
        notes=["National pension base is clamped to 410,000~6,590,000원; health/LTC/employment use the full monthly wage."],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def jp_take_home(
    annual_salary_jpy: Annotated[
        int, Field(ge=0, le=_YEN_RANGE[1], description="Gross annual salary (年収) in JPY (yen), including bonus. e.g. 6000000 for ¥6,000,000.")
    ],
    prefecture: Annotated[
        str,
        Field(max_length=32, description="Prefecture of the employer's office: Japanese name (東京都 or 東京), English name (Tokyo), or index 0-46 (also as a numeric string). Default 東京都."),
    ] = "東京都",
    age_bracket: Annotated[
        Literal["lt40", "40to64", "ge65"],
        Field(description="Age bracket for long-term care insurance: lt40 (<40), 40to64 (40-64, adds 1.62% total), ge65 (65+). Default lt40."),
    ] = "lt40",
    bonus_pct: Annotated[
        float, Field(ge=0, le=100, description="Share of annual salary paid as bonus in percent (0-100). Bonus is subject to its own insurance caps. Default 0."),
    ] = 0,
    spouse_deduction_jpy: Annotated[
        int, Field(description="Spouse deduction: 0 (none), 380000 (spouse income <= 1.03M yen), or 480000 (spouse 70+). Default 0."),
    ] = 0,
    dependents_general: Annotated[int, Field(ge=0, le=5, description="General dependents aged 16-18 or 23-69 (380,000 yen each). Default 0.")] = 0,
    dependents_specific: Annotated[int, Field(ge=0, le=5, description="Specific dependents aged 19-22 (630,000 yen each). Default 0.")] = 0,
    other_deductions_jpy: Annotated[int, Field(ge=0, le=100_000_000, description="Other annual deductions (life insurance, iDeCo, etc.) in JPY. Default 0.")] = 0,
) -> dict[str, Any]:
    """Japan — take-home pay (手取り) for a salaried employee under 令和8年 (2026) rates.

    Returns salary-income deduction, employee social insurance (health by prefecture,
    childcare support, long-term care, employees' pension, employment insurance), income tax
    with reconstruction surtax, resident tax, and annual/monthly take-home pay.
    Use for "What is the take-home on a 6 million yen salary in Tokyo?" or "How much is deducted
    from a Japanese salary?".
    Assumes a 協会けんぽ (employees' health insurance) member paid only through salary; insurance
    uses 令和8年度 rates, income tax uses 令和8年分 rules.
    """
    try:
        result = calc_take_home(
            annual_salary_jpy=annual_salary_jpy,
            bonus_pct=bonus_pct,
            age_bracket=age_bracket,
            prefecture=prefecture,
            spouse_deduction_jpy=spouse_deduction_jpy,
            dependents_general=dependents_general,
            dependents_specific=dependents_specific,
            other_deductions_jpy=other_deductions_jpy,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "jp_take_home",
        result,
        basis_year=2026,
        sources=SRC.JP_TAKE_HOME,
        notes=[
            "Approximation: standard monthly remuneration (標準報酬月額) is the monthly wage floored to 10,000 yen instead of the official grade table; floors 58,000 yen (health) and 88,000 yen (pension); health/childcare cap 1,390,000 yen, pension cap 650,000 yen.",
            "Resident tax is computed for a full year at the standard 10% income levy plus the 5,000 yen per-capita levy (4,000 + 1,000 forest tax); 調整控除 follows the 地方税法 formula on taxable resident income.",
            "令和9年度 (2027) changes are not yet applied: 協会けんぽ rates from March 2027, 雇用保険 from April 2027, pension standard-remuneration ceiling 680,000 yen from September 2027.",
        ],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def jp_furusato_limit(
    annual_salary_jpy: Annotated[
        int, Field(ge=0, le=_YEN_RANGE[1], description="Gross annual salary (年収) in JPY (yen). e.g. 6000000 for ¥6,000,000.")
    ],
    spouse: Annotated[bool, Field(description="Claiming the spouse deduction (38万円). Default false.")] = False,
    dependents_general: Annotated[int, Field(ge=0, le=5, description="General dependents (16-18, 23-69). Default 0.")] = 0,
    dependents_specific: Annotated[int, Field(ge=0, le=5, description="Specific dependents aged 19-22. Default 0.")] = 0,
    other_deductions_jpy: Annotated[int, Field(ge=0, le=100_000_000, description="Other annual deductions in JPY (life insurance, iDeCo...). Default 0.")] = 0,
    donation_jpy: Annotated[
        int | None,
        Field(ge=0, le=10**11, description="Optional: a donation amount in JPY (0 to 10^11) to break down the income-tax, resident basic and special deductions and the out-of-pocket cost. Omit to only get the limit."),
    ] = None,
) -> dict[str, Any]:
    """Japan — ふるさと納税 donation limit (控除上限額) and deduction breakdown for 令和8年 (2026).

    Returns the resident income levy (所得割額), marginal income tax rate, the donation limit
    (所得割額×20% ÷ (90% − 所得税率×1.021) + 2,000円), and — if donation_jpy is given — the
    income-tax, resident basic and resident special deductions with the net out-of-pocket cost.
    Use for "How much can I donate with furusato nozei on a 6M yen salary?" or "If I donate
    100,000 yen, how much do I actually pay?".
    """
    try:
        result = compute_furusato_limit(
            annual_salary_jpy=annual_salary_jpy,
            spouse=spouse,
            dependents_general=dependents_general,
            dependents_specific=dependents_specific,
            other_deductions_jpy=other_deductions_jpy,
            donation_jpy=donation_jpy,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "jp_furusato_limit",
        result,
        basis_year=2026,
        sources=SRC.JP_FURUSATO,
        notes=[
        "Social insurance is approximated at 15% of salary, matching the standard 控除上限額目安 formula.",
        "Basis: 令和8年 (2026) salary-income and basic deductions (基礎控除 tapers above 23.5M yen total income).",
    ],
    )


# --------------------------------------------------------------------------- #
# PRO tools
# --------------------------------------------------------------------------- #
@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_severance_pay(
    hire_date: Annotated[str, Field(max_length=10, description="Employment start date, ISO format YYYY-MM-DD.")],
    last_working_date: Annotated[str, Field(max_length=10, description="Last working day (inclusive), ISO format YYYY-MM-DD.")],
    monthly_wage_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Base monthly wage in KRW, including fixed allowances.")],
    weekly_contract_hours: Annotated[float, Field(ge=0, le=80, description="Contracted weekly working hours (15h minimum for statutory severance). Default 40.")] = 40,
    three_month_wage_total_krw: Annotated[
        int | None, Field(ge=0, le=_WON_RANGE[1], description="Optional: actual total wages for the 3 months before retirement in KRW. If omitted, monthly_wage × 3 is used."),
    ] = None,
    annual_bonus_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Total annual bonus in KRW; 3/12 is added to the 3-month wage total. Default 0.")] = 0,
    annual_leave_pay_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Unused annual leave pay in KRW; 3/12 is added to the 3-month wage total. Default 0.")] = 0,
    include_bonus_in_ordinary_wage: Annotated[bool, Field(description="Whether the annual bonus counts in ordinary wage (통상임금). Default false.")] = False,
    payment_date: Annotated[str | None, Field(max_length=10, description="Optional: actual payment date YYYY-MM-DD to compute late-payment interest (20%/year after the 14-day deadline).")] = None,
) -> dict[str, Any]:
    """[PRO] South Korea — statutory severance pay (퇴직금) with retirement income tax (퇴직소득세).

    Computes the 3-month average wage period, average daily wage, ordinary-wage floor
    (통상임금 하한, 근로기준법 제2조 제2항), eligibility (1 calendar year + 15 hours/week),
    severance pay, tax-law service years, retirement income tax with its deductions, net
    after tax, the 14-day payment deadline, late interest and the IRP deposit obligation
    (over 3,000,000원). Fixed-salary employees usually hit the ordinary-wage floor, which
    raises severance above 1 month per year (about 1.15 months at a 40-hour week).
    Use for "How much severance should an employee get after 5 years on 4M won/month?"
    or "What tax is withheld on a 30 million won severance?".
    """
    require_pro("kr_severance_pay")
    hire_ms = _date(hire_date, "hire_date")
    last_ms = _date(last_working_date, "last_working_date")
    paid_ms = _date(payment_date, "payment_date") if payment_date else None
    try:
        result = compute_severance(
            hire_ms=hire_ms,
            last_ms=last_ms,
            weekly_hours=weekly_contract_hours,
            monthly_wage=monthly_wage_krw,
            wage_3m=three_month_wage_total_krw or 0,
            annual_bonus=annual_bonus_krw,
            annual_leave_pay=annual_leave_pay_krw,
            include_bonus_in_ordinary=include_bonus_in_ordinary_wage,
            paid_ms=paid_ms,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_severance_pay",
        result,
        basis_year=2027,
        sources=SRC.KR_SEVERANCE,
        notes=[
            "Average wage = (3-month wages + bonus×3/12 + leave pay×3/12) ÷ calendar days in the 3 months before retirement.",
            "Applied daily wage = max(average daily wage, ordinary daily wage, 근로기준법 제2조 제2항 floor), rounded up to 0.01 won; severance = applied daily × 30 × days ÷ 365.",
            "Eligibility: 1 calendar year or more of continuous service (retirement date >= hire date + 1 year; 365 days in a leap year is not enough) and 15+ contracted hours per week.",
            "Retirement income tax brackets/deductions are unchanged for 2027 (basis_year shows the current law date); IRP deposit is required over 3,000,000원 except for 55+ retirees.",
        ],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_freelancer_tax(
    gross_income_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Annual business income (gross payments) in KRW.")],
    job_code: Annotated[
        str | None,
        Field(max_length=16, description="Industry code for the expense rate: 940909 programmer (default), 940100 writer, 940306 creator, 940903 instructor, 940600 advisor, 940301 composer, 940200 artist, 940920 tutor, 940500 entertainment, 940913 driver, 940918 quick-service, 940303 model."),
    ] = None,
    job_name: Annotated[str | None, Field(max_length=64, description="Optional Korean job name to look up instead of job_code, e.g. '컴퓨터프로그래머'.")] = None,
    prior_year_income_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Prior-year business income in KRW (decides simple vs standard expense rate; >= 48M won also triggers the 20% no-bookkeeping penalty). Default 0.")] = 0,
    is_new_business: Annotated[bool, Field(description="First year of business (simple expense rate always allowed). Default false.")] = False,
    expense_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Actual documented expenses in KRW, for the bookkeeping option. Default 0.")] = 0,
    dependents: Annotated[int, Field(ge=1, le=10, description="Household members for the 1.5M won personal deduction (including self). Default 1.")] = 1,
    yellow_umbrella_krw: Annotated[int, Field(ge=0, le=10_000_000, description="노란우산공제 contributions in KRW (capped by income). Default 0.")] = 0,
    has_wage_income: Annotated[bool, Field(description="Also has salary income (standard tax credit of 70,000 won is then not applied). Default false.")] = False,
    double_entry_bookkeeping: Annotated[bool, Field(description="Double-entry bookkeeping (adds the bookkeeping tax credit, max 1,000,000 won). Default false.")] = False,
    payment_year: Annotated[
        int, Field(ge=2026, le=2029, description="Year the income is PAID: 2027 (default) uses the new 2.2% withholding; 2026 uses 3.3%."),
    ] = 2027,
    income_kind: Annotated[
        Literal["general", "exempt_3pct"],
        Field(description="'general' for ordinary freelance services (2.2% from 2027); 'exempt_3pct' for medical/health services, insurance agents, door-to-door or drink delivery sellers (stays 3.3%)."),
    ] = "general",
) -> dict[str, Any]:
    """[PRO] South Korea — freelancer withholding (3.3% → 2.2% from 2027) and the May comprehensive income tax settlement.

    Compares two filing options: (A) expense-rate filing (단순/기준경비율) and (B) bookkeeping with
    actual expenses, showing the May refund (positive) or extra payment (negative) for each against
    the tax already withheld, plus the 20% no-bookkeeping penalty when it applies.
    Use for "As a freelancer earning 60M won, how much tax do I pay in May?" or "How much is
    withheld from a freelancer invoice in 2027?".
    Note the 2027 change: business income paid on or after 2027-01-01 is withheld at 2% + 0.2%
    local (2.2%), except the listed occupations that stay at 3.3%; the rate follows the PAYMENT date.
    """
    require_pro("kr_freelancer_tax")
    try:
        result = compute_freelancer(
            income=gross_income_krw,
            job_code=job_code,
            job_name=job_name,
            prev_income=prior_year_income_krw,
            is_new=is_new_business,
            expense=expense_krw,
            family=dependents,
            yellow=yellow_umbrella_krw,
            has_wage=has_wage_income,
            double_entry=double_entry_bookkeeping,
            payment_year=payment_year,
            income_kind=income_kind,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_freelancer_tax",
        result,
        basis_year=payment_year,
        sources=SRC.KR_FREELANCER,
        notes=[
            "refund_option_a_won / refund_option_b_won: positive = May refund, negative = extra tax to pay in May.",
            "Option A assumes no documented main expenses; option B uses expense_krw as given.",
            "Expense rates are the 2025년 귀속 기준 경비율 고시 (result.expense_rate_basis_year = 2025); a newer NTS notice for 2026/2027 income should replace them. 기준경비율 cap multiplier: 2.8x (간편장부대상자) / 3.4x (복식부기의무자, prior-year income >= 75M won).",
            "No-bookkeeping penalty (prior-year income >= 48M won): 20% of computed tax, at least 0.07% of gross income. Yellow-umbrella deduction cap: 6M/5M/4M/2M won by business income (조특법 제86조의3).",
            "available job codes: " + ", ".join(f"{code}={job['name']}" for code, job in JOBS.items()),
        ],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_gift_tax(
    gift_amount_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Value of the gift in KRW.")],
    relation: Annotated[
        Literal["spouse", "ancestor", "descendant", "relative", "none"],
        Field(description="Relationship of the donor: spouse, ancestor (parent/grandparent), descendant (child), relative (other kin), none (unrelated)."),
    ],
    minor: Annotated[bool, Field(description="For ancestor donors: whether the recipient is a minor (deduction 20M won instead of 50M). Default false.")] = False,
    generation_skip: Annotated[bool, Field(description="Generation-skipping gift (세대생략): +30% surcharge (+40% if minor and over 2 billion won). Default false.")] = False,
    debt_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Debt taken on with the gift in KRW. Default 0.")] = 0,
    marriage_gift_used_krw: Annotated[int, Field(ge=0, le=100_000_000, description="Marriage/childbirth gift deduction used in KRW (cap 100M won). Default 0.")] = 0,
    prior_gift_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Taxable gifts from the same donor in the prior 10 years (counted when >= 10M won) in KRW. Default 0.")] = 0,
    prior_deduction_used_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Deduction already used in the prior 10 years in KRW. Default 0.")] = 0,
    prior_tax_base_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Prior gift's tax base in KRW (for the prior-tax credit ratio). Default 0.")] = 0,
    prior_tax_paid_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Prior gift tax already paid in KRW. Default 0.")] = 0,
    filed_on_time: Annotated[bool, Field(description="Filed within 3 months (adds the 3% filing tax credit). Default false.")] = False,
) -> dict[str, Any]:
    """[PRO] South Korea — gift tax (증여세) with relationship deductions, 10-year aggregation and generation-skipping surcharge.

    Returns the deduction limit, applied deduction and marriage gift deduction (직계존속으로부터
    받은 증여에만 적용 — relation must be "ancestor"), tax base, bracket rate, calculated tax,
    generation-skipping surcharge, prior-tax credit, filing credit (3%), and the payable tax
    (floored to the 10-won, zero below the 500,000 won tax minimum).
    Use for "How much gift tax if a parent gives 300 million won to a child?" or "Is a spouse gift
    under 600 million won tax free?".
    """
    require_pro("kr_gift_tax")
    try:
        result = compute_gift_tax(
            relation=relation,
            gift_amount=gift_amount_krw,
            minor=minor,
            generation_skip=generation_skip,
            debt=debt_krw,
            marriage_gift_used=marriage_gift_used_krw,
            prior_gift=prior_gift_krw,
            prior_deduction_used=prior_deduction_used_krw,
            prior_tax_base=prior_tax_base_krw,
            prior_tax_paid=prior_tax_paid_krw,
            filed_on_time=filed_on_time,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_gift_tax",
        result,
        basis_year=2027,
        sources=SRC.KR_GIFT,
        notes=[
            "Marriage/childbirth deduction (혼인·출산 증여재산공제, 상증법 제53조의2) applies only when the donor is a direct ascendant (relation='ancestor').",
            "Basis: 상속세 및 증여세법 (법률 제22150호, 2027-01-01 시행) — ordinary deduction amounts unchanged from 2026.",
        ],
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_inheritance_tax(
    estate_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Gross estate value in KRW.")],
    debt_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Debts and funeral costs in KRW. Default 0.")] = 0,
    prior_gift_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Gifts given within 10 years before death, added back in KRW. Default 0.")] = 0,
    prior_gift_deduction_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Gift-tax deduction already received on those prior gifts (상증법 제53조·제53조의2·제54조). Used for the 제24조 overall deduction cap. Default 0.")] = 0,
    gift_tax_paid_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Gift tax already paid on those gifts, credited in KRW. Default 0.")] = 0,
    financial_assets_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Net financial assets (cash, deposits, securities) in KRW for the finance deduction. Default 0.")] = 0,
    children: Annotated[int, Field(ge=0, le=12, description="Number of children (50M won deduction each). Default 0.")] = 0,
    minor_children: Annotated[int, Field(ge=0, le=12, description="Number of minor children (minor deduction). Used only when minor_children_ages is omitted — then the youngest-age approximation applies. Default 0.")] = 0,
    youngest_minor_age: Annotated[int, Field(ge=0, le=18, description="Age of the youngest minor child (approximation 10M × minor_children × (19 - age), used only when minor_children_ages is omitted). Default 0.")] = 0,
    minor_children_ages: Annotated[list[int] | None, Field(description="Exact ages of the minor children (0-18), e.g. [5, 15]. Each child gets 10M × (19 - age) per 상증법 제20조. Recommended over youngest_minor_age. Default omitted.")] = None,
    elderly_dependents: Annotated[int, Field(ge=0, le=6, description="Number of dependent parents aged 65+ (50M won each). Default 0.")] = 0,
    has_spouse: Annotated[bool, Field(description="The deceased has a surviving spouse. Default false.")] = False,
    spouse_inherited_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Amount the spouse actually inherits in KRW; 0 = use the statutory share 1.5/(children+1.5). Default 0.")] = 0,
    cohabiting_house_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Value of a house inherited by a cohabiting relative (capped at 600M won). Default 0.")] = 0,
    generation_skip: Annotated[bool, Field(description="Skipped generation (grandchildren inheriting): +30% surcharge. Default false.")] = False,
) -> dict[str, Any]:
    """[PRO] South Korea — inheritance tax (상속세) with personal, lump-sum, spouse, finance and house deductions.

    Returns taxable estate, deductions item by item with the selected mode, tax base, gross tax,
    generation-skipping surcharge (+30%), gift-tax credit, filing credit (3%) and final tax.
    금융재산 상속공제: 20M won or less in full; above that max(20% of net financial assets, 20M),
    capped at 200M won (상증법 제22조). The total deduction is capped by 제24조 (taxable estate
    minus added prior gifts net of their gift deduction) and tax is not imposed when the tax base
    is under 500,000 won (제25조②). Pass minor_children_ages for exact minor deductions.
    Use for "What inheritance tax on a 1.5 billion won estate with a spouse and two children?".
    """
    require_pro("kr_inheritance_tax")
    try:
        result = compute_inheritance_tax(
            estate=estate_krw,
            debt=debt_krw,
            prior_gift=prior_gift_krw,
            prior_gift_deduction=prior_gift_deduction_krw,
            gift_tax_paid=gift_tax_paid_krw,
            financial_assets=financial_assets_krw,
            children=children,
            minor_children=minor_children,
            youngest_minor_age=youngest_minor_age,
            minor_children_ages=minor_children_ages,
            elderly_dependents=elderly_dependents,
            has_spouse=has_spouse,
            spouse_inherited=spouse_inherited_krw,
            cohabiting_house=cohabiting_house_krw,
            generation_skip=generation_skip,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    notes = [
        "Financial-asset deduction (제22조): <=20M won in full; above that max(20%, 20M won), cap 200M won.",
        "Overall deduction cap (제24조): deduction total <= taxable estate - (prior gifts added - gift deduction on them), when the taxable estate exceeds 500M won. Pass prior_gift_deduction_krw to model that gift deduction.",
        "Tax minimum (제25조②): no tax when the tax base is under 500,000 won (not when the computed tax is).",
    ]
    if minor_children_ages is None and minor_children > 0:
        notes.append(
            "minor deduction used the youngest-age approximation; pass minor_children_ages=[...] for each child's exact 10M x (19 - age) amount."
        )
    notes.append("Generation-skipping surcharge is approximated at 30% of the whole computed tax.")
    return _ok("kr_inheritance_tax", result, basis_year=2027, sources=SRC.KR_INHERITANCE, notes=notes)


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_housing_capital_gains(
    sale_price_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Sale price (양도가액) in KRW.")],
    acquisition_price_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Acquisition price (취득가액) in KRW.")],
    acquisition_date: Annotated[str, Field(max_length=10, description="Acquisition date YYYY-MM-DD (decides the holding/residence period and the 2017-08-03 adjusted-area rule).")],
    sale_date: Annotated[str, Field(max_length=10, description="Sale date YYYY-MM-DD (2026 or later; also determines the transfer_year rules).")],
    costs_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Necessary expenses (acquisition tax, brokerage, etc.) in KRW. Default 0.")] = 0,
    residence_years: Annotated[float, Field(ge=0, le=60, description="Years the owner actually lived in the house (for the 1-house long-term deduction table and the 250M/30e8 10-year basic deduction). Default 0.")] = 0,
    houses_owned: Annotated[int, Field(ge=1, le=3, description="Houses owned at sale: 1, 2 or 3 (3 = three or more). Default 1.")] = 1,
    adjusted_area: Annotated[bool, Field(description="Property is in a regulated area (조정대상지역) at sale — enables the multi-house surcharge. Default false.")] = False,
    acquired_in_adjusted_area: Annotated[bool, Field(description="The house was in a regulated area (조정대상지역) WHEN ACQUIRED (applies to acquisitions on/after 2017-08-03). Then the 1-house exemption needs 2 years of residence (소득세법 시행령 제154조). Default false.")] = False,
    transfer_year: Annotated[
        Literal["2026", "2027", "2028", "2029"] | None,
        Field(description="Year of the transfer: 2026, 2027, 2028, or 2029 (2029 = 2029 or later). Omit to derive it from sale_date (recommended); a value that contradicts sale_date is rejected."),
    ] = None,
    relief: Annotated[
        Literal["none", "senior", "young"],
        Field(description="Relocation relief: none, senior (60+ moving out of the capital region), young (under 60 acquiring outside the capital region). Applies to 2027/2028 transfers only."),
    ] = "none",
) -> dict[str, Any]:
    """[PRO] South Korea — capital gains tax on a house (주택 양도소득세) for transfers 2026–2029.

    Applies the 1-house exemption (sale ≤ 1.2B won, held 2+ years, and 2 years of residence when
    the house was acquired in a regulated area on/after 2017-08-03 — pass acquired_in_adjusted_area),
    high-value proration over the exemption, long-term holding deduction (표1/표2, with the 2028
    long-residence income-deduction rule), the 2,500,000 won basic deduction (25M won long-residence
    basic deduction from 2027), short-term 60/70% rates, multi-house surcharges (2027 +5/+10%p,
    2028 +10/+15%p, 2029+ +20/+30%p) and relocation relief, plus 10% local income tax.
    The transfer-year rules follow sale_date; an explicit transfer_year that contradicts it is rejected.
    Use for "If I sell an apartment for 1.5 billion won after living in it 8 years, what is the tax?"
    or "What is the capital gains tax on a short-term flip?".
    """
    require_pro("kr_housing_capital_gains")
    acq_ms = _date(acquisition_date, "acquisition_date")
    sale_ms = _date(sale_date, "sale_date")
    if sale_ms < acq_ms:
        raise ToolError("sale_date must not be earlier than acquisition_date")
    try:
        result = compute_housing_cgt(
            sale_price=sale_price_krw,
            acquisition_price=acquisition_price_krw,
            costs=costs_krw,
            acq_date_ms=acq_ms,
            sale_date_ms=sale_ms,
            residence_years=residence_years,
            houses_owned=houses_owned,
            adjusted_area=adjusted_area,
            acquired_in_adjusted_area=acquired_in_adjusted_area,
            transfer_year=transfer_year,
            relief=relief,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    notes = [
        "transfer_year is derived from sale_date (2026, 2027, 2028, 2029 = 2029 or later).",
        "1-house exemption needs 2 years of holding, sale price <= 1.2B won, and — for a house acquired in a regulated area on/after 2017-08-03 (acquired_in_adjusted_area=true) — 2 years of residence (시행령 제154조). See result.exemption_blocked_reason.",
    ]
    if result.get("residence_requirement_applied") and not result.get("residence_requirement_met"):
        notes.append("Exemption denied: acquired in a regulated area and residence is under 2 years — taxed with table 1 (holding-period) rates.")
    if adjusted_area and not acquired_in_adjusted_area and not result.get("is_multi_house"):
        notes.append("adjusted_area is true only at sale; if the house was also in a regulated area when acquired (on/after 2017-08-03), set acquired_in_adjusted_area=true for the residence requirement.")
    return _ok(
        "kr_housing_capital_gains",
        result,
        basis_year=int(result["transfer_year"]),
        sources=SRC.KR_HOUSING_CGT,
        notes=notes,
    )


@mcp.tool(annotations=TOOL_ANNOTATIONS)
def kr_jp_offer_comparison(
    kr_annual_salary_krw: Annotated[int, Field(ge=0, le=_WON_RANGE[1], description="Gross annual salary of the Korea offer in KRW.")],
    jp_annual_salary_jpy: Annotated[int, Field(ge=0, le=_YEN_RANGE[1], description="Gross annual salary of the Japan offer in JPY.")],
    kr_tax_year: Annotated[int, Field(description="Korean tax year: 2027 (default) or 2026.")] = 2027,
    kr_monthly_meal_allowance_krw: Annotated[int, Field(ge=0, le=1_000_000, description="Korean monthly meal allowance (tax-free up to 200,000 won). Default 0.")] = 0,
    kr_dependents: Annotated[int, Field(ge=1, le=10, description="Korean basic-deduction household size. Default 1.")] = 1,
    kr_children: Annotated[int, Field(ge=0, le=10, description="Children for the Korean child tax credit. Default 0.")] = 0,
    kr_child_tax_credit: Annotated[bool, Field(description="Apply the Korean child tax credit. Default false.")] = False,
    kr_industrial_accident_pct: Annotated[float, Field(ge=0, le=20, description="Korean employer 산재보험 rate % (industry-specific). Default 0.7.")] = 0.7,
    kr_stability_employment_pct: Annotated[float, Field(ge=0, le=1, description="Korean employer stability-fund rate % (0.25 under 150 workers). Default 0.25.")] = 0.25,
    jp_prefecture: Annotated[str, Field(max_length=32, description="Prefecture of the Japanese employer's office (e.g. 東京都 or Tokyo). Default 東京都.")] = "東京都",
    jp_age_bracket: Annotated[Literal["lt40", "40to64", "ge65"], Field(description="Japanese employee age bracket. Default lt40.")] = "lt40",
    jp_bonus_pct: Annotated[float, Field(ge=0, le=100, description="Share of the Japanese salary paid as bonus (%). Default 0.")] = 0,
    jp_spouse_deduction_jpy: Annotated[int, Field(description="Japanese spouse deduction: 0 / 380000 / 480000. Default 0.")] = 0,
    jp_dependents_general: Annotated[int, Field(ge=0, le=5, description="Japanese general dependents. Default 0.")] = 0,
    jp_dependents_specific: Annotated[int, Field(ge=0, le=5, description="Japanese specific dependents (19-22). Default 0.")] = 0,
    jp_other_deductions_jpy: Annotated[int, Field(ge=0, le=100_000_000, description="Other Japanese annual deductions in JPY. Default 0.")] = 0,
    jp_workers_comp_pct: Annotated[float, Field(ge=0, le=20, description="Japanese employer 労災 rate % (industry-specific). Default 0.3.")] = 0.3,
    jp_employment_insurance_employer_pct: Annotated[float, Field(ge=0, le=5, description="Japanese employer 雇用保険 rate % (令和8年度 general business 0.85%). Default 0.85.")] = 85 / 100,
    jp_retirement_reserve_pct: Annotated[float, Field(ge=0, le=30, description="Optional Japanese retirement reserve % of salary (not statutory). Default 0.")] = 0,
    jp_childcare_levy_pct: Annotated[float, Field(ge=0, le=5, description="Japanese employer-only 子ども・子育て拠出金 rate % of the pension standard remuneration (令和8年度 0.36%). Default 0.36.")] = 0.36,
    jpy_krw_per_100: Annotated[
        float | None,
        Field(gt=0, lt=100000, description="Optional: KRW per 100 JPY (e.g. 950 if ¥100 = ₩950) to add a converted comparison. Omit to skip currency conversion."),
    ] = None,
) -> dict[str, Any]:
    """[PRO] Korea vs Japan — compare two job offers on employee net pay and total employer cost.

    Runs both engines side by side: Korea (2027: 4 insurances + annualised settlement income tax +
    employer social insurance + statutory severance accrual of 1/12) and Japan (令和8年: 協会けんぽ/
    pension/employment insurance + income and resident tax + matched employer share + 雇用保険
    employer 0.85% + 労災 0.3% + 子ども・子育て拠出金 0.36% + optional retirement reserve). Returns
    gross, employee deductions, net (annual and monthly), employer social insurance, employer total
    cost and the net-to-cost ratio (fractions, e.g. 0.78 — not rounded to 1) for each country, and
    (when jpy_krw_per_100 is supplied) the converted comparison with the FX rate preserved.
    Use for "I have a 90M won offer in Seoul and a 7M yen offer in Tokyo — which is better?" or to
    model the cost of employing one person in Korea vs Japan.
    Employer items that depend on industry (산재, 労災) and size (stability fund) are inputs, not facts.
    """
    require_pro("kr_jp_offer_comparison")
    try:
        result = compare_offer(
            kr_annual_salary_krw=kr_annual_salary_krw,
            jp_annual_salary_jpy=jp_annual_salary_jpy,
            kr_tax_year=kr_tax_year,
            kr_monthly_meal_allowance_krw=kr_monthly_meal_allowance_krw,
            kr_dependents=kr_dependents,
            kr_children=kr_children,
            kr_child_tax_credit=kr_child_tax_credit,
            kr_industrial_accident_pct=kr_industrial_accident_pct,
            kr_stability_employment_pct=kr_stability_employment_pct,
            jp_bonus_pct=jp_bonus_pct,
            jp_age_bracket=jp_age_bracket,
            jp_prefecture=jp_prefecture,
            jp_spouse_deduction_jpy=jp_spouse_deduction_jpy,
            jp_dependents_general=jp_dependents_general,
            jp_dependents_specific=jp_dependents_specific,
            jp_other_deductions_jpy=jp_other_deductions_jpy,
            jp_workers_comp_pct=jp_workers_comp_pct,
            jp_employment_insurance_employer_pct=jp_employment_insurance_employer_pct,
            jp_retirement_reserve_pct=jp_retirement_reserve_pct,
            jp_childcare_levy_pct=jp_childcare_levy_pct,
            jpy_krw_per_100=jpy_krw_per_100,
        )
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    return _ok(
        "kr_jp_offer_comparison",
        result,
        basis_year={"KR": kr_tax_year, "JP": 2026},
        sources=SRC.OFFER_COMPARISON,
        notes=result["assumptions"]
        + [
            "KR side uses Korea 2027 rates; JP side uses Japan 令和8年 (2026) rates (health rates 令和8年度).",
            "Ratio fields (employee_net_rate, net_to_employer_cost, gross_ratio_jp_over_kr, net_ratio_jp_over_kr) and jpy_krw_per_100 are returned as fractions/decimals, not rounded to integers.",
        ],
    )


# --------------------------------------------------------------------------- #
# Example prompts (shown by MCPize and MCP clients)
# --------------------------------------------------------------------------- #
@mcp.prompt()
def compare_korea_japan_offer(job_title: str = "software engineer", kr_offer_krw: int = 90000000, jp_offer_jpy: int = 8000000) -> str:
    """Compare a Korea offer and a Japan offer on take-home pay and employer cost."""
    return (
        f"The user is comparing two offers for a {job_title} role: {kr_offer_krw:,} KRW in Seoul and "
        f"{jp_offer_jpy:,} JPY in Tokyo. Call kr_jp_offer_comparison with these figures (ask for the FX "
        "rate only if the user wants a converted comparison), then explain employee net pay, employer "
        "total cost and the assumptions, citing the basis years."
    )


@mcp.prompt()
def korean_severance_check(hire_date: str = "2021-01-01", last_working_date: str = "2026-12-31", monthly_wage_krw: int = 4000000) -> str:
    """Estimate Korean statutory severance pay and retirement income tax."""
    return (
        f"Call kr_severance_pay with hire_date={hire_date}, last_working_date={last_working_date}, "
        f"monthly_wage_krw={monthly_wage_krw}. Explain eligibility, the applied daily wage, the "
        "severance amount, retirement income tax and the IRP deposit rule if it applies."
    )


@mcp.prompt()
def freelancer_withholding_2027(gross_income_krw: int = 60000000, payment_year: int = 2027) -> str:
    """Korean freelancer withholding and May settlement for 2027 payments."""
    return (
        f"Call kr_freelancer_tax with gross_income_krw={gross_income_krw} and payment_year={payment_year}. "
        "State the withholding rate that applies to payments in that year, the expected May refund or "
        "extra payment under the expense-rate and bookkeeping options, and that the rate follows the payment date."
    )


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def main() -> None:
    from .access import configured_pro_plan_ids, is_hosted, open_mode

    if is_hosted() and not configured_pro_plan_ids():
        logging.getLogger("krjp_payroll_mcp.access").error(
            "Hosted runtime without PRO_PLAN_ID/TEAM_PLAN_ID: PRO tools stay fail-closed."
        )
    elif not is_hosted() and not configured_pro_plan_ids() and open_mode():
        logging.getLogger("krjp_payroll_mcp.access").warning(
            "Open mode (ALLOW_OPEN_MODE/MCP_OPEN_MODE) is active: every PRO tool is open for local use only."
        )
    if "--stdio" in sys.argv or getenv("MCP_TRANSPORT") == "stdio":
        mcp.run(transport="stdio", show_banner=False)
        return
    mcp.run(
        transport="http",
        host=getenv("HOST", "0.0.0.0" if getenv("K_SERVICE") else "127.0.0.1"),
        port=int(getenv("PORT", "8080")),
        path="/mcp",
        stateless_http=True,
        json_response=True,
        uvicorn_config={"access_log": False},
        show_banner=False,
    )


if __name__ == "__main__":
    main()
