# KR·JP Payroll & Tax Engine — MCP server

Deterministic **Korea + Japan payroll and tax calculators** for AI agents (Claude, ChatGPT, Cursor,
Claude Code, any MCP client). Every tool is plain arithmetic over published statutory rates —
**no LLM calls at runtime, no external APIs, no stored user data** — and every response carries its
`basis_year`, `sources` and a disclaimer so the agent can quote the basis with the number.

- 11 tools: 5 free, 6 PRO (subscription-gated through MCPize's `X-MCPize-Plan-ID` + `X-MCPize-User-ID`
  headers, fail-closed; each PRO tool description starts with `[PRO]`). After 2027-01-01 the service
  needs no third-party API key — callers authenticate with their MCPize API key or OAuth token.
- **Korea 2027 rates live on day one**: Korean national pension 5.0% / long-term care 13.90% / employment
  insurance 2.0%, and the **freelancer withholding change 3.3% → 2.2% for payments from 2027-01-01**
  (소득세법 제129조, 법률 제22151호) — most calculators still show 3.3%.
- **Japan — 令和8年 (2026) rates**: 協会けんぽ 47-prefecture rates (東京 9.85%), 介護 1.62%, 子ども・子育て支援金
  0.23%, 厚生年金 18.3%, 雇用保険 5/1,000 worker · 8.5/1,000 employer, new 給与所得控除 (min ¥740,000).
  令和9年度 (2027) social-insurance rates (協会けんぽ from March 2027, 雇用保険 from April 2027, pension ceiling
  680,000 yen from September 2027) are listed in `kr_jp_statutory_rates` as upcoming changes.
- Ported from the hub's browser calculators. **48 golden vectors** (hub-JS parity; vectors where the hub
  itself had a statutory bug are refreshed to the corrected law values and marked `statutory_fixed`)
  plus unit / regression / protocol tests — run `pytest -q` for the current count (84 at 2027-01-01).

---

## Tools

### Free (discovery tier)

| Tool | What it does |
|---|---|
| `kr_jp_statutory_rates` | Rate tables, effective dates, caps for KR (2026/2027) and JP (令和8年), incl. all 47 prefecture health rates. Call this first to quote rates. |
| `kr_net_pay` | Korea take-home pay (연봉 실수령액): 4 insurances, income tax, local tax, monthly/annual net. Options: tax year, meal allowance, dependents, child tax credit. |
| `kr_social_insurance` | Korea 4대보험 for one month of wages — employee **and** employer side (NP cap 410,000–6,590,000원 applied). |
| `jp_take_home` | Japan take-home (手取り): salary-income deduction, 社会保険 (prefecture, age bracket, bonus split), 所得税 + 復興特別所得税, 住民税. |
| `jp_furusato_limit` | ふるさと納税 donation limit (控除上限額) and, optionally, the full deduction breakdown for a given donation. |

### PRO (subscription tier)

| Tool | What it does |
|---|---|
| `kr_severance_pay` | [PRO] 퇴직금: 3-month average wage, 통상임금 floor (근로기준법 §2②), eligibility (1 calendar year + 15 h/week), retirement income tax, 14-day deadline, late interest, IRP rule. |
| `kr_freelancer_tax` | [PRO] 3.3% → **2.2%** withholding from 2027 (payment-date basis, exceptions at 3.3%), expense-rate (2025 귀속 고시; 2.8x/3.4x cap) vs bookkeeping May settlement, no-bookkeeping penalty (max 20%, 0.07% floor), yellow-umbrella cap 6/5/4/2M won. |
| `kr_gift_tax` | [PRO] 증여세: relationship deductions, 10-year aggregation, 혼인·출산 공제 (직계존속 donor only), 세대생략 30/40%, prior-tax and filing credits. |
| `kr_inheritance_tax` | [PRO] 상속세: 기초·인적·일괄·배우자·금융재산(≤2천만 전액, 초과 max(20%, 2천만), 한도 2억)·동거주택 공제, §24 종합한도, §25② 과세최저한(과세표준 50만), per-child minor ages, 세대생략, 신고세액공제. |
| `kr_housing_capital_gains` | [PRO] 주택 양도소득세 2026–2029: 1-house exemption (12억 + 2-year residence for regulated-area purchases on/after 2017-08-03 via `acquired_in_adjusted_area`), long-term deduction 표1/표2 incl. 2028 rule, short-term 60/70%, multi-house surcharge (mode rates), relocation relief; rules follow `sale_date`. |
| `kr_jp_offer_comparison` | [PRO] **Flagship**: runs both engines side by side — employee net, employer social insurance (JP incl. 子ども・子育て拠出金 0.36%), severance accrual (KR 1/12), employer total cost, net-to-cost ratio (fractions, e.g. 0.78), optional FX conversion by `jpy_krw_per_100` (preserved as given). |

### Example prompts

- "I have a 90,000,000 KRW offer in Seoul and an 8,000,000 JPY offer in Tokyo. Which leaves me more after tax and what does each cost the employer?"
- "What is the monthly take-home on a 60 million won salary in 2027?"
- "How much severance and retirement income tax for 5 years on 4,000,000 won a month?"
- "As a Korean freelancer paid 60,000,000 won in January 2027, how much is withheld and what will I settle in May?"
- "How much can I donate with furusato nozei on a 6,000,000 yen salary in Tokyo?"
- "What is the gift tax if a parent gives 300 million won to a child?"

---

## Connect

### Hosted on MCPize (paid tiers + free tier)

After the listing is published, the MCP endpoint is shown on the listing page. In MCPize the server
is available to every client as **"KR·JP Payroll & Tax Engine"** with one API key.

### Local (stdio)

```bash
# Claude Code
claude mcp add kr-jp-payroll-tax -- uv run --directory /path/to/kr-jp-payroll-tax-mcp --frozen python -m krjp_payroll_mcp.server --stdio

# or from a checkout
python -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m krjp_payroll_mcp.server --stdio
```

Claude Desktop / Cursor `mcp.json`:

```json
{
  "mcpServers": {
    "kr-jp-payroll-tax": {
      "command": ".venv/bin/python",
      "args": ["-m", "krjp_payroll_mcp.server", "--stdio"],
      "env": { "PYTHONPATH": "/absolute/path/to/kr-jp-payroll-tax-mcp/src" }
    }
  }
}
```

### HTTP (Streamable HTTP)

```bash
PYTHONPATH=src PORT=8080 HOST=127.0.0.1 .venv/bin/python -m krjp_payroll_mcp.server
# MCP endpoint: http://127.0.0.1:8080/mcp   health: http://127.0.0.1:8080/health
```

Docker (self-hosting): `docker build -t kr-jp-payroll-tax . && docker run -p 8080:8080 kr-jp-payroll-tax`

---

## Plan gating (MCPize) — fail-closed

MCPize's gateway authenticates the caller and forwards `X-MCPize-Plan-ID` (the plan UUID linked to
the caller's subscription) and `X-MCPize-User-ID`. A PRO tool is allowed only when **both** headers
are present and the plan ID matches a configured UUID:

| Variable | Meaning |
|---|---|
| `PRO_PLAN_ID` | UUID of the PRO plan (Grow → Monetize → *Copy plan ID*). Comma-separated IDs allowed. |
| `TEAM_PLAN_ID` | Optional second plan UUID accepted for PRO tools. |
| `UPGRADE_URL` | URL shown in the refusal message (default `https://mcpize.com/mcp/kr-jp-payroll-tax`). |
| `ALLOW_OPEN_MODE` | `1` = explicit local open mode for stdio/self-hosting/tests (alias `MCP_OPEN_MODE`). Ignored when hosted (`K_SERVICE` set) or when a plan ID is configured. |

- **Neither plan variable set** → **fail-closed**: PRO tools are refused and an ERROR is logged
  (`PRO gating is fail-closed: PRO_PLAN_ID/TEAM_PLAN_ID is not configured`). A missing secret can no
  longer make every paid tool free. Local stdio use needs `ALLOW_OPEN_MODE=1`.
- **Set** → PRO tools return a clear `ToolError` unless the request carries a matching plan ID *and*
  a non-empty `X-MCPize-User-ID`; the free-plan ID and anonymous calls are refused with a message
  listing the free tools.
- MCPize Free hosting plan allows 1 secret per server → put PRO IDs in `PRO_PLAN_ID` only.
- Measured 2027-01-01 with a valid owner Bearer token: a caller-supplied `X-MCPize-Plan-ID` equal to
  the real PRO plan UUID (with or without `X-MCPize-User-ID`) was refused, i.e. the gateway does not
  forward caller-supplied `X-MCPize-*` headers. Hosted containers are reached only through the gateway.
- The refusal happens inside the tool, so friction is visible but the caller keeps access to the
  free tools and to the `upgrade_url`.

---

## Response envelope

Every tool returns the same structure (also exposed as MCP `structuredContent`):

```json
{
  "ok": true,
  "tool": "kr_net_pay",
  "basis_year": 2027,
  "result": { "monthly_net_pay_won": 4125484, "income_tax_annual_won": 4033977, "deduction_method": "insurance_special_deduction", "...": "..." },
  "sources": ["국민연금법 부칙(법률 제20903호, 2025-04-02)...", "..."],
  "notes": ["Annualised year-end settlement estimate (annual deductions taken once, divided by 12); monthly withholding (간이세액표) can differ by tens of thousands of won per month."],
  "disclaimer": "General information only — an estimate from published statutory rates, not tax, legal or payroll advice..."
}
```

- Money fields ending in `_won` / `_jpy` are whole numbers (daily-wage fields keep 2 decimals).
- Invalid inputs raise a `ToolError` with an actionable message (e.g. valid job codes, valid prefectures).

---

## Accuracy, basis and what is an assumption

| Item | Basis | Effective |
|---|---|---|
| KR national pension | 4.75% → 5.00% each (법률 제20903호); base 410,000~6,590,000원 | 2026 / 2027-01-01 |
| KR health / long-term care | 7.19% (3.595% each); LTC 13.14% → 13.90% (영 제37003호) | 2026 / 2027-01-01 |
| KR employment insurance | 1.8% → 2.0% total (영 제37053호) | 2026 / 2027-01-01 |
| KR business-income withholding | 3.3% → **2.2%** (법률 제22151호 부칙 제16조, payment-date basis) | 2027-01-01 |
| KR income tax / credits | 소득세법 제47·50·51·52·55·59·59조의2·59조의4 (annualised settlement estimate; keeps the cheaper of 보험료 특별소득공제 vs 표준세액공제 13만원; child credit 3+ = 40만/child from 2027) | 2026–2027 |
| KR severance / retirement tax | 근퇴법 제8·9조, 근기법 제2조②(통상임금 하한), 제37조·시행령 제17조(지연이자 20%), 소득세법 제48조 | 2027 |
| KR gift / inheritance / housing CGT | 상증세법(법률 제22150호, 2027-01-01) 제18~27조·제47조②·제53조·제53조의2·제57조; 소득세법 제89조·시행령 제154조(거주 2년)·제95조·제104조⑧, 2028 long-residence transition | 2026–2029 |
| JP health (協会けんぽ) | 令和8年度 47 prefectures (東京 9.85%), 介護 1.62%, 支援金 0.23%, 厚生年金 18.3% | 2026 |
| JP employment insurance | 令和8年度 一般 business: worker 5/1,000, employer 8.5/1,000 (MHLW) | 2026-04-01~2027-03-31 |
| JP income/resident tax | 令和8年分 速算表·給与所得控除(min ¥740,000)·基礎控除(104/67/62→48/32/16/0万円 taper)·復興 2.1%; 住民税 10% + 基礎控除43万円(taper) + 均等割 5,000 | 2026 |

**Labelled assumptions** (inputs, not facts): KR employer 산재 rate (default 0.7%) and
고용안정·직업능력개발 (0.25%, employers under 150); JP employer 労災 (0.3%), 子ども・子育て拠出金 0.36%,
optional JP retirement reserve (0%); JP standard monthly remuneration approximated by flooring the
monthly wage to ¥10,000 (floors 58,000 health / 88,000 pension) instead of the official grade table;
JP furusato social-insurance estimate (15% of salary); KR net-pay income tax is an annualised
year-end settlement estimate rather than the NTS monthly withholding table; KR offer-comparison
severance accrual is 1/12 of salary (the severance tool uses the statutory average-wage formula).

**Update calendar**: KR rates change each January (and the NP base range each July). JP: 協会けんぽ
令和9年度 rates from March 2027 (2027-03分〜), 雇用保険 from 2027-04-01, 厚生年金 standard-remuneration
ceiling 680,000 yen from 2027-09, income-tax rules each January. Re-check `kr_jp_statutory_rates`
and `sources.py` before each change date. The hub calculators (`deploy/jeolse-etf-hub`,
`deploy/neminiss.github.io`) remain the reference for the shared logic; regenerate golden vectors
with `scripts/generate_golden.py` if the engines change (it refreshes `statutory_fixed` vectors from
the corrected Python engine where the hub JS still holds an old rule).

---

## Development

```bash
uv sync --frozen            # or: python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
uv run --frozen pytest -q   # 88 tests: golden parity(48 vectors), rules, regressions (2027-01-01 audit), access, protocol (memory/HTTP/stdio)
uv run --frozen python scripts/generate_golden.py   # regenerate tests/golden_vectors.json from the hub JS (quickjs)
uv run --frozen python -m krjp_payroll_mcp.server --stdio
```

```
src/krjp_payroll_mcp/
  server.py        FastMCP tools, prompts, /health, HTTP + stdio entry
  access.py        fail-closed gating on X-MCPize-Plan-ID + X-MCPize-User-ID (PRO_PLAN_ID / TEAM_PLAN_ID, ALLOW_OPEN_MODE)
  core/            pure engines (no FastMCP import): kr_payroll, kr_severance, kr_freelancer,
                   kr_gift, kr_inheritance, kr_housing_cgt, jp_payroll, jp_furusato, compare,
                   sources, num
tests/             parity, rules, regressions_20270101 (audit P0/P1/P2), packaging, access, server (in-memory + HTTP + stdio)
scripts/           generate_golden.py (JS → golden vectors via quickjs)
```

---

## Legal

MIT License (see `LICENSE`). Privacy policy: `PRIVACY.md`. Outputs are general information and not
tax or legal advice.
