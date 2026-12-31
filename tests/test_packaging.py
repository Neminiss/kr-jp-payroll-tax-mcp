"""Packaging and launch-manifest consistency checks (no network, no server)."""

from __future__ import annotations

import re
from pathlib import Path

from krjp_payroll_mcp import __version__
from krjp_payroll_mcp.access import FREE_TOOLS, PRO_TOOLS

ROOT = Path(__file__).resolve().parents[1]


def test_mcpize_manifest_matches_official_template():
    text = (ROOT / "mcpize.yaml").read_text(encoding="utf-8")
    assert "version: 1" in text
    assert "runtime: python" in text
    assert "entry: src/krjp_payroll_mcp/server.py" in text
    assert "install: uv sync --frozen --no-dev" in text
    assert "type: http" in text
    assert "command: .venv/bin/python -m krjp_payroll_mcp.server" in text
    assert (ROOT / "src" / "krjp_payroll_mcp" / "server.py").exists()
    assert (ROOT / "uv.lock").exists()


def test_versions_agree():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{__version__}"' in pyproject
    assert "fastmcp" in pyproject


def test_required_launch_files_exist():
    for name in (
        "README.md",
        "LAUNCH_KIT.md",
        "PLATFORM_REQUIREMENTS.md",
        "PRIVACY.md",
        "LICENSE",
        "Dockerfile",
        "requirements.txt",
        "uv.lock",
        ".env.example",
        "mcpize.yaml",
        "assets/icon-512.png",
        "assets/screenshot-offer.png",
        "assets/screenshot-freelancer.png",
        "launch/chatgpt/plugin.json",
        "launch/chatgpt/mcp.json",
        "launch/chatgpt/walkthrough-script.md",
        "launch/claude-connector.md",
        "tests/golden_vectors.json",
    ):
        path = ROOT / name
        assert path.exists() and path.stat().st_size > 0, name


def test_icon_is_512_png():
    data = (ROOT / "assets" / "icon-512.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    assert (width, height) == (512, 512)


def test_readme_documents_every_tool():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in FREE_TOOLS + PRO_TOOLS:
        assert f"`{name}`" in readme, name
    assert (ROOT / "README.md").read_text(encoding="utf-8").count("`") > 20


def test_chatgpt_draft_has_required_review_material():
    import json

    plugin = json.loads((ROOT / "launch" / "chatgpt" / "plugin.json").read_text(encoding="utf-8"))
    assert len(plugin["review"]["positiveTestCases"]) == 5
    assert len(plugin["review"]["negativeTestCases"]) == 3
    for case in plugin["review"]["positiveTestCases"]:
        for key in ("scenario", "userPrompt", "expectedTools", "expectedResult"):
            assert case[key], key
    for case in plugin["review"]["negativeTestCases"]:
        for key in ("scenario", "userPrompt", "why", "expectedBehavior"):
            assert case[key], key
    mcp = json.loads((ROOT / "launch" / "chatgpt" / "mcp.json").read_text(encoding="utf-8"))
    server = mcp["mcpServers"]["kr-jp-payroll-tax"]
    assert server["extensions"]["com.openai"]["auth"]["type"] == "none"


def test_privacy_policy_has_contact_and_no_data_statement():
    text = (ROOT / "PRIVACY.md").read_text(encoding="utf-8")
    assert "deathyo3@gmail.com" in text
    assert "does not store" in text or "keeps no user data" in text
    assert re.search(r"Last updated: 2027-01-01", text)


def test_market_copy_has_no_stale_claims():
    launch = (ROOT / "LAUNCH_KIT.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    manifest = (ROOT / "mcpize.yaml").read_text(encoding="utf-8")
    for text in (launch, readme, manifest):
        assert "no API key is needed" not in text
        assert "2027 ready" not in text
    # auth wording: MCPize key/OAuth required, no third-party tax API key
    assert "no third-party tax or" in launch and "MCPize account/API key" in launch
    # country-specific basis years, not a blanket "2027 rates"
    assert "Korea 2027" in launch and "令和8年 (2026)" in launch
    assert "Korea 2027 rates" in manifest and "令和8年 (2026) rates" in manifest
    # overage and [PRO] marking disclosed
    assert "$0.01 per call" in launch and "[PRO] tools (6" in launch
    assert "0.36%" in launch  # 子ども・子育て拠出金
    # current test count (audit P2-8: docs said 45)
    assert "45 tests" not in readme and "45 unit" not in readme
    assert "88 tests" in readme


def test_dockerfile_pins_base_images():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "uv:latest" not in text and "python:3.13-slim\n" not in text
    assert "FROM python:3.13-slim@sha256:" in text
    assert "ghcr.io/astral-sh/uv@sha256:" in text
    # hosted image runs with LOG_LEVEL=WARNING so tool arguments are not logged at INFO
    assert "ENV LOG_LEVEL=WARNING" in text


def test_privacy_policy_korean_transfer_notice_and_repo_case():
    text = (ROOT / "PRIVACY.md").read_text(encoding="utf-8")
    assert "국외 이전" in text and "이전받는 자" in text and "보유 기간" in text
    assert "Supabase" in text and "Cloud Run" in text
    assert "github.com/Neminiss/kr-jp-payroll-tax-mcp" in text
    assert "github.com/neminiss" not in text
    # error responses: disclaimer note documented (tool errors carry their own message)
    assert "not tax" in text.lower() or "not tax," in text


def test_golden_vectors_document_statutory_fixes():
    import json

    vectors = json.loads((ROOT / "tests" / "golden_vectors.json").read_text(encoding="utf-8"))
    fixed = [v for v in vectors if v.get("statutory_fixed")]
    tools = {v["tool"] for v in fixed}
    # the 2027-01-01 audit fixes that changed hub-JS outputs are locked as statutory vectors
    assert {"kr_net_pay", "kr_gift_tax", "kr_inheritance_tax", "jp_take_home"} <= tools
    for v in fixed:
        assert v.get("statutory_diff_fields") and v.get("statutory_note")
