"""Plan-gating logic tests (pure functions, no server needed)."""

from __future__ import annotations

from krjp_payroll_mcp.access import (
    FREE_TOOLS,
    PRO_TOOLS,
    configured_pro_plan_ids,
    has_pro_access,
)


def test_open_mode_when_no_plan_configured():
    assert configured_pro_plan_ids({}) == set()
    assert has_pro_access({}, env={}) is True
    assert has_pro_access(None, env={}) is True


def test_pro_plan_required_when_configured():
    env = {"PRO_PLAN_ID": "2a0e-1111"}
    # anonymous or free-plan callers (no plan header) are refused
    assert has_pro_access({}, env=env) is False
    assert has_pro_access({"x-mcpize-user-id": "u1"}, env=env) is False
    # free plan has its own plan ID that is not the PRO plan
    assert has_pro_access({"x-mcpize-plan-id": "free-plan"}, env=env) is False
    # matching PRO plan ID (case-insensitive header and value)
    assert has_pro_access({"X-MCPize-Plan-ID": "2A0E-1111"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": " 2a0e-1111 "}, env=env) is True


def test_team_plan_id_and_blank_env_values():
    env = {"PRO_PLAN_ID": "pro-1", "TEAM_PLAN_ID": "team-1"}
    assert has_pro_access({"x-mcpize-plan-id": "team-1"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": "pro-1"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": "other"}, env=env) is False
    # blank strings do not enable gating
    assert has_pro_access({}, env={"PRO_PLAN_ID": "  ", "TEAM_PLAN_ID": ""}) is True


def test_tool_tiers_are_disjoint():
    assert not set(FREE_TOOLS) & set(PRO_TOOLS)
    assert len(FREE_TOOLS) == 5 and len(PRO_TOOLS) == 6


def test_comma_separated_plan_ids_in_one_env_var():
    env = {"PRO_PLAN_ID": "pro-1, team-1 ,pro-2"}
    assert configured_pro_plan_ids(env) == {"pro-1", "team-1", "pro-2"}
    assert has_pro_access({"x-mcpize-plan-id": "team-1"}, env=env) is True
    assert has_pro_access({"x-mcpize-plan-id": "free-1"}, env=env) is False
