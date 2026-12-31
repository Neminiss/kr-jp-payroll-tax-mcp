# Privacy Policy — KR·JP Payroll & Tax Engine (MCP server)

Last updated: 2027-01-01

## Summary

The KR·JP Payroll & Tax Engine ("the Service") is a calculation-only MCP server. It does not
create accounts, does not set cookies, does not run analytics, and does not store the figures you
send it.

## What is processed

- **Tool inputs** (salary amounts, dates, number of dependents, etc.) are processed in memory to
  compute the response and are not written to disk or to a database by the Service. The tool call
  arguments are not logged by the Service (access logging is disabled, the hosted image sets
  `LOG_LEVEL=WARNING`, and the Service itself logs only tool names and error categories).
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
   configured PRO plan identifier (and checking that a caller identifier is present).
3. Maintain service reliability and security (aggregate error and usage monitoring).

## Recipients

- **MCPize** (https://mcpize.com, marketplace, gateway, billing and hosting) — as the platform
  through which the Service is delivered; its own privacy policy applies to account and billing
  data it holds.
- **Supabase / Cloud infrastructure used by MCPize** — the MCPize gateway and hosted container run
  on these providers (the gateway answers from a Supabase Edge Function, and the container is a
  private Cloud Run service). They process requests on MCPize's behalf as sub-processors.
- No other third parties. The Service makes **no outbound network calls** to any external API,
  sends no emails, and includes no advertising or tracking SDKs.

## Retention

The Service keeps no user data. Platform request logs are retained only for the period stated in
MCPize's hosting plan (7 days on the Free plan, longer on paid hosting plans) for debugging and
abuse prevention.

## International transfers (개인정보 국외 이전 고지 — 요약)

- **이전받는 자(수탁자)**: MCPize(미국)·Supabase(미국)·Google Cloud(Cloud Run 리전).
- **이전 국가**: 미국 등 해당 클라우드 사업자가 운영하는 리전. 정확한 리전은 MCPize가 배포 시
  선택하며, 현재 호스팅은 MCPize 관리형(해외 리전)입니다.
- **이전 항목**: 요청 헤더의 호출자 식별자(MCPize User-ID), 구독 플랜 식별자(Plan-ID), 요청 시각,
  툴 이름·호출 횟수, 호출 인자(계산에 쓰이는 급여·날짜·부양가족 수 등, 저장되지 않음).
- **이전 목적**: 인증·플랜 권한 확인·호출량 제한·장애 대응·이용 통계.
- **보유 기간**: 서비스 자체는 저장하지 않음. 플랫폼 요청 로그는 MCPize 호스팅 요금제 기준
  최대 7일(Free)~요금제별 기간 후 삭제.
- **거부 방법**: 서비스는 해외 플랫폼을 거치지 않으면 이용할 수 없습니다. 국외 이전을 원하지
  않으면 이용을 중단하고, 저장된 계정 정보에 대해서는 아래 연락처 또는 MCPize 계정 설정을
  이용하세요.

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
Repository: https://github.com/Neminiss/kr-jp-payroll-tax-mcp

## Disclaimer

All outputs are general information calculated from published statutory rates and are not tax,
legal, accounting, or payroll advice.
