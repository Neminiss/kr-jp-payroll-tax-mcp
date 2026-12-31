# LAUNCH KIT — KR·JP Payroll & Tax Engine (MCP server)

Prepared 2027-01-01 (KST). Everything in this kit is ready to paste; the remaining steps are listed
in §7 and need the user's GitHub / MCPize / Claude accounts (see §4–§6 for the exact metadata).

---

## 1. What we are shipping, in one line

**KR·JP Payroll & Tax Engine** — the keyless, deterministic MCP server that answers Korea **and** Japan
payroll/tax questions for AI agents (take-home pay, 4 insurances, severance, freelancer withholding,
gift/inheritance tax, housing capital gains tax, furusato nozei, and a Korea-vs-Japan offer comparison),
with 2027 rates live from day one and every answer carrying its statutory source.

- MCPize slug: `kr-jp-payroll-tax` → listing URL expected `https://mcpize.com/mcp/kr-jp-payroll-tax`
- Repo: `https://github.com/neminiss/kr-jp-payroll-tax-mcp` (prepared locally, not pushed)
- Icon: `assets/icon-512.png` · Screenshots: `assets/screenshot-offer.png`,
  `assets/screenshot-freelancer.png` (regenerated 2027-01-01 with the corrected net-rate percentages)

## 2. Why this niche (decision record)

Evidence gathered 2027-01-01 with web searches on MCPize's own marketplace and the open web:

| Candidate | Competition seen | Paid wedge | Verdict |
|---|---|---|---|
| KR payroll/tax | `kkuldogu` (102 calculators, free MCP, 21 paid REST tools via x402), `OIYO` (147-country free MCP, MIT), a "Korea Tax, Labor & Statutory Compliance" connector — all free and comprehensive | Weak: free incumbents already cover KR-only | Not alone |
| JP payroll/tax | `jp-payroll-mcp` (30 tools, free, 4,689 assertions) | Weak alone | Not alone |
| **KR + JP, English-first, for global HR/EOR/fintech agents** | **No paid listing found** for a combined KR+JP engine on MCPize; the free ones are single-country and KR/JP-language-first. MCPize's paid tax listings are other countries (Canadian Tax $15/mo, Payroll Calc $9.99/mo, LATAM payroll API, UK calculator free) — money is being charged for tax/payroll MCP in general | **Strong**: cross-border employer cost + employee net in one call, 2027 KR reform + 令和8 JP rates, source-cited. Nobody else updates the **freelancer 3.3% → 2.2%** change on 2027-01-01 | ✅ **Pick** |
| GEO / AI-crawler audit | Crowded: `yas-geo-audit` (free OSS), `crawlreadiness.com`, `aeo.js`, `GeoReady`, `LLMsReady`, `innflows`; MCPize has "AI Visibility MCP" $9/mo, "seo-audit MCP" $29/mo, "Site Audit MCP" $5/mo, "Maks Agent SEO" free + x402. We already ship free Apify GEO actors | Weak — me-too in a sea of free tools | Rejected for the paid MVP (keep Apify actors free as funnel) |

The hub's own 50 KR + 8 JP calculators (validated December 2026, with JS golden vectors) are the
asset; porting them took the risk out of the build and lets the MCP server promise exact parity.

## 3. MCPize listing metadata (paste-ready)

- **Name (max ~40 chars)**: `KR·JP Payroll & Tax Engine`
- **Slug / server id**: `kr-jp-payroll-tax`
- **Tagline (≤80 chars)**: `Korea & Japan payroll and tax math for AI agents — Korea 2027 · Japan 令和8年 rates, sources included`
- **Category**: Finance (secondary: HR / Business)
- **Tags**: `tax`, `payroll`, `korea`, `japan`, `salary`, `severance`, `hr`, `finance`, `tax-calculator`, `2027`
- **Icon**: `assets/icon-512.png` (512×512 PNG)
- **Screenshots**: `assets/screenshot-offer.png`, `assets/screenshot-freelancer.png`

**Short description (≤160 chars)**

> Deterministic Korea + Japan payroll & tax calculators for agents: net pay, severance, freelancer withholding (2.2% from 2027), gift/inheritance, housing CGT, furusato nozei, KR-vs-JP offers.

**Long description (listing body)** — revised 2027-01-01 (audit P0-6, P1-12, P1-13)

> **Payroll and tax math an AI agent can trust — for Korea and Japan.**
>
> Ask in plain language; the agent calls one tool and gets the numbers, the basis year and the
> statute behind them. No LLM is called at runtime, nothing is scraped, and **no third-party tax or
> payroll API key is needed** — you connect with your own MCPize account/API key (or OAuth), which
> the MCPize gateway uses to authenticate every call.
>
> **Plans**: **Free** — 100 calls/month, the 5 free tools. **PRO** — $9/month (or $86/year, 20%
> off): 2,000 calls/month, all 11 tools, rate limit 100/min, $0.01 per call beyond the 2,000
> included calls (soft limit — you are only billed for actual overage).
>
> **Free tools (5)**
> - `kr_net_pay` — Korean take-home pay: 4 insurances, income tax, local tax, monthly & annual net (meal allowance, dependents, child credit).
> - `kr_social_insurance` — the four insurances for a monthly wage, employee **and** employer side.
> - `jp_take_home` — Japanese take-home: 協会けんぽ health by prefecture, 介護, 子ども・子育て支援金, 厚生年金, 雇用保険, 所得税+復興, 住民税.
> - `jp_furusato_limit` — ふるさと納税 donation limit and deduction breakdown.
> - `kr_jp_statutory_rates` — every rate, cap and effective date used, ready to quote.
>
> **[PRO] tools (6 — PRO plan required; also marked `[PRO]` on each tool card)**
> - `kr_severance_pay` — 퇴직금 with 통상임금 floor, retirement income tax, 14-day deadline, late interest, IRP rule.
> - `kr_freelancer_tax` — withholding **2.2% for payments from 2027-01-01** (still 3.3% for medical/insurance/door-to-door/delivery) + May expense-rate vs bookkeeping settlement.
> - `kr_gift_tax` / `kr_inheritance_tax` — deductions, 10-year aggregation, 세대생략 surcharge, credits.
> - `kr_housing_capital_gains` — 1-house exemption (incl. the 2-year residence rule for regulated-area purchases), long-term deduction (incl. 2028 rule), short-term rates, multi-house surcharge, relocation relief.
> - `kr_jp_offer_comparison` — **one call compares a Seoul offer and a Tokyo offer**: employee net, employer social insurance (incl. 子ども・子育て拠出金 0.36%), severance accrual, total employer cost, optional FX conversion.
>
> **Who it is for**: HR/EOR and global-payroll teams, fintech and HR-tech developers, accountants'
> assistants, relocation and offer-comparison workflows, and anyone using Claude/ChatGPT to run
> Korea or Japan numbers.
>
> **Basis years — Korea 2027 · Japan 令和8年 (2026)**. Korea: national pension 5.0%, long-term care
> 13.90%, employment insurance 2.0%, business-income withholding 3.3% → 2.2% for payments from
> 2027-01-01. Japan: 令和8年 rates (東京 9.85%, 介護 1.62%, 支援金 0.23%, 厚生年金 18.3%, 雇用保険
> 5/1,000 worker · 8.5/1,000 employer, 給与所得控除 min ¥740,000); 令和9年度 (2027) social insurance
> rates will be updated as announced (協会けんぽ from March 2027, 雇用保険 from April 2027, pension
> ceiling from September 2027).
>
> Every response includes `basis_year`, `sources` and a "not tax advice" disclaimer. Estimates only —
> confirm with a licensed professional before filing.

**Example prompts (listing "Try")**

1. "What is the monthly take-home on a 60,000,000 won salary in Korea in 2027?"
2. "Compare a 90,000,000 won offer in Seoul with an 8,000,000 yen offer in Tokyo at ¥100 = ₩950 — net pay and employer cost."
3. "How much severance and retirement income tax for 5 years on 4,000,000 won a month?"
4. "As a Korean freelance programmer paid 60,000,000 won in 2027, how much is withheld and what happens in May?"
5. "How much can I donate with furusato nozei on a 6,000,000 yen salary in Tokyo?"
6. "What gift tax if a parent gives 300 million won to a child, and what if it skips a generation?"

## 4. Pricing proposal (MCPize dashboard → Grow → Monetize → Public Plans)

| Plan | Price | Included | Tools | Notes |
|---|---|---|---|---|
| **Free** | $0 | 100 calls / month | 5 free tools | Discovery wedge; PRO tools return an upgrade message (this is where the `X-MCPize-Plan-ID` check bites). |
| **PRO** | **$9 / month** (yearly $86 ≈ 20% off) | 2,000 calls / month, then $0.01 / call overage | all 11 tools | Anchor: neighbouring paid listings are $5–29/mo (Site Audit $5, AI Visibility $9, Payroll Calc $9.99, Canadian Tax $15, seo-audit $29). |
| **Team** | **$29 / month** | 10,000 calls / month, organization purchase allowed | all 11 tools | For HR/EOR teams; optional, can be added later. |

- Keep **x402 pay-per-call off** for now (the 2026 market research: median x402 seller 21¢/month;
  not worth the USDC tax/ops overhead). Can be enabled later per tool (e.g. $0.02 for the comparison).
- After creating the plans: **copy the PRO plan UUID** → MCPize server → Settings → Environment →
  `PRO_PLAN_ID = <uuid>` (comma-separated IDs allowed; on the Free hosting plan this is the single
  secret slot). Team UUID can go into the same variable: `PRO_PLAN_ID=<pro-uuid>,<team-uuid>` or in
  `TEAM_PLAN_ID`.
- Revenue math at 80% share, $50 PayPal payout minimum: 7 PRO subscribers ≈ $50.4 gross → $40.3 net
  (still below payout); 9 subscribers → $64.8 net → first PayPal payout.
- Payout method: PayPal `deathyo3@gmail.com` (Korea → manual payout by MCPize; PayPal may charge a fee).

## 5. Claude directory — MCP connector submission (free listing, no settlement)

Open `https://claude.ai/directory/manage` → **Submit new** → **MCP connector**.

- **Name**: KR·JP Payroll & Tax Engine
- **Server URL**: the MCPize gateway URL from the listing (ends in `/mcp`) — paste after deployment
- **Authentication**: none (no credentials requested)
- **Transport**: Streamable HTTP
- **Icon**: `assets/icon-512.png`
- **Short description**: `Deterministic Korea & Japan payroll and tax calculators: net pay, severance, freelancer withholding, gift/inheritance tax, housing CGT, furusato nozei, and a Korea-vs-Japan offer comparison. 2027 rates, sources included.`
- **Long description**: reuse the MCPize long description (§3)
- **Privacy policy URL**: `https://github.com/neminiss/kr-jp-payroll-tax-mcp/blob/main/PRIVACY.md`
- **Support / contact**: `deathyo3@gmail.com`
- **Example prompts**: §3 list
- **Eligibility**: submit from a claude.ai account on a **paid plan** (Pro/Max/Ultra/Team/Enterprise);
  Free accounts cannot submit. Review is automatic policy scan → default Community connector.
- No GitHub repo is needed for a connector-only listing (the repo is still needed for MCPize/GitHub).

## 6. ChatGPT / OpenAI directory (optional, later)

See `launch/chatgpt/` for the draft package metadata (`plugin.json`, `mcp.json`), the 5 positive +
3 negative test cases, the walkthrough-video script and release notes.

**Prerequisite found on the live docs (2027-01-01)**: public remote MCP submissions must pass
**domain verification** by serving a challenge token at
`https://<challenge-base-host>/.well-known/openai-apps-challenge`, where the challenge base must be
an HTTPS origin on the **MCP hostname or an eligible parent domain**. A MCPize-hosted `*.mcpize.run`
URL is not a domain we control, so ChatGPT directory submission needs either:
(a) MCPize support confirming/providing the `/.well-known` challenge file, or
(b) a self-hosted deployment of this same image on a domain we control (Dockerfile is included; a
free Cloud Run / Fly / Render instance + domain would do), then upload the ZIP with `auth.type: "none"`.
Directory monetization remains "shared in the future" per OpenAI docs — treat ChatGPT as a free
storefront only, never as the payment path.

## 7. One-time steps for the user (shortest path, ~15–20 minutes)

1. **GitHub (2 min)** — create a new **public** repo `kr-jp-payroll-tax-mcp` (no README/license) at
   https://github.com/new, then in the prepared folder `work/mcp-server-mvp/`:
   ```bash
   git remote add origin https://github.com/neminiss/kr-jp-payroll-tax-mcp.git
   git push -u origin main
   ```
   (The commit is already made locally; this session's GitHub token is invalid, so the push is the
   user's step. A browser sign-in or PAT with `repo` scope is enough.)
2. **MCPize (5–8 min)** — https://mcpize.com → sign up (email verification) → developer dashboard →
   connect the GitHub repo `neminiss/kr-jp-payroll-tax-mcp` (or, on the PC with Node 22.12+:
   `npm i -g mcpize && mcpize login && cd kr-jp-payroll-tax-mcp && mcpize deploy --skip-wizard`) →
   upload `assets/icon-512.png` → paste the §3 description/tags/prompts → **Grow → Monetize**:
   create Free ($0, 100 calls) and PRO ($9/mo, 2,000 calls) plans → copy the PRO plan UUID →
   **Settings → Environment**: `PRO_PLAN_ID=<uuid>` → check `https://<server>.mcpize.run/health`
   returns `{"status":"healthy",...}` → `mcpize publish --show && mcpize publish` (or set visibility
   Public in the dashboard).
3. **Payout (2 min)** — MCPize → Payouts → PayPal → `deathyo3@gmail.com`.
4. **Claude directory (2 min, paid Claude plan required)** — §5, paste the deployed gateway URL.
5. **ChatGPT directory (later)** — §6 prerequisites first (domain verification), then upload
   `launch/chatgpt/` package and record the walkthrough video.

## 8. After launch — week-1 KPIs and next moves

| Metric | Target (week 1) | Where |
|---|---|---|
| Listing live + Claude connector submitted | yes | MCPize / claude.ai directory portal |
| Listing views / tool calls (free) | any > 0 (baseline) | MCPize dashboard |
| PRO subscribers / first paid call | 0–1 | MCPize Grow → Monetize |
| Server errors | < 1% of calls | MCPize logs (Free plan: 7 days) |

Next improvements (in order, only if there is traffic): (1) add a `kr_retirement_pension` /
`jp_severance` tool if asked; (2) publish a small free Claude plugin bundle (public repo + skills)
that points at the connector; (3) January update review — re-verify KR rates and the JP 令和9年
changes (2027 tax reform is scheduled to pass in March 2027) before they bite; (4) consider the
Team plan and x402 per-call for the comparison tool.

## 9. Risks & notes

- **Not tax advice**: every response carries a disclaimer; the tools are estimates. Do not position
  them as filing-grade output.
- **Rate drift**: KR changes each January (NP +0.25%p per year until 2033; NP base range each July),
  JP health rates each March payroll and the 2027 reform (年収の壁 178万円 maintained; 就業者負担軽減
  支援金 from autumn 2027) may change income-tax rules. Review `sources.py` + `rates` every January
  and after March 2027; regenerate golden vectors if the hub calculators change.
- **Free incumbents** (kkuldogu, OIYO, jp-payroll-mcp) will stay free; our wedge is the cross-border
  comparison, English-first docs, sources in every response, and the 2027 changes being live.
- **Plan gating is per-tool, inside the server** — keep `PRO_PLAN_ID` set on MCPize at all times,
  otherwise every tool is open (open mode is intentional for local/stdio use and tests).
- **MCPize Free hosting**: 1 server, 1 secret, 20 compute hours/mo, 250K requests/mo, 7-day logs —
  enough for the launch; upgrade to Starter ($9) if logs beyond 7 days or more secrets are needed.
