"""End-to-end MCP protocol tests.

1. In-memory client against the FastMCP instance: tool listing, every tool callable, envelopes,
   error handling.
2. Real HTTP server subprocess (Streamable HTTP at /mcp, like MCPize hosts it) with the
   X-MCPize-Plan-ID header gating PRO tools, plus the /health endpoint.
3. Real stdio subprocess (local clients such as Claude Desktop / Cursor).
"""

from __future__ import annotations

import asyncio
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport
from fastmcp.exceptions import ToolError

from krjp_payroll_mcp.server import mcp

ROOT = Path(__file__).resolve().parents[1]
SRC = str(ROOT / "src")

# In-process and stdio tests run in explicit local open mode (no PRO_PLAN_ID configured).
os.environ.setdefault("ALLOW_OPEN_MODE", "1")

ALL_TOOLS = {
    "kr_jp_statutory_rates",
    "kr_net_pay",
    "kr_social_insurance",
    "jp_take_home",
    "jp_furusato_limit",
    "kr_severance_pay",
    "kr_freelancer_tax",
    "kr_gift_tax",
    "kr_inheritance_tax",
    "kr_housing_capital_gains",
    "kr_jp_offer_comparison",
}

SAMPLE_CALLS: dict[str, dict] = {
    "kr_jp_statutory_rates": {},
    "kr_net_pay": {"annual_salary_krw": 60_000_000},
    "kr_social_insurance": {"monthly_gross_krw": 5_000_000},
    "jp_take_home": {"annual_salary_jpy": 6_000_000},
    "jp_furusato_limit": {"annual_salary_jpy": 6_000_000},
    "kr_severance_pay": {
        "hire_date": "2021-01-01",
        "last_working_date": "2026-12-31",
        "monthly_wage_krw": 4_000_000,
    },
    "kr_freelancer_tax": {"gross_income_krw": 60_000_000},
    "kr_gift_tax": {"gift_amount_krw": 300_000_000, "relation": "descendant"},
    "kr_inheritance_tax": {"estate_krw": 1_500_000_000, "children": 2, "has_spouse": True},
    "kr_housing_capital_gains": {
        "sale_price_krw": 2_000_000_000,
        "acquisition_price_krw": 800_000_000,
        "acquisition_date": "2015-06-01",
        "sale_date": "2027-06-01",
        "residence_years": 10,
    },
    "kr_jp_offer_comparison": {"kr_annual_salary_krw": 90_000_000, "jp_annual_salary_jpy": 8_000_000},
}


async def test_list_tools_and_prompts_in_memory():
    async with Client(mcp) as client:
        tools = await client.list_tools()
        names = {t.name for t in tools}
        assert names == ALL_TOOLS
        for t in tools:
            assert t.description and len(t.description) > 80, t.name
            assert t.input_schema.get("type") == "object"
            assert t.annotations is not None and t.annotations.read_only_hint is True
        # the free/pro split is discoverable from the descriptions and the instructions
        assert "PRO" in (mcp.instructions or "")
        prompts = await client.list_prompts()
        assert {p.name for p in prompts} == {
            "compare_korea_japan_offer",
            "korean_severance_check",
            "freelancer_withholding_2027",
        }


async def test_every_tool_returns_envelope():
    async with Client(mcp) as client:
        for name, args in SAMPLE_CALLS.items():
            result = await client.call_tool(name, args)
            data = result.data
            assert data["ok"] is True, name
            assert data["tool"] == name
            assert "basis_year" in data and data["basis_year"] is not None
            assert isinstance(data["sources"], list) and data["sources"], name
            assert "not tax" in data["disclaimer"]
            assert isinstance(data["result"], dict) and data["result"], name
            # structured content mirrors the data
            assert result.structured_content["ok"] is True


async def test_tool_outputs_have_integer_money():
    async with Client(mcp) as client:
        r = await client.call_tool("kr_net_pay", {"annual_salary_krw": 60_000_000})
        assert isinstance(r.data["result"]["monthly_net_pay_won"], int)
        r = await client.call_tool("jp_take_home", {"annual_salary_jpy": 6_000_000})
        assert isinstance(r.data["result"]["take_home_annual_jpy"], int)
        assert isinstance(r.data["result"]["take_home_monthly_jpy"], int)


async def test_statutory_rates_tool_filters_country():
    async with Client(mcp) as client:
        kr = (await client.call_tool("kr_jp_statutory_rates", {"country": "KR"})).data
        assert "KR" in kr["result"] and "JP" not in kr["result"]
        jp = (await client.call_tool("kr_jp_statutory_rates", {"country": "JP"})).data
        assert "JP" in jp["result"] and "KR" not in jp["result"]
        assert jp["result"]["JP"]["rates"]["koyo"] == 0.5
        assert jp["result"]["JP"]["rates"]["koyo_employer"] == 0.85
        assert jp["result"]["JP"]["health_insurance_by_prefecture_pct"]["東京都"] == 9.85
        assert kr["result"]["KR"]["business_income_withholding"]["2027"]["general"] == 0.022
        assert kr["result"]["KR"]["rates"]["2027"]["np"] == 0.05


async def test_core_errors_surface_as_tool_errors():
    async with Client(mcp) as client:
        with pytest.raises(ToolError) as err:
            await client.call_tool("kr_net_pay", {"annual_salary_krw": 60_000_000, "tax_year": 2024})
        assert "tax_year 2024" in str(err.value)

        with pytest.raises(ToolError) as err:
            await client.call_tool(
                "kr_severance_pay",
                {"hire_date": "2026-13-01", "last_working_date": "2026-12-31", "monthly_wage_krw": 1},
            )
        assert "YYYY-MM-DD" in str(err.value)

        with pytest.raises(ToolError) as err:
            await client.call_tool(
                "kr_freelancer_tax", {"gross_income_krw": 60_000_000, "job_code": "000000"}
            )
        assert "940909" in str(err.value)

        with pytest.raises(ToolError) as err:
            await client.call_tool("jp_take_home", {"annual_salary_jpy": 6_000_000, "prefecture": "Atlantis"})
        assert "prefecture" in str(err.value)


async def test_schema_validation_rejects_bad_input():
    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("kr_net_pay", {"annual_salary_krw": -5})
        with pytest.raises(ToolError):
            await client.call_tool("kr_gift_tax", {"gift_amount_krw": 1000, "relation": "friend"})
        with pytest.raises(ToolError):
            await client.call_tool("kr_net_pay", {})


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_health(port: int, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as resp:
                if resp.status == 200:
                    return
        except Exception as exc:  # server not up yet
            last_error = exc
            time.sleep(0.2)
    raise RuntimeError(f"server did not become healthy: {last_error}")


def _server_env(port: int, **extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC
    env["PORT"] = str(port)
    env["HOST"] = "127.0.0.1"
    env.pop("PRO_PLAN_ID", None)
    env.pop("TEAM_PLAN_ID", None)
    env.pop("ALLOW_OPEN_MODE", None)
    env.pop("MCP_OPEN_MODE", None)
    env.pop("K_SERVICE", None)
    env.update(extra)
    return env


async def test_http_streamable_server_and_plan_gating():
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "krjp_payroll_mcp.server"],
        cwd=str(ROOT),
        env=_server_env(port, PRO_PLAN_ID="pro-plan-abc", TEAM_PLAN_ID="team-plan-xyz"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        await asyncio.to_thread(_wait_health, port)

        async with httpx.AsyncClient() as http:
            health = await http.get(f"http://127.0.0.1:{port}/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"

        url = f"http://127.0.0.1:{port}/mcp"

        # anonymous caller: free tool works, PRO tool is refused
        async with Client(StreamableHttpTransport(url)) as client:
            tools = await client.list_tools()
            assert {t.name for t in tools} == ALL_TOOLS
            free = await client.call_tool("kr_net_pay", {"annual_salary_krw": 60_000_000})
            assert free.data["ok"] is True
            with pytest.raises(ToolError) as err:
                await client.call_tool("kr_gift_tax", {"gift_amount_krw": 300_000_000, "relation": "descendant"})
            assert "PRO" in str(err.value)
            assert "kr_gift_tax" in str(err.value)

        # free-plan subscriber: still refused on PRO tools
        async with Client(
            StreamableHttpTransport(url, headers={"X-MCPize-Plan-ID": "free-plan-000", "X-MCPize-User-ID": "u-1"})
        ) as client:
            with pytest.raises(ToolError):
                await client.call_tool("kr_housing_capital_gains", SAMPLE_CALLS["kr_housing_capital_gains"])

        # PRO subscriber: every PRO tool works
        async with Client(
            StreamableHttpTransport(url, headers={"X-MCPize-Plan-ID": "pro-plan-abc", "X-MCPize-User-ID": "u-2"})
        ) as client:
            for name in (
                "kr_severance_pay",
                "kr_freelancer_tax",
                "kr_gift_tax",
                "kr_inheritance_tax",
                "kr_housing_capital_gains",
                "kr_jp_offer_comparison",
            ):
                res = await client.call_tool(name, SAMPLE_CALLS[name])
                assert res.data["ok"] is True, name

        # TEAM plan id + user id is accepted too
        async with Client(
            StreamableHttpTransport(
                url, headers={"X-MCPize-Plan-ID": "team-plan-xyz", "X-MCPize-User-ID": "u-3"}
            )
        ) as client:
            res = await client.call_tool("kr_gift_tax", SAMPLE_CALLS["kr_gift_tax"])
            assert res.data["ok"] is True

        # plan id without user id is refused (official example checks both headers)
        async with Client(StreamableHttpTransport(url, headers={"X-MCPize-Plan-ID": "pro-plan-abc"})) as client:
            with pytest.raises(ToolError):
                await client.call_tool("kr_gift_tax", SAMPLE_CALLS["kr_gift_tax"])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


async def test_http_hosted_without_plan_ids_is_fail_closed():
    """K_SERVICE (hosted) without PRO_PLAN_ID must refuse PRO tools instead of failing open."""
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "krjp_payroll_mcp.server"],
        cwd=str(ROOT),
        env=_server_env(port, K_SERVICE="kr-jp-payroll-tax", ALLOW_OPEN_MODE="1"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        await asyncio.to_thread(_wait_health, port)
        url = f"http://127.0.0.1:{port}/mcp"
        async with Client(StreamableHttpTransport(url)) as client:
            free = await client.call_tool("kr_net_pay", {"annual_salary_krw": 60_000_000})
            assert free.data["ok"] is True
            with pytest.raises(ToolError) as err:
                await client.call_tool("kr_gift_tax", SAMPLE_CALLS["kr_gift_tax"])
            assert "PRO" in str(err.value)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


async def test_stdio_server_subprocess():
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC
    env.pop("PRO_PLAN_ID", None)
    env.pop("TEAM_PLAN_ID", None)
    env["ALLOW_OPEN_MODE"] = "1"
    env.pop("K_SERVICE", None)
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "krjp_payroll_mcp.server", "--stdio"],
        env=env,
        cwd=str(ROOT),
    )
    async with Client(transport) as client:
        tools = await client.list_tools()
        assert {t.name for t in tools} == ALL_TOOLS
        # without plan gating configured, PRO tools are open for local clients
        res = await client.call_tool("kr_freelancer_tax", {"gross_income_krw": 60_000_000, "payment_year": 2027})
        data = res.data
        assert data["ok"] is True
        assert data["result"]["withholding"]["total_won"] == 1_320_000


async def test_freelancer_basis_year_follows_payment_year():
    async with Client(mcp) as client:
        r26 = (await client.call_tool("kr_freelancer_tax", {"gross_income_krw": 60_000_000, "payment_year": 2026})).data
        r27 = (await client.call_tool("kr_freelancer_tax", {"gross_income_krw": 60_000_000, "payment_year": 2027})).data
        assert r26["basis_year"] == 2026 and r27["basis_year"] == 2027
        assert r27["result"]["expense_rate_basis_year"] == 2025
        assert r27["result"]["withholding"]["total_rate"] == pytest.approx(0.022)
        assert "2025년 귀속" in " ".join(r27["notes"])


async def test_pro_tool_descriptions_are_marked():
    from krjp_payroll_mcp.access import PRO_TOOLS

    async with Client(mcp) as client:
        tools = await client.list_tools()
        for t in tools:
            assert t.description.startswith("[PRO] ") == (t.name in PRO_TOOLS), t.name
        assert "South Korea (2027 rates)" in (mcp.instructions or "")
        assert "令和8年 / 2026 rates" in (mcp.instructions or "")


async def test_schema_bounds_for_new_inputs():
    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("jp_furusato_limit", {"annual_salary_jpy": 6_000_000, "donation_jpy": 10**320})
        with pytest.raises(ToolError):
            await client.call_tool("kr_freelancer_tax", {"gross_income_krw": 60_000_000, "payment_year": 1990})
        with pytest.raises(ToolError):
            await client.call_tool("kr_freelancer_tax", {"gross_income_krw": 60_000_000, "payment_year": 2099})
        with pytest.raises(ToolError):
            await client.call_tool(
                "kr_jp_offer_comparison",
                {"kr_annual_salary_krw": 90_000_000, "jp_annual_salary_jpy": 8_000_000, "jpy_krw_per_100": 0},
            )
        with pytest.raises(ToolError):
            await client.call_tool("jp_take_home", {"annual_salary_jpy": 6_000_000, "prefecture": "x" * 100})
        with pytest.raises(ToolError):
            await client.call_tool("jp_take_home", {"annual_salary_jpy": 6_000_000, "prefecture": "京"})


async def test_new_inputs_flow_through_the_tools():
    async with Client(mcp) as client:
        h = (await client.call_tool(
            "kr_housing_capital_gains",
            {
                "sale_price_krw": 1_000_000_000,
                "acquisition_price_krw": 600_000_000,
                "acquisition_date": "2025-11-01",
                "sale_date": "2027-11-02",
                "residence_years": 0,
                "houses_owned": 1,
                "adjusted_area": True,
                "acquired_in_adjusted_area": True,
            },
        )).data
        assert h["result"]["tax_exempt_one_house"] is False
        assert h["result"]["exemption_blocked_reason"] == "residence_under_2_years"
        assert h["basis_year"] == 2027
        assert any("Exemption denied" in n for n in h["notes"])

        i = (await client.call_tool(
            "kr_inheritance_tax",
            {"estate_krw": 2_000_000_000, "children": 2, "minor_children_ages": [5, 15]},
        )).data
        assert i["result"]["minor_deduction_won"] == 180_000_000

        c = (await client.call_tool(
            "kr_jp_offer_comparison",
            {"kr_annual_salary_krw": 90_000_000, "jp_annual_salary_jpy": 8_000_000, "jpy_krw_per_100": 950.5},
        )).data
        assert c["result"]["comparison"]["jpy_krw_per_100"] == 950.5
        assert 0.5 < c["result"]["kr"]["employee_net_rate"] < 1
