#!/usr/bin/env python3
"""Generate golden parity vectors from the hub's original JavaScript calculators.

The KR/JP engines in this server are Python ports of the hub's browser calculators
(deploy/jeolse-etf-hub/tools/*, deploy/neminiss.github.io/jp/tools/*). This script runs
the original JS (via quickjs) on a set of scenarios and writes tests/golden_vectors.json,
so the unit tests can prove the port still matches the originals without needing Node or
the hub files at test time.

Usage: .venv/bin/python scripts/generate_golden.py
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parents[3]  # /workspace
HUB = ROOT / "deploy" / "jeolse-etf-hub" / "tools"
JP = ROOT / "deploy" / "neminiss.github.io" / "jp" / "tools"
OUT = Path(__file__).resolve().parents[1] / "tests" / "golden_vectors.json"

DOM_STUB = r"""
var __els = {};
function __mk(id) {
  return { id: id, value: '', textContent: '', innerHTML: '', checked: false, style: {},
    classList: { add: function(){}, remove: function(){}, toggle: function(){}, contains: function(){return false;} },
    addEventListener: function(){}, setAttribute: function(){}, getAttribute: function(){ return 'dark'; },
    querySelectorAll: function(){ return []; }, appendChild: function(){}, focus: function(){}, select: function(){},
    options: [], dataset: {} };
}
var document = {
  getElementById: function (id) { if (!__els[id]) __els[id] = __mk(id); return __els[id]; },
  querySelectorAll: function () { return []; },
  documentElement: __mk('__root'),
  addEventListener: function () {},
  createElement: function () { return __mk('x'); }
};
var window = { print: function () {}, addEventListener: function () {},
  matchMedia: function () { return { matches: false, addEventListener: function () {} }; } };
var localStorage = { getItem: function () { return null; }, setItem: function () {} };
"""


def epoch_ms(day: str) -> int:
    y, m, d = map(int, day.split("-"))
    return (date(y, m, d).toordinal() - date(1970, 1, 1).toordinal()) * 86_400_000


def load_script(path: Path) -> str:
    html = path.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*src=)[^>]*>(.*?)</script>", html, re.S)
    inline = [s for s in scripts if "ld+json" not in s and len(s.strip()) > 200]
    if not inline:
        raise SystemExit(f"no inline script in {path}")
    return inline[-1]


def make_ctx(path: Path, export_expr: str | None) -> quickjs.Context:
    script = load_script(path)
    if export_expr:
        idx = script.rfind("})();")
        if idx < 0:
            raise SystemExit(f"IIFE end not found in {path}")
        script = script[:idx] + f"\nglobalThis.__api = {export_expr};\n" + script[idx:]
    ctx = quickjs.Context()
    ctx.eval(DOM_STUB)
    ctx.eval(script)
    return ctx


def js_to_py(v):
    return json.loads(json.dumps(v))


def main() -> None:
    vectors = []

    def add(tool, scenario, inp, out):
        vectors.append({"tool": tool, "scenario": scenario, "input": inp, "js": js_to_py(out)})

    # ---------------- kr_net_pay ----------------
    ctx = make_ctx(HUB / "salary-net" / "index.html", "({calc: calc})")
    salary_cases = [
        ("mid_single_2026", 60_000_000, {"year": "2026", "meal": 0, "deps": 1, "children": 0, "childTax": False}),
        ("mid_meal_2dep_2026", 60_000_000, {"year": "2026", "meal": 20, "deps": 2, "children": 1, "childTax": False}),
        ("mid_meal_2dep_child_credit_2026", 60_000_000, {"year": "2026", "meal": 20, "deps": 2, "children": 2, "childTax": True}),
        ("high_income_2026", 120_000_000, {"year": "2026", "meal": 0, "deps": 1, "children": 0, "childTax": False}),
        ("low_income_2026", 25_000_000, {"year": "2026", "meal": 0, "deps": 4, "children": 3, "childTax": True}),
        ("very_high_income_2026", 350_000_000, {"year": "2026", "meal": 0, "deps": 1, "children": 0, "childTax": False}),
        ("mid_2027", 60_000_000, {"year": "2027", "meal": 0, "deps": 1, "children": 0, "childTax": False}),
    ]
    for name, salary, opts in salary_cases:
        out = ctx.eval(f"JSON.stringify(__api.calc({salary}, {json.dumps(opts)}))")
        add("kr_net_pay", name, {"annual_salary_krw": salary, **opts}, json.loads(out))

    # ---------------- kr_severance_pay ----------------
    ctx = make_ctx(HUB / "severance-pay" / "index.html", "({compute: compute})")
    sev_cases = [
        ("5y_4m_standard", "2021-01-01", "2026-12-31", 40, 4_000_000, 0, 0, 0, False, None),
        ("10y_5_5m_bonus_leave", "2015-03-10", "2026-02-15", 40, 5_500_000, 0, 6_000_000, 1_200_000, False, None),
        ("under_1y", "2026-06-01", "2026-12-31", 40, 3_000_000, 0, 0, 0, False, None),
        ("under_15h", "2020-01-01", "2026-12-31", 14, 3_000_000, 0, 0, 0, False, None),
        ("late_payment", "2018-07-01", "2026-07-01", 40, 8_000_000, 27_000_000, 0, 0, False, "2026-08-20"),
        ("part_time_bonus_ordinary", "2019-05-20", "2026-11-30", 30, 2_400_000, 0, 3_000_000, 0, True, None),
    ]
    for name, hire, last, hours, wage, w3, bonus, leave, ord_bonus, paid in sev_cases:
        p = {
            "hireT": epoch_ms(hire), "lastT": epoch_ms(last), "weeklyHours": hours, "monthlyWage": wage,
            "wage3m": w3, "bonus": bonus, "leavePay": leave, "includeBonusInOrdinary": ord_bonus,
            "paidT": epoch_ms(paid) if paid else None,
        }
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(p)}))")
        add("kr_severance_pay", name, {"hire": hire, "last": last, "hours": hours, "wage": wage, "w3": w3, "bonus": bonus, "leave": leave, "ord_bonus": ord_bonus, "paid": paid}, json.loads(out))

    # ---------------- kr_freelancer_tax ----------------
    ctx = make_ctx(HUB / "freelancer-tax" / "index.html", "({compute: compute})")
    free_cases = [
        ("programmer_60m_new", {"income": 60_000_000, "job": "940909", "prevIncome": 0, "isNew": True, "expense": 0, "family": 1, "yellow": 0, "hasWage": False, "doubleEntry": False, "bookkeeping": False}),
        ("writer_85m_standard", {"income": 85_000_000, "job": "940100", "prevIncome": 50_000_000, "isNew": False, "expense": 20_000_000, "family": 2, "yellow": 3_000_000, "hasWage": True, "doubleEntry": True, "bookkeeping": True}),
        ("creator_30m_yellow", {"income": 30_000_000, "job": "940306", "prevIncome": 0, "isNew": True, "expense": 0, "family": 1, "yellow": 5_000_000, "hasWage": False, "doubleEntry": False, "bookkeeping": False}),
        ("advisor_100m_penalty", {"income": 100_000_000, "job": "940600", "prevIncome": 40_000_000, "isNew": False, "expense": 50_000_000, "family": 1, "yellow": 0, "hasWage": False, "doubleEntry": False, "bookkeeping": True}),
        ("unknown_job_fallback", {"income": 45_000_000, "job": "999999", "prevIncome": 0, "isNew": True, "expense": 10_000_000, "family": 3, "yellow": 2_000_000, "hasWage": False, "doubleEntry": False, "bookkeeping": False}),
    ]
    for name, inp in free_cases:
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(inp)}))")
        add("kr_freelancer_tax", name, inp, json.loads(out))

    # ---------------- kr_gift_tax ----------------
    ctx = make_ctx(HUB / "gift-tax" / "index.html", "({compute: compute})")
    gift_cases = [
        ("child_300m", {"relation": "descendant", "minor": False, "generation": False, "gift": 300_000_000, "debt": 0, "marriageUsed": 0, "priorGift": 0, "priorDeduction": 0, "priorTaxBase": 0, "priorTax": 0, "file": False}),
        ("spouse_800m", {"relation": "spouse", "minor": False, "generation": False, "gift": 800_000_000, "debt": 0, "marriageUsed": 0, "priorGift": 0, "priorDeduction": 0, "priorTaxBase": 0, "priorTax": 0, "file": True}),
        ("child_marriage_150m", {"relation": "descendant", "minor": False, "generation": False, "gift": 150_000_000, "debt": 0, "marriageUsed": 100_000_000, "priorGift": 0, "priorDeduction": 0, "priorTaxBase": 0, "priorTax": 0, "file": True}),
        ("grandparent_minor_skip", {"relation": "ancestor", "minor": True, "generation": True, "gift": 2_500_000_000, "debt": 0, "marriageUsed": 0, "priorGift": 0, "priorDeduction": 0, "priorTaxBase": 0, "priorTax": 0, "file": False}),
        ("prior_gift_10y", {"relation": "descendant", "minor": False, "generation": False, "gift": 200_000_000, "debt": 10_000_000, "marriageUsed": 0, "priorGift": 80_000_000, "priorDeduction": 50_000_000, "priorTaxBase": 30_000_000, "priorTax": 2_000_000, "file": True}),
        ("small_below_min", {"relation": "relative", "minor": False, "generation": False, "gift": 12_000_000, "debt": 0, "marriageUsed": 0, "priorGift": 0, "priorDeduction": 0, "priorTaxBase": 0, "priorTax": 0, "file": False}),
    ]
    for name, inp in gift_cases:
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(inp)}))")
        add("kr_gift_tax", name, inp, json.loads(out))

    # ---------------- kr_inheritance_tax ----------------
    ctx = make_ctx(HUB / "inheritance-tax" / "index.html", "({compute: compute})")
    inh_cases = [
        ("spouse_2children_1_5b", {"estate": 1_500_000_000, "debt": 0, "gift": 0, "giftTaxPaid": 0, "finance": 0, "children": 2, "minors": 0, "minorAge": 0, "elders": 0, "hasSpouse": True, "spouseGot": 0, "house": 0, "skipGeneration": False}),
        ("spouse_only_1b", {"estate": 1_000_000_000, "debt": 100_000_000, "gift": 0, "giftTaxPaid": 0, "finance": 0, "children": 0, "minors": 0, "minorAge": 0, "elders": 0, "hasSpouse": True, "spouseGot": 0, "house": 0, "skipGeneration": False}),
        ("no_spouse_minors_finance_house", {"estate": 2_000_000_000, "debt": 50_000_000, "gift": 100_000_000, "giftTaxPaid": 5_000_000, "finance": 200_000_000, "children": 3, "minors": 2, "minorAge": 10, "elders": 1, "hasSpouse": False, "spouseGot": 0, "house": 600_000_000, "skipGeneration": False}),
        ("skip_generation", {"estate": 3_000_000_000, "debt": 0, "gift": 0, "giftTaxPaid": 0, "finance": 0, "children": 1, "minors": 0, "minorAge": 0, "elders": 0, "hasSpouse": True, "spouseGot": 400_000_000, "house": 0, "skipGeneration": True}),
        ("below_threshold", {"estate": 400_000_000, "debt": 0, "gift": 0, "giftTaxPaid": 0, "finance": 0, "children": 2, "minors": 0, "minorAge": 0, "elders": 0, "hasSpouse": True, "spouseGot": 0, "house": 0, "skipGeneration": False}),
    ]
    for name, inp in inh_cases:
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(inp)}))")
        add("kr_inheritance_tax", name, inp, json.loads(out))

    # ---------------- kr_housing_capital_gains ----------------
    ctx = make_ctx(HUB / "housing-capital-gains" / "index.html", "({compute: compute})")
    cgt_cases = [
        ("one_house_under_12eok_exempt_2027", "2027", {"sale": 1_000_000_000, "acq": 600_000_000, "cost": 20_000_000, "acqT": "2018-05-01", "saleT": "2027-03-01", "resideMonths": 96, "houses": "1", "adjusted": False, "mode": "2027", "relief": "none"}),
        ("one_house_high_value_2027", "2027", {"sale": 2_000_000_000, "acq": 800_000_000, "cost": 30_000_000, "acqT": "2015-06-01", "saleT": "2027-06-01", "resideMonths": 120, "houses": "1", "adjusted": False, "mode": "2027", "relief": "none"}),
        ("short_term_6m", "2027", {"sale": 800_000_000, "acq": 700_000_000, "cost": 10_000_000, "acqT": "2026-10-01", "saleT": "2027-04-01", "resideMonths": 0, "houses": "2", "adjusted": False, "mode": "2027", "relief": "none"}),
        ("multi_house_surcharge_2027", "2027", {"sale": 1_500_000_000, "acq": 900_000_000, "cost": 20_000_000, "acqT": "2019-01-01", "saleT": "2027-05-01", "resideMonths": 24, "houses": "3", "adjusted": True, "mode": "2027", "relief": "none"}),
        ("one_house_relief_2028", "2028", {"sale": 1_300_000_000, "acq": 700_000_000, "cost": 20_000_000, "acqT": "2019-01-01", "saleT": "2028-04-01", "resideMonths": 60, "houses": "1", "adjusted": False, "mode": "2028", "relief": "senior"}),
        ("long_lived_2029", "2029", {"sale": 2_500_000_000, "acq": 500_000_000, "cost": 50_000_000, "acqT": "2005-01-01", "saleT": "2029-04-01", "resideMonths": 240, "houses": "1", "adjusted": False, "mode": "2029", "relief": "none"}),
        ("one_house_2026_mode", "2026", {"sale": 1_800_000_000, "acq": 900_000_000, "cost": 20_000_000, "acqT": "2016-01-01", "saleT": "2026-09-01", "resideMonths": 60, "houses": "1", "adjusted": False, "mode": "2026", "relief": "none"}),
    ]
    for name, mode_key, p in cgt_cases:
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(p)}, {json.dumps(mode_key)}))")
        add("kr_housing_capital_gains", name, {"mode_key": mode_key, **p}, json.loads(out))

    # ---------------- jp_take_home ----------------
    ctx = make_ctx(JP / "take-home-pay-2026" / "index.html", None)
    jp_cases = [
        ("6m_tokyo_lt40", {"annual": 6_000_000, "bonusPct": 0, "ageBracket": "lt40", "pref": 12, "spouse": 0, "depGeneral": 0, "depSpecific": 0, "other": 0}),
        ("6m_tokyo_40to64_bonus", {"annual": 6_000_000, "bonusPct": 20, "ageBracket": "40to64", "pref": 12, "spouse": 380000, "depGeneral": 1, "depSpecific": 1, "other": 0}),
        ("10m_osaka_deps", {"annual": 10_000_000, "bonusPct": 30, "ageBracket": "40to64", "pref": 26, "spouse": 480000, "depGeneral": 2, "depSpecific": 1, "other": 500000}),
        ("4m_okinawa_lt40", {"annual": 4_000_000, "bonusPct": 0, "ageBracket": "lt40", "pref": 46, "spouse": 0, "depGeneral": 0, "depSpecific": 0, "other": 0}),
        ("15m_tokyo_ge65", {"annual": 15_000_000, "bonusPct": 10, "ageBracket": "ge65", "pref": 12, "spouse": 0, "depGeneral": 0, "depSpecific": 0, "other": 1_000_000}),
        ("low_3m_hokkaido", {"annual": 3_000_000, "bonusPct": 0, "ageBracket": "lt40", "pref": 0, "spouse": 0, "depGeneral": 1, "depSpecific": 0, "other": 0}),
    ]
    for name, inp in jp_cases:
        out = ctx.eval(f"JSON.stringify(window.TEDORI.calc({json.dumps(inp)}))")
        add("jp_take_home", name, inp, json.loads(out))

    # ---------------- jp_furusato_limit ----------------
    ctx = make_ctx(JP / "furusato-tax" / "index.html", "({compute: compute})")
    furu_cases = [
        ("6m_single", {"income": 6_000_000, "spouse": 0, "general": 0, "specific": 0, "other": 0, "donationRaw": None}),
        ("6m_family", {"income": 6_000_000, "spouse": 1, "general": 1, "specific": 1, "other": 0, "donationRaw": None}),
        ("10m_donation", {"income": 10_000_000, "spouse": 1, "general": 1, "specific": 0, "other": 200_000, "donationRaw": 100_000}),
        ("3_5m_low", {"income": 3_500_000, "spouse": 0, "general": 0, "specific": 0, "other": 0, "donationRaw": None}),
        ("20m_high", {"income": 20_000_000, "spouse": 1, "general": 2, "specific": 1, "other": 0, "donationRaw": 500_000}),
        ("very_low_2m", {"income": 2_000_000, "spouse": 0, "general": 0, "specific": 0, "other": 0, "donationRaw": None}),
    ]
    for name, inp in furu_cases:
        out = ctx.eval(f"JSON.stringify(__api.compute({json.dumps(inp)}))")
        add("jp_furusato_limit", name, inp, json.loads(out))

    OUT.write_text(json.dumps(vectors, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(vectors)} vectors to {OUT}")


if __name__ == "__main__":
    main()
