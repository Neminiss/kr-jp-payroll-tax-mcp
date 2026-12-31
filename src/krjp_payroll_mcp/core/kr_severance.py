"""South Korea — statutory severance pay (퇴직금) and retirement income tax (퇴직소득세).

Ported 1:1 from the hub's severance-pay calculator.

Legal basis
-----------
* 근로자퇴직급여 보장법 제8조: 1년 이상 계속근로 + 주 15시간 이상 → 30일분 이상의 평균임금.
* 근로기준법 시행령 제2조: 평균임금 = 퇴직 전 3개월 임금 총액 ÷ 그 기간의 일수.
* 근로기준법 제2조 제2항: 평균임금이 통상임금보다 적으면 통상임금을 평균임금으로 (하한).
* 소득세법 제48조·제55조: 근속연수공제, 환산급여, 환산급여공제, 기본세율 8구간.
* 근로자퇴직급여 보장법 제9조: 퇴직일부터 14일 이내 지급, 지연 시 연 20% 이자.
"""

from __future__ import annotations

import math

from .num import add_days, add_months_clamped, diff_days, iso_date, js_round

TAX_BRACKETS = [
    (14_000_000, 0.06, 0),
    (50_000_000, 0.15, 1_260_000),
    (88_000_000, 0.24, 5_760_000),
    (150_000_000, 0.35, 15_440_000),
    (300_000_000, 0.38, 19_940_000),
    (500_000_000, 0.40, 25_940_000),
    (1_000_000_000, 0.42, 35_940_000),
    (math.inf, 0.45, 65_940_000),
]


def _income_tax(base: float) -> float:
    if not base > 0:
        return 0.0
    for cap, rate, cut in TAX_BRACKETS:
        if base <= cap:
            return max(0.0, base * rate - cut)
    return 0.0


def _service_deduction(years: int) -> float:
    if years <= 5:
        return 1_000_000 * years
    if years <= 10:
        return 5_000_000 + 2_000_000 * (years - 5)
    if years <= 20:
        return 15_000_000 + 2_500_000 * (years - 10)
    return 40_000_000 + 3_000_000 * (years - 20)


def _conversion_deduction(salary: float) -> float:
    if salary <= 0:
        return 0.0
    if salary <= 8_000_000:
        return salary
    if salary <= 70_000_000:
        return 8_000_000 + (salary - 8_000_000) * 0.6
    if salary <= 100_000_000:
        return 45_200_000 + (salary - 70_000_000) * 0.55
    if salary <= 300_000_000:
        return 61_700_000 + (salary - 100_000_000) * 0.45
    return 151_700_000 + (salary - 300_000_000) * 0.35


def _ymd(ms: int) -> tuple[int, int, int]:
    from datetime import date

    d = date.fromordinal(date(1970, 1, 1).toordinal() + ms // 86_400_000)
    return d.year, d.month, d.day


def tax_service_years(hire_ms: int, retire_ms: int) -> int:
    """Tax-law service years: months rounded up, any fraction of a year counts as a year."""
    hy, hm, hd = _ymd(hire_ms)
    ry, rm, rd = _ymd(retire_ms)
    months = (ry - hy) * 12 + (rm - hm)
    if rd >= hd:
        leftover = rd - hd
    else:
        months -= 1
        # last day of the month before the retirement month
        from datetime import date

        prev_last = date(ry, rm, 1).toordinal() - date(ry, rm - 1 if rm > 1 else 12, 1).toordinal()
        if rm == 1:
            prev_last = 31
        leftover = prev_last - hd + rd
    total_months = months + (1 if leftover > 0 else 0)
    return max(1, math.ceil(total_months / 12))


def retirement_tax(severance: float, years: int) -> dict:
    ded = min(_service_deduction(years), severance)
    after = max(0.0, severance - ded)
    annual = after * 12 / years if years > 0 else 0.0
    cded = _conversion_deduction(annual)
    base = max(0.0, annual - cded)
    annual_tax = _income_tax(base)
    tax = math.floor((annual_tax * years / 12) / 10) * 10
    local = js_round(tax * 0.1)
    return {
        "years": years,
        "service_deduction_won": ded,
        "annual_converted_won": annual,
        "conversion_deduction_won": cded,
        "tax_base_won": base,
        "annual_tax_won": annual_tax,
        "income_tax_won": tax,
        "local_income_tax_won": local,
        "total_won": tax + local,
        "net_won": severance - tax - local,
    }


def compute_severance(
    *,
    hire_ms: int,
    last_ms: int,
    weekly_hours: float = 40,
    monthly_wage: float = 0,
    wage_3m: float = 0,
    annual_bonus: float = 0,
    annual_leave_pay: float = 0,
    include_bonus_in_ordinary: bool = False,
    paid_ms: int | None = None,
) -> dict:
    if hire_ms is None or last_ms is None or last_ms < hire_ms:
        raise ValueError("last_working_date must not be earlier than hire_date")

    retire_ms = add_days(last_ms, 1)
    days = diff_days(hire_ms, last_ms) + 1
    period_start = add_months_clamped(retire_ms, -3)
    period_days = diff_days(period_start, retire_ms)  # includes the day before retirement

    base_3m = wage_3m if wage_3m > 0 else monthly_wage * 3
    bonus_add = annual_bonus * 3 / 12
    leave_add = annual_leave_pay * 3 / 12
    wage_total = base_3m + bonus_add + leave_add
    avg_daily = wage_total / period_days if period_days > 0 else 0.0

    weekly = weekly_hours
    daily_hours = weekly / 5
    monthly_hours = js_round((weekly + weekly / 5) * 365 / 12 / 7)
    ordinary_monthly = monthly_wage + (annual_bonus / 12 if include_bonus_in_ordinary else 0)
    hourly_ordinary = ordinary_monthly / monthly_hours if monthly_hours > 0 else 0.0
    ordinary_daily = hourly_ordinary * daily_hours

    use_ordinary = ordinary_daily > avg_daily
    applied_daily = math.ceil(max(avg_daily, ordinary_daily) * 100) / 100

    # "1 year or more of continuous service" is counted on the calendar, not as 365 days:
    # 2024-01-01 ~ 2024-12-30 (leap year, 365 days inclusive) is still short of one year.
    one_year_after_hire = add_months_clamped(hire_ms, 12)
    eligible = retire_ms >= one_year_after_hire and weekly >= 15
    severance = js_round(applied_daily * 30 * days / 365) if eligible else 0

    years = tax_service_years(hire_ms, retire_ms)
    tax = retirement_tax(severance, years)

    deadline_ms = add_days(retire_ms, 14)
    late_days = 0
    late_interest = 0
    if paid_ms is not None and paid_ms > deadline_ms and severance > 0:
        late_days = diff_days(deadline_ms, paid_ms)
        late_interest = math.floor(severance * 0.20 * late_days / 365)

    return {
        "valid": True,
        "retire_date": iso_date(retire_ms),
        "service_days": days,
        "average_wage_period_start": iso_date(period_start),
        "average_wage_period_days": period_days,
        "base_3m_won": base_3m,
        "bonus_add_won": bonus_add,
        "leave_pay_add_won": leave_add,
        "wage_total_3m_won": wage_total,
        "average_daily_wage_won": avg_daily,
        "ordinary_daily_wage_won": ordinary_daily,
        "monthly_hours": monthly_hours,
        "ordinary_wage_applied": use_ordinary,
        "applied_daily_wage_won": applied_daily,
        "eligible": eligible,
        "eligible_from_date": iso_date(one_year_after_hire),
        "severance_pay_won": severance,
        "tax": tax,
        "net_after_tax_won": severance - tax["total_won"],
        "effective_tax_rate": tax["total_won"] / severance if severance > 0 else 0.0,
        "payment_deadline": iso_date(deadline_ms),
        "late_days": late_days,
        "late_interest_won": late_interest,
        "irp_deposit_required": severance > 3_000_000,
    }
