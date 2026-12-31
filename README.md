# KR·JP Payroll & Tax Engine — MCP server

Deterministic **Korea + Japan payroll and tax calculators** for AI agents (Claude, ChatGPT, Cursor,
Claude Code, any MCP client). Every tool is plain arithmetic over published statutory rates —
**no LLM calls at runtime, no external APIs, no stored user data** — and every response carries its
`basis_year`, `sources` and a disclaimer so the agent can quote the basis with the number.

- 11 tools: 5 free, 6 PRO (subscription-gated through MCPize's `X-MCPize-Plan-ID` header)
- **2027 rates live on day one**: Korean national pension 5.0% / long-term care 13.90% / employment
  insurance 2.0%, and the **freelancer withholding change 3.3% → 2.2% for payments from 2027-01-01**
  (소득세법 제129조, 법률 제22151호) — most calculators still show 3.3%.
- Japan 令和8年 (2026): 協会けんぽ 47-prefecture rates (東京 9.85%), 介護 1.62%, 子ども・子育て支援金
  0.23%, 厚生年金 18.3%, 雇用保険 5/1,000 worker · 8.5/1,000 employer, new 給与所得控除 (min ¥740,000)
- Ported 1:1 from the hub's browser calculators and verified against the original JS on **48 golden
  vectors** plus 45 unit/protocol tests (in-memory, real HTTP Streamable transport, real stdio).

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
| `kr_severance_pay` | 퇴직금: 3-month average wage, 통상임금 floor, eligibility (1 yr + 15 h/week), retirement income tax, 14-day deadline, late interest, IRP rule. |
| `kr_freelancer_tax` | 3.3% → **2.2%** withholding from 2027 (payment-date basis, exceptions at 3.3%), expense-rate vs bookkeeping May settlement, no-bookkeeping penalty. |
| `kr_gift_tax` | 증여세: relationship deductions, 10-year aggregation, 혼인·출산 공제, 세대생략 30/40%, prior-tax and filing credits. |
| `kr_inheritance_tax` | 상속세: 기초·인적·일괄·배우자·금융재산·동거주택 공제, 세대생략, 신고세액공제. |
| `kr_housing_capital_gains` | 주택 양도소득세 2026–2029: 1-house exemption (12억), long-term deduction 표1/표2 incl. 2028 rule, short-term 60/70%, multi-house surcharge, relocation relief. |
| `kr_jp_offer_comparison` | **Flagship**: runs both engines side by side — employee net, employer social insurance, severance accrual (KR 1/12), employer total cost, net-to-cost ratio, optional FX conversion by `jpy_krw_per_100`. |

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

## Plan gating (MCPize)

MCPize's gateway adds `X-MCPize-Plan-ID` to every request from a subscriber on a plan. The PRO tools
call `require_pro()` which compares it with the UUIDs configured in the server environment:

| Variable | Meaning |
|---|---|
| `PRO_PLAN_ID` | UUID of the PRO plan (Grow → Monetize → *Copy plan ID*). Comma-separated IDs allowed. |
| `TEAM_PLAN_ID` | Optional second plan UUID accepted for PRO tools. |
| `UPGRADE_URL` | URL shown in the refusal message (default `https://mcpize.com/mcp/kr-jp-payroll-tax`). |

- **Neither variable set** (local, stdio, self-hosted, tests): all tools open.
- **Set**: PRO tools return a clear `ToolError` unless the request carries a matching plan ID; the
  free-plan ID (a different UUID) and anonymous calls are refused with a message listing the free tools.
- MCPize Free hosting plan allows 1 secret per server → put PRO IDs in `PRO_PLAN_ID` only.
- MCPize's own gateway authenticates callers (API key / OAuth); hosted containers are reached only
  through the gateway, so the header cannot be forged by end users.

The first refusal happens inside the tool, so friction is visible but the caller keeps access to
the free tools and to the `upgrade_url`.

---

## Response envelope

Every tool returns the same structure (also exposed as MCP `structuredContent`):

```json
{
  "ok": true,
  "tool": "kr_net_pay",
  "basis_year": 2027,
  "result": { "monthly_net_pay_won": 4095369, "income_tax_annual_won": 4362500, "...": "..." },
  "sources": ["국민연금법 부칙(법률 제20903호, 2025-04-02)...", "..."],
  "notes": ["Annualised estimate; monthly withholding (간이세액표) can differ by a few thousand won."],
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
| KR income tax / credits | 소득세법 제47·50·55·59조의2 (annualised estimate) | 2026–2027 |
| KR severance / retirement tax | 근퇴법 제8·9조, 근기법 시행령 제2조, 소득세법 제48조 | 2026 |
| KR gift / inheritance / housing CGT | 상증세법·소득세법 2026 rules, 2028 long-residence transition | 2026–2029 |
| JP health (協会けんぽ) | 令和8年度 47 prefectures (東京 9.85%), 介護 1.62%, 支援金 0.23%, 厚生年金 18.3% | 2026 |
| JP employment insurance | 令和8年度 一般 business: worker 5/1,000, employer 8.5/1,000 (MHLW) | 2026-04-01~2027-03-31 |
| JP income/resident tax | 令和8年分 速算表·給与所得控除(min ¥740,000)·基礎控除(104/67/62만)·復興 2.1%; 住民税 10% + 均等割 5,000 | 2026 |

**Labelled assumptions** (inputs, not facts): KR employer 산재 rate (default 0.7%) and
고용안정·직업능력개발 (0.25%, employers under 150); JP employer 労災 (0.3%), optional JP retirement
reserve (0%); JP furusato social-insurance estimate (15% of salary); KR net-pay income tax is an
annualised settlement-style estimate rather than the NTS monthly withholding table.

**Update calendar**: KR rates change each January (and the NP base range each July); JP health
rates each March payroll / April, income-tax rules each January. Re-check `kr_jp_statutory_rates`
and `sources.py` before each January. The hub calculators (`deploy/jeolse-etf-hub`,
`deploy/neminiss.github.io`) remain the source of truth for the shared logic; regenerate golden
vectors with `scripts/generate_golden.py` if the engines change.

---

## Development

```bash
uv sync --frozen            # or: python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
uv run --frozen pytest -q   # 45 tests: parity(48 vectors), rules, compare, access, protocol (memory/HTTP/stdio)
uv run --frozen python scripts/generate_golden.py   # regenerate tests/golden_vectors.json from the hub JS (quickjs)
uv run --frozen python -m krjp_payroll_mcp.server --stdio
```

```
src/krjp_payroll_mcp/
  server.py        FastMCP tools, prompts, /health, HTTP + stdio entry
  access.py        X-MCPize-Plan-ID gating (PRO_PLAN_ID / TEAM_PLAN_ID)
  core/            pure engines (no FastMCP import): kr_payroll, kr_severance, kr_freelancer,
                   kr_gift, kr_inheritance, kr_housing_cgt, jp_payroll, jp_furusato, compare,
                   sources, num
tests/             parity, rules, compare, access, server (in-memory + HTTP + stdio)
scripts/           generate_golden.py (JS → golden vectors via quickjs)
```

---

## Legal

MIT License (see `LICENSE`). Privacy policy: `PRIVACY.md`. Outputs are general information and not
tax or legal advice.
