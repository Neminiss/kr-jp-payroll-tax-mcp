#!/usr/bin/env python3
"""Generate launch assets (icon + listing preview screenshots) with Pillow.

Outputs into assets/:
  icon-512.png            — MCPize / directory icon (512×512 PNG)
  screenshot-offer.png    — mock MCP client transcript for kr_jp_offer_comparison
  screenshot-freelancer.png — mock transcript for kr_freelancer_tax (2027 2.2% withholding)

Usage: python scripts/make_assets.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from krjp_payroll_mcp.core.compare import compare_offer  # noqa: E402
from krjp_payroll_mcp.core.kr_freelancer import compute_freelancer  # noqa: E402
from krjp_payroll_mcp.core.num import js_round  # noqa: E402

OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)

CJK = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"

NAVY = (15, 23, 42)
TEAL = (45, 212, 191)
SLATE = (100, 116, 139)
LIGHT = (226, 232, 240)
WHITE = (248, 250, 252)
AMBER = (251, 191, 36)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def make_icon() -> None:
    size = 512
    img = Image.new("RGB", (size, size), NAVY)
    d = ImageDraw.Draw(img)
    # diagonal two-tone background
    d.polygon([(0, 0), (size, 0), (0, size)], fill=(17, 33, 61))
    # rounded inner card
    d.rounded_rectangle([48, 48, size - 48, size - 48], radius=72, outline=TEAL, width=6)
    # ₩ (Korea) top-left, ¥ (Japan) bottom-right
    f_big = font(CJK, 190)
    d.text((112, 86), "₩", font=f_big, fill=WHITE)
    d.text((222, 232), "¥", font=f_big, fill=TEAL)
    # small "%" badge
    f_pct = font(CJK, 84)
    d.ellipse([356, 96, 452, 192], fill=AMBER)
    d.text((378, 98), "%", font=f_pct, fill=NAVY)
    # baseline strip
    d.rounded_rectangle([112, 414, 400, 428], radius=7, fill=SLATE)
    img.save(OUT / "icon-512.png")


def wrap_words(text: str, fnt: ImageFont.FreeTypeFont, max_px: int, draw: ImageDraw.ImageDraw) -> list[str]:
    """Word-aware wrap (falls back to character wrap for long words)."""
    lines: list[str] = []
    cur = ""
    for word in text.split(" "):
        candidate = f"{cur} {word}".strip()
        if draw.textlength(candidate, font=fnt) <= max_px:
            cur = candidate
            continue
        if cur:
            lines.append(cur)
        cur = ""
        if draw.textlength(word, font=fnt) <= max_px:
            cur = word
        else:
            for ch in word:
                if draw.textlength(cur + ch, font=fnt) <= max_px:
                    cur += ch
                else:
                    lines.append(cur)
                    cur = ch
    if cur:
        lines.append(cur)
    return lines


def render_card(title: str, prompt: str, tool: str, args: dict, lines: list[tuple[str, str]], footer: str, path: Path) -> None:
    W, H = 1280, 860
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    f_title = font(CJK, 34)
    f_label = font(CJK, 21)
    f_body = font(MONO, 23)
    f_value = font(MONO, 22)
    f_small = font(CJK, 20)

    d.rectangle([0, 0, W, 84], fill=(17, 33, 61))
    d.text((40, 22), title, font=f_title, fill=WHITE)
    d.rectangle([40, 96, 60, 126], fill=TEAL)
    d.text((76, 96), "You", font=f_label, fill=TEAL)
    y = 140
    for ln in wrap_words(prompt, f_body, W - 120, d)[:4]:
        d.text((76, y), ln, font=f_body, fill=LIGHT)
        y += 33

    y += 20
    call_text = f"→ {tool}({json.dumps(args, ensure_ascii=False)})"
    if len(call_text) > 86:
        call_text = call_text[:85] + "…"
    d.rounded_rectangle([40, y, W - 40, y + 64], radius=14, fill=(24, 44, 74))
    d.text((64, y + 14), call_text, font=font(MONO, 18), fill=AMBER)
    y += 92

    d.text((76, y), "KR·JP Payroll & Tax Engine", font=f_label, fill=TEAL)
    y += 40
    label_x, value_x = 76, 520
    value_max = W - value_x - 40
    for key, val in lines:
        label_lines = wrap_words(key, f_label, value_x - label_x - 16, d)
        value_lines = wrap_words(val, f_value, value_max, d)
        n = max(len(label_lines), len(value_lines))
        if y + n * 32 > H - 96:
            break
        for i in range(n):
            if i < len(label_lines):
                d.text((label_x, y + i * 32), label_lines[i], font=f_label, fill=SLATE)
            if i < len(value_lines):
                d.text((value_x, y + i * 32), value_lines[i], font=f_value, fill=WHITE)
        y += n * 32 + 8

    d.line([40, H - 78, W - 40, H - 78], fill=(30, 41, 59), width=2)
    d.text((40, H - 58), footer, font=f_small, fill=SLATE)
    img.save(path)


def make_screenshots() -> None:
    r = compare_offer(
        kr_annual_salary_krw=90_000_000,
        jp_annual_salary_jpy=8_000_000,
        jpy_krw_per_100=950,
    )
    kr, jp = r["kr"], r["jp"]
    lines = [
        ("Korea | gross / year", f"₩{js_round(kr['gross_annual']):,}"),
        ("Korea | employee net / year", f"₩{js_round(kr['employee_net_annual']):,}  ({kr['employee_net_rate'] * 100:.1f}% of gross)"),
        ("Korea | employer cost / year", f"₩{js_round(kr['employer_total_cost']):,}  (incl. severance 1/12 + employer insurances)"),
        ("Japan | gross / year", f"¥{js_round(jp['gross_annual']):,}"),
        ("Japan | employee net / year", f"¥{js_round(jp['employee_net_annual']):,}  ({jp['employee_net_rate'] * 100:.1f}% of gross)"),
        ("Japan | employer cost / year", f"¥{js_round(jp['employer_total_cost']):,}  (matched insurances + 0.85% + 0.3% + 0.36% childcare levy)"),
        ("Japan net at ¥100 = ₩950", f"₩{js_round(jp['employee_net_annual'] * 9.5):,}"),
        ("basis_year", f"KR {kr['basis_year']} · JP 令和8年 (2026)  |  sources attached  |  not tax advice"),
    ]
    render_card(
        "KR·JP Payroll & Tax Engine — offer comparison",
        "I have a 90,000,000 won offer in Seoul and an 8,000,000 yen offer in Tokyo. At 100 yen = 950 won, which leaves me more after tax, and what does each cost the employer?",
        "kr_jp_offer_comparison",
        {"kr_annual_salary_krw": 90000000, "jp_annual_salary_jpy": 8000000, "jpy_krw_per_100": 950},
        lines,
        "MCP server · 11 tools · 5 free · deterministic, no LLM at runtime · Korea 2027 rates · Japan 令和8年 (2026) rates",
        OUT / "screenshot-offer.png",
    )

    f = compute_freelancer(income=60_000_000, payment_year=2027)
    w = f["withholding"]
    a = f["option_a_expense_rate"]
    b = f["option_b_bookkeeping"]
    def settle_label(refund: int) -> str:
        return f"May refund ₩{refund:,}" if refund >= 0 else f"May extra payment ₩{abs(refund):,}"

    old = compute_freelancer(income=60_000_000, payment_year=2026)
    lines = [
        ("Withholding 2027", f"2.2% = ₩{w['total_won']:,}  (income tax ₩{w['income_tax_won']:,} + local ₩{w['local_income_tax_won']:,})"),
        ("Net received", f"₩{w['net_received_won']:,} on ₩60,000,000"),
        ("Option A | expense rate", f"tax ₩{a['total_tax_won']:,}  →  {settle_label(f['refund_option_a_won'])}"),
        ("Option B | bookkeeping", f"tax ₩{b['total_tax_won']:,}  →  {settle_label(f['refund_option_b_won'])}"),
        ("Same job paid in 2026 (3.3%)", f"withheld ₩{old['withholding']['total_won']:,}  →  {settle_label(old['refund_option_a_won'])}"),
        ("Rule", "소득세법 제129조①3 (법률 제22151호): 2% + 0.2% local from 2027-01-01"),
        ("Note", "rate follows the PAYMENT date; medical, insurance, door-to-door and delivery stay at 3.3%"),
    ]
    render_card(
        "KR·JP Payroll & Tax Engine — freelancer 2027 withholding",
        "As a Korean freelance programmer paid 60,000,000 won in 2027, how much is withheld now and what will I get back or owe in May?",
        "kr_freelancer_tax",
        {"gross_income_krw": 60000000, "payment_year": 2027, "job_code": "940909"},
        lines,
        "MCP server · 11 tools · 5 free · deterministic, no LLM at runtime · Korea 2027 rates · Japan 令和8年 (2026) rates",
        OUT / "screenshot-freelancer.png",
    )


if __name__ == "__main__":
    make_icon()
    make_screenshots()
    print("assets written to", OUT)
