"""South Korea — capital gains tax on a house (주택 양도소득세), 2026–2029 rules.

Ported from the hub's housing-capital-gains calculator and corrected against the statutes.

Basis: 소득세법 제89조 (1세대 1주택 비과세, 12억원) 및 같은 법 시행령 제154조 (2017-08-03
이후 조정대상지역에서 취득한 주택은 2년 이상 거주해야 비과세), 제95조 (장기보유특별공제,
2028년 장기거주 소득공제 전환 반영), 제104조 제8항·부칙 제14조 제2항 (다주택 중과:
2026.5.10~12.31 양도 +5/+10%p, 2027 +5/+10%p, 2028 +10/+15%p, 2029~ +20/+30%p),
제103조 (기본공제 250만원, 2027-01-01 이후 1세대 1주택 10년 이상 거주·양도가 30억 이하
2,500만원), 조세특례제한법 제71조의3 (이주감면), 지방소득세법 (개인지방소득세 10%).
"""

from __future__ import annotations

import math
from datetime import date

from .num import js_round, ms_to_date


def short_won(n: float) -> str:
    """Compact Korean money label matching the hub's shortWon()."""
    a = abs(n)
    if a >= 100_000_000:
        e = js_round(n / 100_000_000 * 100) / 100
        text = f"{e:.2f}".rstrip("0").rstrip(".")
        return f"{text}억원"
    if a >= 10_000:
        return f"{js_round(n / 10_000):,}만원"
    return f"{js_round(n):,}원"

RULES = {
    "bissce_limit": 1_200_000_000,       # 1세대 1주택 비과세 12억원
    "long_resident_limit": 3_000_000_000,  # 장기거주 1주택 기본공제 30억원
    "base_deduction": 2_500_000,
    "long_resident_deduction": 25_000_000,
    "local_rate": 0.10,
    "short1": 0.70,
    "short2": 0.60,
    "min_hold_for_lt": 36,
    "min_reside_for_table2": 24,
    "min_hold_step": 24,
    "min_reside_for_exemption": 24,
    # 시행령 제154조: 2017-08-03 이후 조정대상지역에서 취득한 주택은 2년 거주 요건
    "residence_requirement_start_ms": (date(2017, 8, 3) - date(1970, 1, 1)).days * 86_400_000,
}

BRACKETS = [
    (14_000_000, 0.06, 0),
    (50_000_000, 0.15, 1_260_000),
    (88_000_000, 0.24, 5_760_000),
    (150_000_000, 0.35, 15_440_000),
    (300_000_000, 0.38, 19_940_000),
    (500_000_000, 0.40, 25_940_000),
    (1_000_000_000, 0.42, 35_940_000),
    (math.inf, 0.45, 65_940_000),
]

MODES = {
    "2026": {"label": "2026.5.10~12.31 양도 (2027년 신고)", "surcharge2": 0.05, "surcharge3": 0.10, "lt_rule": "current", "deduction": "2026", "cap": math.inf},
    "2027": {"label": "2027년 양도", "surcharge2": 0.05, "surcharge3": 0.10, "lt_rule": "current", "deduction": "2027", "cap": math.inf},
    "2028": {"label": "2028년 양도", "surcharge2": 0.10, "surcharge3": 0.15, "lt_rule": "2028", "deduction": "2027", "cap": 2_000_000_000},
    "2029": {"label": "2029년 이후 양도", "surcharge2": 0.20, "surcharge3": 0.30, "lt_rule": "2029", "deduction": "2027", "cap": 1_000_000_000},
}

RELIEF = {
    "none": {"label": "감면 없음", "rate2027": 0, "cap2027": 0, "rate2028": 0, "cap2028": 0},
    "senior": {"label": "60세 이상 수도권→비수도권 이주", "rate2027": 0.50, "cap2027": 500_000_000, "rate2028": 0.30, "cap2028": 300_000_000},
    "young": {"label": "60세 미만 비수도권 취득·이주", "rate2027": 0.25, "cap2027": 200_000_000, "rate2028": 0.15, "cap2028": 100_000_000},
}


def months_between(a_ms: int, b_ms: int) -> int:
    from datetime import date

    def ymd(ms):
        d = date.fromordinal(date(1970, 1, 1).toordinal() + ms // 86_400_000)
        return d.year, d.month, d.day

    ay, am, ad = ymd(a_ms)
    by, bm, bd = ymd(b_ms)
    m = (by - ay) * 12 + (bm - am)
    if bd < ad:
        m -= 1
    return m


def bracket_for(taxable: float):
    for limit, rate, cut in BRACKETS:
        if taxable <= limit:
            return limit, rate, cut
    return BRACKETS[-1]


def base_tax(taxable: float) -> int:
    if taxable <= 0:
        return 0
    _, rate, cut = bracket_for(taxable)
    return max(0, math.floor(taxable * rate - cut + 1e-4))


def surcharge_tax(taxable: float, extra: float) -> int:
    if taxable <= 0:
        return 0
    _, rate, cut = bracket_for(taxable)
    return max(0, math.floor(taxable * (rate + extra) - cut + 1e-4))


def lt_rate(rule: str, hold_months: int, reside_months: int, is_one_house: bool, is_surcharge: bool) -> dict:
    if is_surcharge:
        return {"hold": 0, "reside": 0, "rate": 0, "label": "중과 대상 — 배제"}
    if hold_months < RULES["min_hold_for_lt"]:
        return {"hold": 0, "reside": 0, "rate": 0, "label": "보유 3년 미만 — 없음"}
    hy = hold_months // 12
    ry = reside_months // 12
    if is_one_house and reside_months >= RULES["min_reside_for_table2"]:
        if rule == "current":
            hold = 0.04 * min(hy, 10)
            reside = 0.04 * min(ry, 10)
        elif rule == "2028":
            hold = 0.02 * min(hy, 10)
            reside = 0.06 * min(ry, 10)
        else:
            hold = 0.0
            reside = 0.08 * min(ry, 10)
        return {"hold": hold, "reside": reside, "rate": min(0.80, hold + reside), "label": "표2 (1세대 1주택)"}
    if rule == "current":
        rate = 0.02 * min(hy, 15)
        return {"hold": rate, "reside": 0, "rate": rate, "label": "표1 (보유기간)"}
    if rule == "2028":
        hold = 0.01 * min(hy, 15)
        reside = 0.02 * min(ry, 15)
        return {"hold": hold, "reside": reside, "rate": max(hold, reside), "label": ("거주기간" if reside > hold else "보유기간") + " 중 큰 것"}
    rate = 0.02 * min(ry, 15)
    return {"hold": 0, "reside": rate, "rate": rate, "label": "거주기간"}


def compute_housing_cgt(
    *,
    sale_price: float,
    acquisition_price: float,
    costs: float = 0,
    acq_date_ms: int | None = None,
    sale_date_ms: int | None = None,
    residence_years: float = 0,
    houses_owned: int = 1,
    adjusted_area: bool = False,
    acquired_in_adjusted_area: bool = False,
    transfer_year: str | None = None,
    relief: str = "none",
) -> dict:
    # transfer_year follows the sale date (P1-9): 2026, 2027, 2028 or 2029 (2029 = later).
    if sale_date_ms is not None:
        sale_year = ms_to_date(sale_date_ms).year
        if sale_year < 2026:
            raise ValueError("sale_date year must be 2026 or later (this engine covers 2026–2029+)")
        derived_year = "2029" if sale_year >= 2029 else str(sale_year)
        if transfer_year is None:
            transfer_year = derived_year
        elif transfer_year != derived_year:
            raise ValueError(
                f"transfer_year {transfer_year!r} does not match the sale_date year ({derived_year}); "
                "omit transfer_year to derive it from sale_date"
            )
    elif transfer_year is None:
        transfer_year = "2027"
    if transfer_year not in MODES:
        raise ValueError("transfer_year must be one of 2026, 2027, 2028, 2029")
    if relief not in RELIEF:
        raise ValueError("relief must be one of none, senior, young")
    if houses_owned not in (1, 2, 3):
        raise ValueError("houses_owned must be 1 (one house), 2 (two houses) or 3 (three or more)")
    mode = MODES[transfer_year]
    houses = str(houses_owned)
    is_one_house = houses == "1"
    is_multi = houses in ("2", "3")

    hold_months = (
        months_between(acq_date_ms, sale_date_ms)
        if (acq_date_ms is not None and sale_date_ms is not None and sale_date_ms > acq_date_ms)
        else 0
    )
    reside_months = js_round(max(0.0, residence_years) * 12)
    reside_months = min(max(0, reside_months), hold_months if hold_months else 480)
    gain = max(0.0, sale_price - acquisition_price - costs)

    # 시행령 제154조: 취득 당시 조정대상지역(2017-08-03 이후 취득)이면 2년 거주 요건을 갖춰야 비과세.
    residence_required = (
        is_one_house
        and acquired_in_adjusted_area
        and acq_date_ms is not None
        and acq_date_ms >= RULES["residence_requirement_start_ms"]
    )
    residence_met = (not residence_required) or reside_months >= RULES["min_reside_for_exemption"]
    if residence_required and not residence_met:
        exemption_blocked = "residence_under_2_years"
    elif not is_one_house:
        exemption_blocked = "not_one_house"
    elif hold_months < RULES["min_hold_step"]:
        exemption_blocked = "held_under_2_years"
    elif sale_price > RULES["bissce_limit"]:
        exemption_blocked = "sale_price_over_1_2b"
    elif gain <= 0:
        exemption_blocked = "no_gain"
    else:
        exemption_blocked = None

    is_exempt = (
        is_one_house
        and hold_months >= RULES["min_hold_step"]
        and sale_price <= RULES["bissce_limit"]
        and gain > 0
        and residence_met
    )
    is_high_value = is_one_house and hold_months >= RULES["min_hold_step"] and sale_price > RULES["bissce_limit"]
    high_ratio = (sale_price - RULES["bissce_limit"]) / sale_price if is_high_value else 1.0
    taxable_gain = 0.0 if is_exempt else gain * high_ratio

    is_surcharge = adjusted_area and is_multi and hold_months >= RULES["min_hold_step"]
    is_short = hold_months < RULES["min_hold_step"]
    lt = lt_rate(mode["lt_rule"], hold_months, reside_months, is_one_house, is_surcharge)
    lt_cap = mode["cap"]
    lt_amount = min(taxable_gain * lt["rate"], lt_cap)
    lt_limited = taxable_gain * lt["rate"] > lt_cap

    income_amount = max(0.0, taxable_gain - lt_amount)

    if mode["deduction"] == "2026":
        deduction = RULES["base_deduction"]
        deduction_kind = "일반 250만원"
    elif (
        is_one_house
        and reside_months // 12 >= 10
        and sale_price > 0
        and sale_price <= RULES["long_resident_limit"]
        and not is_exempt
    ):
        deduction = RULES["long_resident_deduction"]
        deduction_kind = "장기거주 1주택 2,500만원"
    else:
        deduction = RULES["base_deduction"]
        deduction_kind = "일반 250만원"
    deduction = min(deduction, income_amount)
    base = max(0.0, income_amount - deduction)

    surcharge_extra = 0.0
    tax = 0
    applied = ""
    b = bracket_for(base)
    if is_short:
        s_rate = RULES["short1"] if hold_months < 12 else RULES["short2"]
        tax = math.floor(base * s_rate)
        applied = f"단기 {js_round(s_rate * 100)}%"
        if adjusted_area and is_multi:
            # 단기보유 + 다주택 조정대상지역: 짧은 보유기간 세율과 중과세율(모드별 가산율) 중 큰 쪽
            full_extra = mode["surcharge3"] if houses == "3" else mode["surcharge2"]
            sur = surcharge_tax(base, full_extra)
            if sur > tax:
                tax = sur
                surcharge_extra = full_extra
                applied = f"단기·중과 비교 +{js_round(full_extra * 100)}%p" if base > 0 else "—"
    elif is_surcharge:
        surcharge_extra = mode["surcharge3"] if houses == "3" else mode["surcharge2"]
        tax = surcharge_tax(base, surcharge_extra)
        applied = f"기본 {js_round(b[1] * 100)}% + 중과 {js_round(surcharge_extra * 100)}%p" if base > 0 else "—"
    else:
        tax = base_tax(base)
        applied = f"기본 {js_round(b[1] * 100)}%" if base > 0 else "—"

    relief_amount = 0
    relief_label = "—"
    rel = RELIEF[relief]
    if relief != "none" and is_one_house and not is_exempt and transfer_year in ("2027", "2028") and tax > 0:
        r_rate = rel["rate2027"] if transfer_year == "2027" else rel["rate2028"]
        r_cap = rel["cap2027"] if transfer_year == "2027" else rel["cap2028"]
        if r_rate:
            relief_amount = min(math.floor(tax * r_rate), r_cap, tax)
            relief_label = f"{rel['label']} {js_round(r_rate * 100)}% (한도 {short_won(r_cap)})"
    elif relief != "none" and transfer_year in ("2026", "2029"):
        relief_label = "2026·2029년 양도분 — 감면 없음"

    tax_after = max(0, tax - relief_amount)
    local = math.floor(tax_after * RULES["local_rate"])
    total = tax_after + local

    return {
        "transfer_year": transfer_year,
        "mode_label": mode["label"],
        "is_one_house": is_one_house,
        "is_multi_house": is_multi,
        "hold_months": hold_months,
        "hold_years": hold_months // 12,
        "reside_months": reside_months,
        "reside_years": reside_months // 12,
        "gain_won": gain,
        "tax_exempt_one_house": is_exempt,
        "exemption_blocked_reason": exemption_blocked,
        "residence_requirement_applied": residence_required,
        "residence_requirement_met": residence_met,
        "acquired_in_adjusted_area": bool(acquired_in_adjusted_area),
        "high_value_house": is_high_value,
        "high_value_ratio": high_ratio,
        "taxable_gain_won": taxable_gain,
        "surcharge_applicable": is_surcharge,
        "short_term": is_short,
        "long_term_deduction": lt,
        "long_term_deduction_won": lt_amount,
        "long_term_cap_applied": lt_limited,
        "capital_gain_income_won": income_amount,
        "basic_deduction_won": deduction,
        "basic_deduction_kind": deduction_kind,
        "tax_base_won": base,
        "surcharge_extra_rate": surcharge_extra,
        "applied_rate_label": applied,
        "income_tax_before_relief_won": tax,
        "relief_won": relief_amount,
        "relief_label": relief_label,
        "income_tax_won": tax_after,
        "local_income_tax_won": local,
        "total_tax_won": total,
        "effective_rate": total / gain if gain > 0 else 0.0,
    }
