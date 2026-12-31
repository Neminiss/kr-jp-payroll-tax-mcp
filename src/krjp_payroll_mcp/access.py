"""Plan gating for PRO tools on MCPize.

MCPize's gateway adds ``X-MCPize-Plan-ID`` (the UUID of the plan linked to the caller's
subscription on this server). Copy the PRO plan's ID into the server environment as
``PRO_PLAN_ID`` (and optionally ``TEAM_PLAN_ID`` for a team plan of the same tier).

Local runs, stdio clients and self-hosting without those variables configured stay
fully open, which is what the unit tests and Claude Desktop/Cursor use.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from fastmcp.exceptions import ToolError

PRO_ENV_VARS = ("PRO_PLAN_ID", "TEAM_PLAN_ID")
DEFAULT_UPGRADE_URL = "https://mcpize.com/mcp/kr-jp-payroll-tax"

FREE_TOOLS = (
    "kr_jp_statutory_rates",
    "kr_net_pay",
    "kr_social_insurance",
    "jp_take_home",
    "jp_furusato_limit",
)
PRO_TOOLS = (
    "kr_severance_pay",
    "kr_freelancer_tax",
    "kr_gift_tax",
    "kr_inheritance_tax",
    "kr_housing_capital_gains",
    "kr_jp_offer_comparison",
)


def configured_pro_plan_ids(env: Mapping[str, str] | None = None) -> set[str]:
    source = os.environ if env is None else env
    ids: set[str] = set()
    for key in PRO_ENV_VARS:
        raw = source.get(key) or ""
        for part in raw.split(","):
            value = part.strip().lower()
            if value:
                ids.add(value)
    return ids


def has_pro_access(headers: Mapping[str, str] | None, env: Mapping[str, str] | None = None) -> bool:
    """True when the caller carries a configured PRO plan ID (or gating is off)."""
    plan_ids = configured_pro_plan_ids(env)
    if not plan_ids:
        return True  # gating not configured: local / self-hosted open mode
    if not headers:
        return False
    plan_id = None
    for key, value in headers.items():
        if str(key).lower() == "x-mcpize-plan-id":
            plan_id = (value or "").strip().lower()
            break
    return bool(plan_id) and plan_id in plan_ids


def request_headers() -> dict[str, str]:
    """HTTP request headers when serving over HTTP; empty for stdio/local calls."""
    try:
        from fastmcp.server.dependencies import get_http_headers

        return dict(get_http_headers())
    except Exception:  # no request context (stdio / in-memory)
        return {}


def upgrade_url() -> str:
    return (os.environ.get("UPGRADE_URL") or DEFAULT_UPGRADE_URL).strip()


def require_pro(tool_name: str) -> None:
    if has_pro_access(request_headers()):
        return
    raise ToolError(
        f"'{tool_name}' is a PRO tool of the KR·JP Payroll & Tax Engine. "
        "The current MCPize subscription is not on a PRO plan. "
        f"Upgrade at {upgrade_url()} and reconnect. "
        f"Free tools available on every plan: {', '.join(FREE_TOOLS)}."
    )
