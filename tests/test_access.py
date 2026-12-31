"""Plan-gating logic tests (pure functions, no server needed).

Gating contract since 2027-01-01 (audit P0-5):
* configured PRO_PLAN_ID / TEAM_PLAN_ID + X-MCPize-Plan-ID match + X-MCPize-User-ID present -> allow
* no plan IDs configured -> fail-closed, unless ALLOW_OPEN_MODE/MCP_OPEN_MODE=1 locally
* the open-mode flag is ignored on the hosted runtime (K_SERVICE) and when plan IDs exist
"""

from __future__ import annotations

from krjp_payroll_mcp.access import (
    FREE_TOOLS,
    PRO_TOOLS,
    configured_pro_plan_ids,
    has_pro_access,
    open_mode,
)


def test_fail_closed_when_no_plan_configured():
    assert configured_pro_plan_ids({}) == set()
    assert has_pro_access({}, env={}) is False
    assert has_pro_access(None, env={}) is False
    # even a well-formed pair of caller headers proves nothing when no plan is configured
    assert has_pro_access(
        {"x-mcpize-plan-id": "2a0e-1111", "x-mcpize-user-id": "u1"}, env={}
    ) is False
    # blank strings do not enable gating
    assert has_pro_access({}, env={"PRO_PLAN_ID": "  ", "TEAM_PLAN_ID": ""}) is False


def test_explicit_local_open_mode():
    assert open_mode({"ALLOW_OPEN_MODE": "1"}) is True
    assert open_mode({"MCP_OPEN_MODE": "true"}) is True
    assert open_mode({"ALLOW_OPEN_MODE": "0"}) is False
    assert has_pro_access({}, env={"ALLOW_OPEN_MODE": "1"}) is True
    assert has_pro_access(None, env={"MCP_OPEN_MODE": "1"}) is True
    # hosted runtime never honours the local open flag
    assert open_mode({"ALLOW_OPEN_MODE": "1", "K_SERVICE": "kr-jp-payroll-tax"}) is False
    assert has_pro_access(
        {"x-mcpize-plan-id": "pro-1", "x-mcpize-user-id": "u1"},
        env={"ALLOW_OPEN_MODE": "1", "K_SERVICE": "svc"},
    ) is False
    # the open flag cannot bypass a configured plan
    assert has_pro_access({}, env={"ALLOW_OPEN_MODE": "1", "PRO_PLAN_ID": "pro-1"}) is False


def test_pro_plan_requires_plan_id_and_user_id():
    env = {"PRO_PLAN_ID": "2a0e-1111", "K_SERVICE": "svc"}
    # anonymous or free-plan callers (no plan header) are refused
    assert has_pro_access({}, env=env) is False
    assert has_pro_access({"x-mcpize-user-id": "u1"}, env=env) is False
    assert has_pro_access({"x-mcpize-plan-id": "free-plan"}, env=env) is False
    # a matching plan id alone is not enough: the official example checks user_id too
    assert has_pro_access({"x-mcpize-plan-id": "2a0e-1111"}, env=env) is False
    assert has_pro_access({"x-mcpize-plan-id": "2a0e-1111", "x-mcpize-user-id": "  "}, env=env) is False
    # matching PRO plan ID + user ID (case-insensitive header and value)
    assert has_pro_access(
        {"X-MCPize-Plan-ID": "2A0E-1111", "X-MCPize-User-ID": "u-1"}, env=env
    ) is True
    assert has_pro_access(
        {"x-mcpize-plan-id": " 2a0e-1111 ", "x-mcpize-user-id": "u-2"}, env=env
    ) is True


def test_team_plan_id_and_comma_separated_ids():
    env = {"PRO_PLAN_ID": "pro-1", "TEAM_PLAN_ID": "team-1"}
    assert has_pro_access({"x-mcpize-plan-id": "team-1", "x-mcpize-user-id": "u"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": "pro-1", "x-mcpize-user-id": "u"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": "other", "x-mcpize-user-id": "u"}, env=env) is False

    env2 = {"PRO_PLAN_ID": "pro-1, team-1 ,pro-2"}
    assert configured_pro_plan_ids(env2) == {"pro-1", "team-1", "pro-2"}
    assert has_pro_access({"x-mcpize-plan-id": "team-1", "x-mcpize-user-id": "u"}, env=env2) is True
    assert has_pro_access({"x-mcpize-plan-id": "free-1", "x-mcpize-user-id": "u"}, env=env2) is False


def test_tool_tiers_are_disjoint():
    assert not set(FREE_TOOLS) & set(PRO_TOOLS)
    assert len(FREE_TOOLS) == 5 and len(PRO_TOOLS) == 6
