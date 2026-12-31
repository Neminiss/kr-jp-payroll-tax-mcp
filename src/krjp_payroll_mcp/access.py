"""Plan gating for PRO tools on MCPize.

Security model
--------------
* **Hosted (MCPize gateway / Cloud Run).** The gateway authenticates the caller and
  forwards ``X-MCPize-Plan-ID`` (UUID of the plan linked to the caller's subscription on
  this server) and ``X-MCPize-User-ID``.  A PRO tool is allowed only when *both* headers
  are present, the plan ID matches ``PRO_PLAN_ID`` / ``TEAM_PLAN_ID`` (comma-separated
  lists accepted), and the server is not running in hosted mode without plan IDs.
  This follows MCPize's official example (``user_id and plan_id and plan_id == env``).
  Measured 2027-01-01: the gateway does not forward caller-supplied ``X-MCPize-*``
  headers (a forged PRO plan UUID with a valid Bearer token was refused).
* **Fail-closed.** If neither ``PRO_PLAN_ID`` nor ``TEAM_PLAN_ID`` is configured, PRO
  tools are refused and an ERROR is logged - a missing secret can never silently make
  every paid tool free.  This also applies to the Cloud Run hosted runtime
  (``K_SERVICE`` set).
* **Explicit local open mode.** Local runs, stdio clients and unit tests opt in with
  ``ALLOW_OPEN_MODE=1`` (alias ``MCP_OPEN_MODE=1``).  The flag is ignored whenever the
  server runs hosted (``K_SERVICE`` set) or whenever plan IDs are configured, so it cannot
  weaken production gating.
"""

from __future__ import annotations

import hmac
import logging
import os
from collections.abc import Mapping

from fastmcp.exceptions import ToolError

logger = logging.getLogger("krjp_payroll_mcp.access")

PRO_ENV_VARS = ("PRO_PLAN_ID", "TEAM_PLAN_ID")
OPEN_ENV_VARS = ("ALLOW_OPEN_MODE", "MCP_OPEN_MODE")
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


def _env(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def is_hosted(env: Mapping[str, str] | None = None) -> bool:
    """True when running on the MCPize / Cloud Run hosting platform."""
    return bool(_env(env).get("K_SERVICE"))


def open_mode(env: Mapping[str, str] | None = None) -> bool:
    """Explicit local opt-in (never honoured on the hosted platform)."""
    source = _env(env)
    if is_hosted(source):
        return False
    return any(_truthy(source.get(key)) for key in OPEN_ENV_VARS)


def configured_pro_plan_ids(env: Mapping[str, str] | None = None) -> set[str]:
    source = _env(env)
    ids: set[str] = set()
    for key in PRO_ENV_VARS:
        raw = source.get(key) or ""
        for part in raw.split(","):
            value = part.strip().lower()
            if value:
                ids.add(value)
    return ids


def _header(headers: Mapping[str, str], name: str) -> str | None:
    for key, value in headers.items():
        if str(key).lower() == name:
            return (value or "").strip()
    return None


def has_pro_access(headers: Mapping[str, str] | None, env: Mapping[str, str] | None = None) -> bool:
    """True only when the caller carries a configured PRO plan ID.

    Fails closed when no plan ID is configured, unless the explicit local open
    mode flag is set.  Requires both ``X-MCPize-Plan-ID`` and ``X-MCPize-User-ID``.
    """
    source = _env(env)
    plan_ids = configured_pro_plan_ids(source)
    if not plan_ids:
        if open_mode(source):
            return True
        logger.error(
            "PRO gating is fail-closed: PRO_PLAN_ID/TEAM_PLAN_ID is not configured%s. "
            "PRO tools will be refused until the secret is set.",
            " (hosted runtime)" if is_hosted(source) else "",
        )
        return False
    if not headers:
        return False
    plan_id = _header(headers, "x-mcpize-plan-id")
    user_id = _header(headers, "x-mcpize-user-id")
    if not plan_id or not user_id:
        return False
    candidate = plan_id.lower()
    matched = False
    for configured in plan_ids:
        if hmac.compare_digest(candidate, configured):
            matched = True
    return matched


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
    logger.warning("PRO tool refused: %s", tool_name)
    raise ToolError(
        f"'{tool_name}' is a PRO tool of the KR·JP Payroll & Tax Engine. "
        "The current MCPize subscription is not on a PRO plan. "
        f"Upgrade at {upgrade_url()} and reconnect. "
        f"Free tools available on every plan: {', '.join(FREE_TOOLS)}. "
        "All estimates are general information, not tax or legal advice."
    )
