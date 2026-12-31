# Privacy Policy — KR·JP Payroll & Tax Engine (MCP server)

Last updated: 2027-01-01

## Summary

The KR·JP Payroll & Tax Engine ("the Service") is a calculation-only MCP server. It does not
create accounts, does not set cookies, does not run analytics, and does not store the figures you
send it.

## What is processed

- **Tool inputs** (salary amounts, dates, number of dependents, etc.) are processed in memory to
  compute the response and are not written to disk or to a database by the Service.
- **Request metadata** that the hosting platform (MCPize and its cloud provider) records to run
  and protect the Service — such as an anonymous caller identifier or subscription/plan identifier
  passed in request headers, timestamps, and tool-call counts — is used only for authentication,
  plan enforcement, abuse prevention, and aggregate usage statistics. The Service itself does not
  retain these identifiers after a request completes.
- **No sensitive identifiers are requested.** Do not send national ID numbers, bank account
  numbers, names, or other personal identifiers; the tools do not need them.

## Purposes of use

1. Compute and return the requested payroll or tax estimate.
2. Enforce free/PRO plan entitlements by comparing the plan identifier supplied by MCPize with the
   configured PRO plan identifier.
3. Maintain service reliability and security (aggregate error and usage monitoring).

## Recipients

- **MCPize** (marketplace, gateway, billing and hosting) — as the platform through which the
  Service is delivered; its own privacy policy applies to account and billing data it holds.
- No other third parties. The Service makes **no outbound network calls** to any external API,
  sends no emails, and includes no advertising or tracking SDKs.

## Retention

The Service keeps no user data. Platform request logs are retained only for the period stated in
MCPize's hosting plan (7 days on the Free plan, longer on paid hosting plans) for debugging and
abuse prevention.

## International transfers

Requests are handled by MCPize's cloud hosting in the region(s) it uses for the Service. Because
the Service stores no personal data, there is no separate transfer of stored data by the operator.

## Children

The Service is a developer/business tool and is not directed to children under 14.

## Your choices

Because the Service does not store personal data, there is nothing to access, correct, or delete
on the Service side. For data held by the MCPize platform (account, subscription, billing), use
MCPize's account settings or contact us below.

## Changes

Material changes will be reflected in this file and its "Last updated" date in the public
repository.

## Contact

Operator: 김성환 (individual developer, Republic of Korea)
Email: deathyo3@gmail.com
Repository: https://github.com/neminiss/kr-jp-payroll-tax-mcp

## Disclaimer

All outputs are general information calculated from published statutory rates and are not tax,
legal, accounting, or payroll advice.
