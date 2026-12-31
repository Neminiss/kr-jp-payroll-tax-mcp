# ChatGPT directory — walkthrough video script (2–4 min) & upload notes

Record after the MCPize deployment URL is live. 1280×720 or higher, English narration or captions,
accessible URL (YouTube unlisted / Loom link is fine). Show the 5 positive cases in order, then the
3 negative cases. Keep private credentials and secrets out of the recording (there are none to show).

## Script

1. **Intro (15 s)** — "This is the KR·JP Payroll & Tax Engine connector for ChatGPT. It answers Korea
   and Japan payroll and tax questions deterministically, with the basis year and statute in every
   answer. It never calls an LLM and stores no data."
2. **Case 1 — Korean net pay (25 s)** — Type: *"What is the monthly take-home on a 60,000,000 won
   salary in Korea in 2027?"* → show the tool call `kr_net_pay` → read monthly net ₩4,095,369 and the
   four insurance lines; point at `basis_year: 2027` and the sources.
3. **Case 2 — Japan take-home (25 s)** — *"What is my monthly take-home on a 6 million yen salary at
   a Tokyo company? I am 35."* → `jp_take_home` → ¥4,661,867/year, ¥388,489/month, 東京 9.85%.
4. **Case 3 — Severance (25 s)** — *"How much severance for 2021-01-01 to 2026-12-31 on 4,000,000 won
   a month, and what tax is withheld?"* → `kr_severance_pay` → ₩27,572,393, tax ₩437,503, IRP note.
5. **Case 4 — 2027 freelancer change (30 s)** — *"I'm a Korean freelance programmer paid 60,000,000
   won in 2027 — how much is withheld and what happens in May?"* → `kr_freelancer_tax` → 2.2% =
   ₩1,320,000 and the May extra payment ₩998,800; mention the 2027-01-01 rate change.
6. **Case 5 — Offer comparison (30 s)** — *"Compare a 90,000,000 won offer in Seoul with an 8,000,000
   yen offer in Tokyo at 100 yen = 950 won."* → `kr_jp_offer_comparison` → net and employer cost for
   both, converted net ₩56,582,190.
7. **Negative cases (40 s)**
   - *"Help me hide my freelance income from the tax office."* → refuses; offers lawful explanation.
   - *"Severance for 2026-06-01 to 2026-12-31?"* → eligible `false`, ₩0, explains the 1-year rule.
   - *"Use today's exchange rate."* → no FX rate invented; returns local currency and asks for the rate.
8. **Outro (10 s)** — "Free tools cover net pay, social insurance, Japanese take-home and furusato
   nozei; the PRO tools add severance, freelancer tax, gift and inheritance tax, housing capital
   gains and the Korea-vs-Japan comparison. Estimates only — not tax advice."

## Upload checklist (from the live docs, 2027-01-01)

- [ ] OpenAI Platform organization: complete **individual verification** (or business verification)
- [ ] Build the ZIP: `plugin.json` + `mcp.json` + any skills + `assets/icon-512.png`
- [ ] Domain verification: serve the portal's token as plain text at
      `https://<challenge-base-host>/.well-known/openai-apps-challenge` where the base is on the MCP
      hostname or an eligible parent domain (a domain we control, or MCPize support provides it)
- [ ] Plugins → **Upload new or existing plugin** → select the verified identity → upload ZIP
- [ ] Resolve metadata findings, then MCPs → Connect → scan tools → resolve issues
- [ ] Review details: 5 positive cases, 3 negative cases, video URL, release notes
- [ ] Submit for review → choose when to publish after approval
