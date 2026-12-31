"""South Korea — freelancer (business income) withholding and the May comprehensive return.

Ported from the hub's freelancer-tax calculator.

2027 change (live on this server from day one)
-----------------------------------------------
소득세법 제129조 제1항 제3호 (법률 제22151호, 2026-12-22 공포, 2027-01-01 시행):
the withholding rate on ordinary business income (인적용역) paid on or after 2027-01-01
drops from 3% to 2% (+0.2% local income tax = 2.2%, down from 3.3%). Medical/health
services, insurance agents, door-to-door sellers and drink delivery sellers stay at 3%.
Withholding happens when the income is *paid* (부칙 제16조).
"""

from __future__ import annotations

from .num import js_round

# 업종별 단순경비율(basic) / 초과율(over) / 기준경비율(std) — 2025년 귀속 기준 경비율 고시 (hub source data)
# NOTE: 국세청 경비율 고시는 귀속연도마다 갱신된다. 2026·2027 귀속 신고에는 이 2025년 귀속
#       경비율을 그대로 쓰므로 응답에 expense_rate_basis_year=2025 를 표시한다.
EXPENSE_RATE_BASIS_YEAR = 2025
SUPPORTED_PAYMENT_YEARS = (2026, 2027, 2028, 2029)
JOBS: dict[str, dict] = {
    "940909": {"name": "컴퓨터프로그래머", "basic": 64.1, "over": 49.7, "std": 17.4},
    "940100": {"name": "작가", "basic": 58.7, "over": 42.2, "std": 7.2},
    "940200": {"name": "화가·관련예술가", "basic": 68.0, "over": 55.2, "std": 16.6},
    "940306": {"name": "1인미디어콘텐츠창작자", "basic": 64.1, "over": 49.7, "std": 12.1},
    "940903": {"name": "재단사·학원강사", "basic": 61.7, "over": 46.4, "std": 15.4},
    "940920": {"name": "학습지 방문강사", "basic": 75.0, "over": 65.0, "std": 31.5},
    "940600": {"name": "자문·감독·지도료·고문료", "basic": 58.4, "over": 41.8, "std": 7.6},
    "940301": {"name": "작곡가", "basic": 49.7, "over": 29.6, "std": 5.8},
    "940500": {"name": "연예보조서비스", "basic": 70.9, "over": 59.3, "std": 16.2},
    "940913": {"name": "대리운전기사", "basic": 73.7, "over": 63.2, "std": 32.2},
    "940918": {"name": "퀵서비스배달원", "basic": 79.4, "over": 71.2, "std": 19.8},
    "940303": {"name": "모델", "basic": 40.9, "over": 17.3, "std": 10.0},
}

BRACKETS = [
    (14_000_000, 0.06, 0),
    (50_000_000, 0.15, 1_260_000),
    (88_000_000, 0.24, 5_760_000),
    (150_000_000, 0.35, 15_440_000),
    (300_000_000, 0.38, 19_940_000),
    (500_000_000, 0.40, 25_940_000),
    (1_000_000_000, 0.42, 35_940_000),
    (float("inf"), 0.45, 65_940_000),
]


def tax_rate(base: float) -> float:
    if base <= 0:
        return 0.0
    for cap, rate, cut in BRACKETS:
        if base <= cap:
            return base * rate - cut
    return 0.0


def simple_eligible(income: float, prev_income: float, is_new: bool) -> bool:
    if income >= 75_000_000:
        return False
    if is_new:
        return True
    return prev_income < 36_000_000


def simple_expense(income: float, basic_pct: float, over_pct: float) -> float:
    cap = 40_000_000
    if income <= cap:
        return income * basic_pct / 100
    return cap * basic_pct / 100 + (income - cap) * over_pct / 100


def settle(
    *,
    income: float,
    expense: float,
    family: int,
    yellow: float,
    has_wage: bool,
    book_credit: int = 0,
    no_book_penalty: bool = False,
) -> dict:
    personal_deduction = family * 1_500_000
    deduction = personal_deduction + yellow
    biz_income = max(0.0, income - expense)
    total_income = biz_income
    base = max(0.0, total_income - deduction)
    gross = js_round(tax_rate(base))
    credit = 0 if has_wage else 70_000
    if book_credit > 0:
        credit += min(1_000_000, js_round(gross * 0.2))
    penalty = 0
    if no_book_penalty:
        # 무기장 가산세: 산출세액의 20%, 최저한 수입금액의 0.07%
        penalty = js_round(max(gross * 0.2, income * 0.0007))
    decided = max(0.0, gross - credit) + penalty
    local = js_round(decided * 0.1)
    return {
        "business_income_won": biz_income,
        "deduction_won": deduction,
        "tax_base_won": base,
        "gross_tax_won": gross,
        "credit_won": credit,
        "penalty_won": penalty,
        "decided_tax_won": decided,
        "local_income_tax_won": local,
        "total_tax_won": decided + local,
    }


def yellow_cap(biz_income: float) -> float:
    """노란우산공제 소득공제 한도 (조특법 제86조의3, 2025-01-01 이후 납입분)."""
    if biz_income <= 40_000_000:
        return 6_000_000
    if biz_income <= 60_000_000:
        return 5_000_000
    if biz_income <= 100_000_000:
        return 4_000_000
    return 2_000_000


def withholding_rate(payment_year: int, income_kind: str = "general") -> tuple[float, float]:
    """(national 3%/2%, local 0.3%/0.2%) for business income withholding."""
    if income_kind not in ("general", "exempt_3pct"):
        raise ValueError("income_kind must be 'general' or 'exempt_3pct'")
    if payment_year >= 2027 and income_kind == "general":
        return 0.02, 0.002
    return 0.03, 0.003


def resolve_job(job_code: str | None, job_name: str | None) -> tuple[str, dict]:
    if job_code and job_code in JOBS:
        return job_code, JOBS[job_code]
    if job_name:
        wanted = job_name.strip().lower()
        for code, job in JOBS.items():
            if job["name"].lower() == wanted or wanted in job["name"].lower():
                return code, job
    raise ValueError(
        "unknown job_code/job_name; use one of: "
        + ", ".join(f"{code} ({job['name']})" for code, job in JOBS.items())
    )


def compute_freelancer(
    *,
    income: float,
    job_code: str | None = None,
    job_name: str | None = None,
    prev_income: float = 0,
    is_new: bool = False,
    expense: float = 0,
    family: int = 1,
    yellow: float = 0,
    has_wage: bool = False,
    double_entry: bool = False,
    payment_year: int = 2027,
    income_kind: str = "general",
) -> dict:
    if payment_year not in SUPPORTED_PAYMENT_YEARS:
        raise ValueError(
            f"payment_year {payment_year} is not supported; choose one of {list(SUPPORTED_PAYMENT_YEARS)}"
        )
    code, job = resolve_job(job_code or "940909", job_name)
    simple_ok = simple_eligible(income, prev_income, is_new)
    # 기준경비율 배율 상한: 간편장부대상자 2.8배, 복식부기의무자(직전 수입 7,500만원 이상) 3.4배
    double_entry_obligated = prev_income >= 75_000_000
    cap_multiplier = 3.4 if (double_entry_obligated or double_entry) else 2.8

    if simple_ok:
        expected_expense = simple_expense(income, job["basic"], job["over"])
        method = (
            f"단순경비율 {job['basic']}%"
            if income <= 40_000_000
            else f"단순경비율 {job['basic']}%(4천만까지) + {job['over']}%(초과분)"
        )
    else:
        std_expense = income * job["std"] / 100
        std_income = income - std_expense
        expected_expense = std_expense
        method = f"기준경비율 {job['std']}% (주요경비 증빙 0원 가정)"
        ref_income = max(0.0, income - simple_expense(income, job["basic"], job["over"]))
        if std_income > ref_income * cap_multiplier:
            std_income = ref_income * cap_multiplier
            expected_expense = income - std_income
            method = f"기준경비율 {job['std']}% ({cap_multiplier}배 상한 적용)"

    no_book_penalty_base = prev_income >= 48_000_000
    a = settle(
        income=income,
        expense=expected_expense,
        family=family,
        yellow=min(yellow, yellow_cap(max(0.0, income - expected_expense))),
        has_wage=has_wage,
        no_book_penalty=no_book_penalty_base,
    )

    b = settle(
        income=income,
        expense=expense,
        family=family,
        yellow=min(yellow, yellow_cap(max(0.0, income - expense))),
        has_wage=has_wage,
        book_credit=1 if double_entry else 0,
    )

    nat_rate, local_rate = withholding_rate(payment_year, income_kind)
    withheld_natl = js_round(income * nat_rate)
    withheld_local = js_round(income * local_rate)
    withheld = js_round(income * (nat_rate + local_rate))
    return {
        "job_code": code,
        "job_name": job["name"],
        "expense_rate_basis_year": EXPENSE_RATE_BASIS_YEAR,
        "expense_rate_basis_note": "2025년 귀속 기준 경비율 고시 기준 (2026·2027 귀속 신고에도 사용 — 최신 고시로 갱신 필요)",
        "expense_rate_cap_multiplier": cap_multiplier,
        "double_entry_obligated": double_entry_obligated,
        "simple_expense_rate_eligible": simple_ok,
        "expense_method": method,
        "expected_expense_won": expected_expense,
        "no_book_penalty_applied": no_book_penalty_base,
        "withholding": {
            "payment_year": payment_year,
            "income_kind": income_kind,
            "national_rate": nat_rate,
            "local_rate": local_rate,
            "total_rate": nat_rate + local_rate,
            "income_tax_won": withheld_natl,
            "local_income_tax_won": withheld_local,
            "total_won": withheld,
            "net_received_won": income - withheld,
        },
        "option_a_expense_rate": a,
        "option_b_bookkeeping": b,
        "refund_option_a_won": withheld - a["total_tax_won"],
        "refund_option_b_won": withheld - b["total_tax_won"],
        "better_option": "A" if (withheld - a["total_tax_won"]) >= (withheld - b["total_tax_won"]) else "B",
    }
