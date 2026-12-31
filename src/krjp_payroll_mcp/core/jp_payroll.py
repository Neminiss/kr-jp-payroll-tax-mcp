"""Japan — employee take-home pay (手取り) for 令和8年 (2026) rules.

Ported 1:1 from the hub's JP take-home-pay-2026 calculator.

Basis
-----
* 協会けんぽ 令和8年度 都道府県単位保険料率 (2026-03分以降) + 子ども・子育て支援金 0.23% (2026-04分〜)
* 介護保険料率 1.62% (令和8年度, 40〜64歳), 厚生年金保険料率 18.3% — 労使折半
* 雇用保険料率 令和8年度 一般の事業 労働者 5/1,000 (厚生労働省)
* 所得税: 令和8年分 速算表・給与所得控除(最低74万円)・基礎控除(104万/67万/62万→2,350万円超は48万/32万/16万/0) + 復興特別所得税 2.1%
* 住民税: 所得割 10%, 基礎控除 43万円(2,400万円超は減額), 調整控除(地方税法), 均等割 4,000円 + 森林環境税 1,000円

Approximations (stated in the response notes):
* 標準報酬月額 is modelled as the monthly wage floored to 10,000 yen (legal floor 58,000 for
  health insurance, 88,000 for employees' pension) instead of the official grade table.
* 令和9年度 (2027) rates are not in force yet: 協会けんぽ rates change from March 2027 (令和9年度),
  雇用保険 from April 2027 and the pension standard-remuneration ceiling rises from September 2027.
"""

from __future__ import annotations

import math

from .num import clamp

# (Japanese name, total health insurance rate %, English label)
PREFS: list[tuple[str, float, str]] = [
    ("北海道", 10.28, "Hokkaido"),
    ("青森県", 9.85, "Aomori"),
    ("岩手県", 9.51, "Iwate"),
    ("宮城県", 10.10, "Miyagi"),
    ("秋田県", 10.01, "Akita"),
    ("山形県", 9.75, "Yamagata"),
    ("福島県", 9.50, "Fukushima"),
    ("茨城県", 9.52, "Ibaraki"),
    ("栃木県", 9.82, "Tochigi"),
    ("群馬県", 9.68, "Gunma"),
    ("埼玉県", 9.67, "Saitama"),
    ("千葉県", 9.73, "Chiba"),
    ("東京都", 9.85, "Tokyo"),
    ("神奈川県", 9.92, "Kanagawa"),
    ("新潟県", 9.21, "Niigata"),
    ("富山県", 9.59, "Toyama"),
    ("石川県", 9.70, "Ishikawa"),
    ("福井県", 9.71, "Fukui"),
    ("山梨県", 9.55, "Yamanashi"),
    ("長野県", 9.63, "Nagano"),
    ("岐阜県", 9.80, "Gifu"),
    ("静岡県", 9.61, "Shizuoka"),
    ("愛知県", 9.93, "Aichi"),
    ("三重県", 9.77, "Mie"),
    ("滋賀県", 9.88, "Shiga"),
    ("京都府", 9.89, "Kyoto"),
    ("大阪府", 10.13, "Osaka"),
    ("兵庫県", 10.12, "Hyogo"),
    ("奈良県", 9.91, "Nara"),
    ("和歌山県", 10.06, "Wakayama"),
    ("鳥取県", 9.86, "Tottori"),
    ("島根県", 9.94, "Shimane"),
    ("岡山県", 10.05, "Okayama"),
    ("広島県", 9.78, "Hiroshima"),
    ("山口県", 10.15, "Yamaguchi"),
    ("徳島県", 10.24, "Tokushima"),
    ("香川県", 10.02, "Kagawa"),
    ("愛媛県", 9.98, "Ehime"),
    ("高知県", 10.05, "Kochi"),
    ("福岡県", 10.11, "Fukuoka"),
    ("佐賀県", 10.55, "Saga"),
    ("長崎県", 10.06, "Nagasaki"),
    ("熊本県", 10.08, "Kumamoto"),
    ("大分県", 10.08, "Oita"),
    ("宮崎県", 9.77, "Miyazaki"),
    ("鹿児島県", 10.13, "Kagoshima"),
    ("沖縄県", 9.44, "Okinawa"),
]
TOKYO_INDEX = 12

RATES = {
    "shien": 0.23,       # 子ども・子育て支援金 total %
    "kaigo": 1.62,       # 介護保険 total %
    "nenkin": 18.3,      # 厚生年金 total %
    "koyo": 0.5,         # 雇用保険 worker % (令和8年度 一般)
    "koyo_employer": 0.85,  # 雇用保険 employer % (令和8年度 一般: 5 + 3.5 per 1,000)
    "kenko_max_monthly": 1_390_000,
    "nenkin_max_monthly": 650_000,
    "kenko_max_bonus_year": 5_730_000,
    "nenkin_max_bonus_once": 1_500_000,
    "salary_deduction_min": 740_000,
    "kiso_income": [(4_890_000, 1_040_000), (6_550_000, 670_000), (23_500_000, 620_000)],
    "kiso_resident": 430_000,
    "kenko_std_min": 58_000,
    "nenkin_std_min": 88_000,
    "shotoku_wari_rate": 0.10,
    "kintou": 5_000,     # 均等割 4,000 + 森林環境税 1,000
}

INCOME_BRACKETS = [
    (1_949_000, 0.05, 0),
    (3_299_000, 0.10, 97_500),
    (6_949_000, 0.20, 427_500),
    (8_999_000, 0.23, 636_000),
    (17_999_000, 0.33, 1_536_000),
    (39_999_000, 0.40, 2_796_000),
    (math.inf, 0.45, 4_796_000),
]


def resolve_prefecture(pref: int | str | None) -> int:
    """Accepts an index 0..46, a Japanese prefecture name, or an English name."""
    if pref is None:
        return TOKYO_INDEX
    if isinstance(pref, bool):
        raise ValueError("prefecture must be a name or index")
    if isinstance(pref, int):
        if 0 <= pref < len(PREFS):
            return pref
        raise ValueError(f"prefecture index must be 0..{len(PREFS) - 1}")
    text = str(pref).strip()
    if not text:
        return TOKYO_INDEX
    if text.isdigit():  # numeric strings such as "12" are accepted as the index
        idx = int(text)
        if 0 <= idx < len(PREFS):
            return idx
        raise ValueError(f"prefecture index must be 0..{len(PREFS) - 1}")
    low = text.lower().replace(" ", "").replace("-", "")
    for i, (jp, _rate, en) in enumerate(PREFS):
        short = None
        for suffix in ("都", "府", "県"):
            if jp.endswith(suffix):
                short = jp[: -len(suffix)]
                break
        if text == jp or (short and text == short) or low == en.lower():
            return i
    raise ValueError(
        "unknown prefecture; pass a Japanese name (e.g. 東京都 or 東京), an English name (Tokyo), or an index 0..46"
    )


def salary_deduction(income: float) -> float:
    if income <= 2_200_000:
        return min(income, RATES["salary_deduction_min"])
    if income <= 3_600_000:
        return income * 0.30 + 80_000
    if income <= 6_600_000:
        return income * 0.20 + 440_000
    if income <= 8_500_000:
        return income * 0.10 + 1_100_000
    return 1_950_000


def salary_income(income: float) -> float:
    return max(0.0, income - salary_deduction(income))


def basic_deduction_income(total_income: float) -> float:
    """令和8年分 所得税の基礎控除 (2,350万円超は 48万/32万/16万/0 と逓減)."""
    for cap, val in RATES["kiso_income"]:
        if total_income <= cap:
            return val
    if total_income <= 24_000_000:
        return 480_000
    if total_income <= 24_500_000:
        return 320_000
    if total_income <= 25_000_000:
        return 160_000
    return 0


def resident_basic_deduction(total_income: float) -> float:
    """住民税の基礎控除 (43万円, 合計所得2,400万円超は逓減)."""
    if total_income <= 24_000_000:
        return RATES["kiso_resident"]
    if total_income <= 24_500_000:
        return 290_000
    if total_income <= 25_000_000:
        return 150_000
    return 0


def social_insurance(annual: float, bonus_pct: float, age_bracket: str, pref_index: int) -> dict:
    bonus = annual * bonus_pct / 100
    monthly_pay = (annual - bonus) / 12
    raw_monthly = math.floor(monthly_pay / 10_000) * 10_000
    # approximation of 標準報酬月額: floor to 10,000 yen, with the legal floors
    # (健康保険 58,000 yen, 厚生年金 88,000 yen) and the health-insurance ceiling.
    std_monthly = max(raw_monthly, RATES["kenko_std_min"])
    if std_monthly > RATES["kenko_max_monthly"]:
        std_monthly = RATES["kenko_max_monthly"]
    pension_std_monthly = max(raw_monthly, RATES["nenkin_std_min"])

    bonus_floor = math.floor(bonus / 1_000) * 1_000
    kenko_bonus_base = min(bonus_floor, RATES["kenko_max_bonus_year"])
    nenkin_bonus_once = min(math.floor(bonus / 2 / 1_000) * 1_000, RATES["nenkin_max_bonus_once"])
    nenkin_bonus_base = nenkin_bonus_once * 2

    kenko_base = std_monthly * 12 + kenko_bonus_base
    nenkin_base = min(pension_std_monthly, RATES["nenkin_max_monthly"]) * 12 + nenkin_bonus_base

    idx = int(clamp(pref_index, 0, len(PREFS) - 1))
    kenko_rate = PREFS[idx][1] / 100 / 2
    shien_rate = RATES["shien"] / 100 / 2
    kaigo_rate = RATES["kaigo"] / 100 / 2 if age_bracket == "40to64" else 0.0
    nenkin_rate = RATES["nenkin"] / 100 / 2

    kenko = kenko_base * kenko_rate
    shien = kenko_base * shien_rate
    kaigo = kenko_base * kaigo_rate
    nenkin = nenkin_base * nenkin_rate
    koyo = annual * RATES["koyo"] / 100

    total = math.floor(kenko + shien + kaigo + nenkin + koyo + 1e-6)
    return {
        "bonus_jpy": bonus,
        "monthly_pay_jpy": monthly_pay,
        "standard_monthly_jpy": std_monthly,
        "pension_standard_monthly_jpy": pension_std_monthly,
        "pension_standard_remuneration_jpy": nenkin_base,
        "health_insurance_jpy": math.floor(kenko + 1e-6),
        "childcare_support_jpy": math.floor(shien + 1e-6),
        "long_term_care_jpy": math.floor(kaigo + 1e-6),
        "employees_pension_jpy": math.floor(nenkin + 1e-6),
        "employment_insurance_jpy": math.floor(koyo + 1e-6),
        "total_jpy": total,
        "prefecture": PREFS[idx][0],
        "prefecture_rate_pct": PREFS[idx][1],
        "health_rate_employee": kenko_rate,
    }


def pick_income_bracket(taxable: float):
    for cap, rate, ded in INCOME_BRACKETS:
        if taxable <= cap:
            return cap, rate, ded
    return INCOME_BRACKETS[-1]


def calc_take_home(
    *,
    annual_salary_jpy: float,
    bonus_pct: float = 0,
    age_bracket: str = "lt40",
    prefecture: int | str | None = "東京都",
    spouse_deduction_jpy: int = 0,
    dependents_general: int = 0,
    dependents_specific: int = 0,
    other_deductions_jpy: float = 0,
) -> dict:
    if age_bracket not in ("lt40", "40to64", "ge65"):
        raise ValueError("age_bracket must be one of lt40, 40to64, ge65")
    if spouse_deduction_jpy not in (0, 380_000, 480_000):
        raise ValueError("spouse_deduction_jpy must be 0, 380000 or 480000")
    pref_index = resolve_prefecture(prefecture)

    annual = max(0.0, float(annual_salary_jpy))
    sd = salary_deduction(annual)
    si = salary_income(annual)
    soc = social_insurance(annual, bonus_pct, age_bracket, pref_index)

    spouse_income = spouse_deduction_jpy
    spouse_resident = 380_000 if spouse_income >= 480_000 else (330_000 if spouse_income >= 380_000 else 0)
    dep_gen_income = 380_000 * dependents_general
    dep_spec_income = 630_000 * dependents_specific
    dep_gen_resident = 330_000 * dependents_general
    dep_spec_resident = 450_000 * dependents_specific
    other = max(0.0, float(other_deductions_jpy))

    # income tax
    kiso = basic_deduction_income(si)
    taxable_income = max(
        0.0, si - soc["total_jpy"] - kiso - spouse_income - dep_gen_income - dep_spec_income - other
    )
    taxable_income = math.floor(taxable_income)
    _cap, br_rate, br_ded = pick_income_bracket(taxable_income)
    income_tax_base = math.floor(taxable_income * br_rate - br_ded + 1e-4)
    if income_tax_base < 0:
        income_tax_base = 0
    fukko = math.floor(income_tax_base * 0.021 + 1e-6)
    income_tax_total = income_tax_base + fukko

    # resident tax
    kiso_resident = resident_basic_deduction(si)
    taxable_resident = max(
        0.0,
        si - soc["total_jpy"] - kiso_resident - spouse_resident - dep_gen_resident - dep_spec_resident - other,
    )
    taxable_resident = math.floor(taxable_resident)
    # 調整控除 (地方税法): 人的控除差 × 5% (合計課税所得 200万円超は逓減, 下限 2,500円)
    diff_human = 50_000 + (50_000 if spouse_income > 0 else 0) + 50_000 * dependents_general + 180_000 * dependents_specific
    if taxable_resident <= 2_000_000:
        adjust = math.floor(min(diff_human, taxable_resident) * 0.05)
    else:
        adjust = max(2_500, math.floor((diff_human - max(0.0, taxable_resident - 2_000_000)) * 0.05))
    adjust = min(adjust, math.floor(taxable_resident * RATES["shotoku_wari_rate"]))
    shotoku_wari_raw = max(0.0, taxable_resident * RATES["shotoku_wari_rate"] - adjust)
    shotoku_wari = math.floor(shotoku_wari_raw / 100) * 100
    resident_total = shotoku_wari + RATES["kintou"]

    take_home = annual - soc["total_jpy"] - income_tax_total - resident_total
    return {
        "annual_salary_jpy": annual,
        "salary_deduction_jpy": sd,
        "salary_income_jpy": si,
        "social_insurance": soc,
        "basic_deduction_jpy": kiso,
        "spouse_deduction_jpy": spouse_income,
        "dependent_general_deduction_jpy": dep_gen_income,
        "dependent_specific_deduction_jpy": dep_spec_income,
        "other_deduction_jpy": other,
        "taxable_income_jpy": taxable_income,
        "income_tax_rate": br_rate,
        "income_tax_base_jpy": income_tax_base,
        "reconstruction_surtax_jpy": fukko,
        "income_tax_total_jpy": income_tax_total,
        "resident_basic_deduction_jpy": kiso_resident,
        "resident_spouse_deduction_jpy": spouse_resident,
        "resident_dependent_general_jpy": dep_gen_resident,
        "resident_dependent_specific_jpy": dep_spec_resident,
        "resident_taxable_income_jpy": taxable_resident,
        "resident_adjustment_jpy": adjust,
        "resident_income_levy_jpy": shotoku_wari,
        "resident_per_capita_jpy": RATES["kintou"],
        "resident_tax_total_jpy": resident_total,
        "take_home_annual_jpy": take_home,
        "take_home_monthly_jpy": take_home / 12,
        "net_rate": take_home / annual if annual > 0 else 0.0,
        "total_burden_jpy": soc["total_jpy"] + income_tax_total + resident_total,
    }
