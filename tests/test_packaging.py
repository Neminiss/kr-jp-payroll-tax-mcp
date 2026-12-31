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
