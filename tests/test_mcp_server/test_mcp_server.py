"""The MCP server: tool functions on a fixture project, and one real stdio round trip."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
from mcp import Client, StdioServerParameters

from mcp_server import tools

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    cache = {
        "settings": {"plugin_id": "Default"},
        "problems": {"0": [[1, 0, ["DEFAULT_SHORT_LINE", "DEFAULT_BAD_SPACING"]], [2, 0, ["DEFAULT_SHORT_LINE"]]],
                     "3": [[0, 1, ["DEFAULT_TAG_WARNING"]]]},
    }
    (tmp_path / "issues_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    return tmp_path / "project.uiproj"


def test_issue_summary_counts_and_filters(project):
    summary = tools.issue_summary(str(project))
    assert summary["source"] == "cached"
    assert summary["total"] == 4
    assert summary["by_problem"]["DEFAULT_SHORT_LINE"] == 2
    assert summary["by_block"] == {"0": 3, "3": 1}
    only_block = tools.issue_summary(str(project), block=3)
    assert only_block["items"] == [{"block": 3, "string": 0, "subline": 1, "problem": "DEFAULT_TAG_WARNING"}]
    assert tools.issue_summary(str(project), limit=1)["truncated"] is True


def test_issue_summary_without_cache(tmp_path):
    assert tools.issue_summary(str(tmp_path / "project.uiproj"))["source"] == "none"


def test_scan_string_reports_tag_mismatch():
    result = tools.scan_string("default_plugin", "Привіт", source_text="Hi {x}")
    assert [p["id"] for p in result["problems"]] == ["DEFAULT_TAG_WARNING"]
    assert result["width_checked"] is False


def test_issue_rules_lists_definitions():
    assert "DEFAULT_TAG_WARNING" in tools.issue_rules("default_plugin")


def test_stdio_round_trip(project):
    async def run():
        # A headless server must name its data folder; the client passes only a default environment to the child.
        home = project.parent / "home"
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "mcp_server"], cwd=ROOT, env={"PICORIPI_HOME": str(home)}
        )
        async with Client(params) as client:
            names = {tool.name for tool in (await client.list_tools()).tools}
            result = await client.call_tool("list_issues", {"project": str(project)})
            return names, result.structured_content

    names, content = asyncio.run(run())
    assert names == {"list_projects", "get_issue_rules", "list_issues", "check_fit", "scan_string", "get_string_context",
                     "ask_ai", "translate_strings", "write_translations", "reflow_translations", "list_fonts",
                     "export_font", "import_font"}
    assert content["result"]["total"] == 4 and content["result"]["source"] == "cached"


def test_string_context_without_database(project):
    (project.parent / ".picoripi_session.json").write_text(json.dumps({"edited_file_data": [["a", "b"]]}), encoding="utf-8")
    result = tools.string_context(str(project), 0, 1)
    assert result["mempalace"] == "none" and result["structure"] == [] and result["speaker_name"] is None
    assert result["neighbours"] == [] and result["translation"] == "b"
    assert not (project.parent / "mempalace_local.db").exists()
    assert tools.string_context(str(project), 5, 5)["translation"] is None


def test_font_export_and_import_write_only_the_translation(tmp_path):
    from PIL import Image
    source, translation = tmp_path / "source", tmp_path / "translation"
    (source / "gfx").mkdir(parents=True)
    (source / "gfx" / "ua_bg3.bin").write_bytes(bytes(768))
    project = tmp_path / "project.uiproj"
    project.write_text(json.dumps({"plugin_name": "super_metroid", "metadata": {
        "source_path": str(source), "translation_path": str(translation), "is_directory_mode": True}}), encoding="utf-8")
    label = "Message boxes: Ukrainian letters and apostrophe (8x8)"
    assert label in [font["label"] for font in tools.list_fonts(str(project))]

    exported = tools.export_font(str(project), label, str(tmp_path / "out"))
    assert exported["cell"] == [8, 8] and exported["cells"]["Б"] == {"sheet": 0, "x": 8, "y": 0}
    assert tools.import_font(str(project), label, str(tmp_path / "out"))["changed"] is False

    sheet = Image.open(exported["sheets"][0])
    sheet.putpixel((9, 1), (255, 255, 255, 255))
    sheet.save(exported["sheets"][0])
    assert tools.import_font(str(project), label, str(tmp_path / "out"))["changed"] is True
    assert (translation / "gfx" / "ua_bg3.bin").read_bytes() != bytes(768)
    assert (source / "gfx" / "ua_bg3.bin").read_bytes() == bytes(768)
