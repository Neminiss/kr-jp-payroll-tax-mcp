# Platform requirements — checked on the live pages (2027-01-01 KST)

Everything below was read from the provider's own documentation on 2027-01-01. No account was
created, no payment was made, and no OAuth consent was given during this check.

---

## 1. MCPize (paid listing + hosting + payouts)

Sources: `https://mcpize.com/docs/monetization`, `https://mcpize.com/case/mcpize-yaml`,
`https://mcpize.com/developers/build-mcp-server`, `https://mcpize.com/developers/publish-mcp-server`,
`https://mcpize.com/docs/request-headers`, `https://mcpize.com/pricing`,
`https://github.com/mcpize/templates/tree/main/python/default`

| Item | Verified requirement |
|---|---|
| Revenue share | Author keeps **80%**; platform 20% (default for servers monetized after 2026-06-10; earlier servers keep a 15% Founding rate). Covers Stripe processing, tax, hosting, marketplace promotion. |
| Billing models | (a) Monthly/yearly **subscriptions** (Stripe Checkout, API key, plan quotas); (b) **pay-per-call x402** in USDC on Base to your own wallet (optional, mainnet after base-sepolia test). Both can be used on one server. |
| Payouts | Balance paid out from **$50**, no fixed payout day. **Stripe** bank transfer is only for US/CA/UK/CH/NO/EU. Other countries (incl. Korea) choose **PayPal**: enter the PayPal email, MCPize reviews and sends manually; PayPal may charge its own fees. x402 settles on-chain to the wallet, not through payouts. |
| Developer account | Free; email verification; **no cost to publish**. |
| Hosting plans | Free **$0** (1 hosted server, 1 vCPU / 512 MB, 20 compute hours/mo, 250K requests/mo, **1 secret per server**, up to 3 servers in the marketplace, 7-day logs); Starter $9/mo; Pro $29/mo; Team $79/mo; Scale $179/mo. Free hosting is enough for this MVP. |
| Runtime | Python 3.11/3.12 or Node 18/20; **Streamable HTTP** (default), SSE or stdio (bridged). |
| Build | `mcpize.yaml` v1: `runtime: python`, `entry`, `build.install`, `startCommand.type: http`, `startCommand.command`. Official Python template uses **FastMCP ≥4.2.10,<5**, `uv sync --frozen --no-dev`, `.venv/bin/python -m <pkg>.server`, serves `/mcp` with `stateless_http=True, json_response=True`, port from `PORT`. This repo matches that template exactly (`mcpize.yaml`, `uv.lock`). |
| CLI | `npm install -g mcpize` (needs **Node.js 22.12+ / npm**). Commands: `mcpize init my-server --template python`, `mcpize doctor --manifest`, `mcpize dev`, `mcpize login`, `mcpize deploy --skip-wizard`, `mcpize publish --show`, `mcpize publish`, `mcpize status`, `mcpize rollback`. Deploy usually < 3 min. Publishing = set visibility to public in the dashboard (or `mcpize publish`). |
| Listing content | Server name/description, auto-generated API docs from tool schemas, pricing tiers and usage limits, README.md content, example prompts. Assets: **icon 512×512 PNG**, screenshots. Quality review looks for **one clear job**, real value beyond the model alone, no near-copies. |
| Plan gating | Gateway adds `X-MCPize-Plan-ID` (UUID of the caller's plan on *this* server) and `X-MCPize-User-ID`. Copy the PRO plan UUID from dashboard → Grow → Monetize → Public/Private Plans → **Copy plan ID**; store it as a server env var (e.g. `PRO_PLAN_ID`); compare inside the tool (require both headers, fail-closed when no plan ID is configured; local open mode = `ALLOW_OPEN_MODE=1`). Free plans can also carry a plan ID — a missing ID does not itself mean "free". Hosted containers are reached only through the gateway (Cloud Run IAM), so headers cannot be forged (measured 2027-01-01: a forged PRO plan UUID with a valid Bearer token was stripped/refused). |
| Secrets | Publisher secrets set in the dashboard. Free hosting allows 1 secret → use one env var (`PRO_PLAN_ID`, comma-separated if several plan IDs). |

**Gap found in this environment**: Node.js/npm are not installed in the working sandbox, so
`mcpize deploy` cannot be executed here. It must run on the user's PC (or the server can be imported
from GitHub in the dashboards if offered).

---

## 2. Claude directory (Anthropic)

Source: `https://claude.com/docs/directory/publish`, `https://code.claude.com/docs/en/plugins/publish`

| Item | Verified requirement |
|---|---|
| Two submission kinds | **Plugin bundle** (GitHub repo, must be **public** before listing goes live) and **MCP connector** (the remote server URL, **no repository required**). |
| Remote MCP server | Submit the server **as an MCP connector**; if also shipping a plugin bundle that points at it, submit both (the connector gives its own listing, dashboard and usage by tool). Desktop-extension (MCPB) local servers are no longer accepted in the directory. |
| Who can submit | From a **claude.ai account on a paid plan: Pro, Max, Ultra, Team or Enterprise** (Free accounts cannot submit). On Team/Enterprise an Owner submits. |
| Where | Developer portal `https://claude.ai/directory/manage` → **Submit new** → choose Plugin bundle or MCP connector → checklist → submit. |
| Review | Plugin bundles: automated validation + security scan on every version. MCP connectors: automatic policy-compliance scan, **default approved as a Community connector**; Anthropic may escalate to Verified review (reviewer tests each tool). Review time not fixed. Subject to Anthropic Software Directory Terms and Policy. |
| Money | **No payment or settlement in the directory** — listing is free; paid access is handled outside (MCPize). |
| For us | Our connector needs **no authentication** (no user credentials), so submitting it as an MCP connector needs only the deployed URL. If a plugin bundle is added later, the repo must be public (MIT license is already in place). |

---

## 3. ChatGPT apps / plugins directory (OpenAI)

Sources: `https://developers.openai.com/plugins/deploy/submission`,
`https://developers.openai.com/plugins/plugin-guidelines`, `https://developers.openai.com/plugins/deploy/app-review`
(and the 2027-01-01 market research file §3-1(4) for directory size/monetization status).

| Item | Verified requirement |
|---|---|
| Who can submit | Organization owners (others need **Apps Management Write**). **Individual or business verification** in the OpenAI Platform organization settings is enforced — publishing under an unverified name is rejected. |
| Package | Upload a **ZIP** ("Upload new or existing plugin"); an MCP server must be included in the **initial ZIP** (can't add an MCP server to an existing skills-only plugin later). |
| MCP server | Must be on a **public production domain** (not localhost/tunnel). In the portal: MCPs → Connect → **domain verification challenge** → connect → **automated tool scan** → resolve findings. |
| Auth | `extensions["com.openai"].auth.type` = `none` \| `mixed` \| `oauth`. **Public remote MCP submissions don't support API keys, fixed bearer tokens, or non-empty server headers**; OAuth endpoints must be HTTPS. → Our keyless tools fit `auth.type: "none"`. |
| Review material | Reviewer credentials if sign-in is required (dedicated test account, no MFA/email/SMS/magic-link, sample data) — not needed for us; **5 positive test cases** (scenario, user prompt, expected tools, expected result); **3 negative test cases** (prompt where the plugin should not act, why, expected refusal/clarification/safe fallback); **a video walkthrough** (accessible URL); release notes. |
| Guidelines | Names: no "MCP", "MCP Server" or "Plugin" appended to a company/product name; descriptions must not mention pricing/subscriptions/free trials or compare with competitors; select an accurate category; errors handled with clear messages; tools behave as described, no hidden side effects, safe to retry; **privacy policy required** (categories of personal data, purposes, recipients, retention). |
| Money | Research as of 2026-12-28: **"Monetization: details will be shared in the future"** — no developer revenue share yet → free storefront only; paid access stays on MCPize. |

**Gaps**: domain verification can only be done after the MCPize deployment gives us a public URL;
the walkthrough video and the 5+3 test cases are drafted in `LAUNCH_KIT.md` and can be recorded
from the deployed URL.

---

## 4. What still needs the user (cannot be done from this sandbox)

1. **GitHub**: create the public repository `kr-jp-payroll-tax-mcp` and push the prepared local commit
   (the GitHub token in this session is invalid, so no repo was created or pushed).
2. **MCPize**: sign up/sign in → create server from the GitHub repo (or `mcpize deploy` on the PC with
   Node 22.12+) → set payout method (PayPal, `deathyo3@gmail.com`) → create plans (Free / PRO) →
   copy the PRO plan UUID into env `PRO_PLAN_ID` → publish.
3. **Claude directory**: requires a paid Claude plan on the user's claude.ai account to submit the
   MCP connector (URL only).
4. **OpenAI (optional)**: individual verification + ZIP upload + domain verification + walkthrough
   video after the URL is live.
