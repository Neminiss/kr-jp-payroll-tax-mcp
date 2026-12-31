# Claude directory — MCP connector submission sheet

Portal: https://claude.ai/directory/manage → **Submit new** → **MCP connector**
(verified against https://claude.com/docs/directory/publish on 2027-01-01).

## Preconditions

- [ ] claude.ai account on a **paid plan**: Pro, Max, Ultra, Team or Enterprise (Free accounts cannot submit;
      on Team/Enterprise an Owner must submit).
- [ ] The MCPize deployment is live and the gateway URL ends in `/mcp`.

## Fields

| Field | Value |
|---|---|
| Submission type | MCP connector |
| Name | KR·JP Payroll & Tax Engine |
| Server URL | `<MCPize gateway URL>` (from the listing page after deploy) |
| Transport | Streamable HTTP |
| Authentication | None (no credentials requested; no OAuth) |
| Icon | `assets/icon-512.png` |
| Short description | Deterministic Korea & Japan payroll and tax calculators: net pay, severance, freelancer withholding, gift/inheritance tax, housing CGT, furusato nozei, and a Korea-vs-Japan offer comparison. 2027 rates, sources included. |
| Long description | Copy from `LAUNCH_KIT.md` §3 (Long description) |
| Privacy policy URL | https://github.com/neminiss/kr-jp-payroll-tax-mcp/blob/main/PRIVACY.md |
| Support contact | deathyo3@gmail.com |
| Category / tags | Finance · tax, payroll, korea, japan, salary, severance, hr |
| Example prompts | The 6 prompts in `LAUNCH_KIT.md` §3 |

## Tool-level checklist (what the connector scan will see)

- [x] Every tool has a plain-language description saying what it does, the currency unit, and when to use it.
- [x] All tools are **read-only** (`readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`,
      `openWorldHint: false`) — no side effects, safe to retry, no network calls, no data stored.
- [x] Inputs are validated (ranges, enums) and invalid input returns an actionable error message.
- [x] No credentials, no personal data collected (see `PRIVACY.md`).
- [x] Results carry `basis_year`, `sources` and a "not tax advice" disclaimer; no guarantee claims.
- [x] Free tools work without any plan; PRO tools return a clear message pointing to the upgrade URL when
      the caller has no PRO plan (no silent failures).

## After submitting

- Automated policy scan → default approved as a **Community connector**; Anthropic may escalate to Verified
  review. Track the status in the portal.
- The directory has no payments — keep paid access on MCPize; the Claude listing is free discovery.
- Optional later: submit a small **plugin bundle** (public GitHub repo with skills that teach Claude when
  to use each tool and point at the same connector URL) to pair with the connector listing.
