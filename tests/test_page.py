"""Checks on the published page. Run in CI on every change."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "index.html"
TEXT = PAGE.read_text(encoding="utf-8")


def _script() -> str:
    return TEXT[TEXT.rindex("<script>") + len("<script>") : TEXT.rindex("</script>")]


def test_page_is_pure_ascii() -> None:
    """Non-ASCII literals have corrupted this file before; entities cannot."""
    assert not sorted({c for c in TEXT if ord(c) > 127})


def test_page_structure() -> None:
    for tag in ("<!DOCTYPE html>", "<html", "</html>", "<script", "</script>"):
        assert tag in TEXT
    assert TEXT.count("<script") == TEXT.count("</script>")


def test_script_parses() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    subprocess.run(
        [node, "-e", "new Function(require('fs').readFileSync(0, 'utf8'))"],
        input=_script(),
        text=True,
        check=True,
    )


def test_no_credentials_in_the_page() -> None:
    for pattern in (r"sk-[A-Za-z0-9-]{16,}", r"AKIA[0-9A-Z]{16}", r"ghp_[A-Za-z0-9]{20,}",
                    r"Bearer [A-Za-z0-9._-]{20,}"):
        assert not re.search(pattern, TEXT), pattern


def test_generated_regions_are_marked() -> None:
    """The nightly sync splices these regions; losing a marker would blank the catalog."""
    for region in ("STATS", "CATALOG"):
        assert TEXT.count(f"<!-- {region}:START -->") == 1
        assert TEXT.count(f"<!-- {region}:END -->") == 1


def test_splice_replaces_only_the_marked_region() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("splice_blocks", ROOT / "scripts" / "splice_blocks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    doc = "a\n<!-- CATALOG:START -->\nold\n  <!-- CATALOG:END -->\nb\n"
    out = mod.splice(doc, "CATALOG", "new")
    assert out.startswith("a\n") and out.endswith("b\n") and "new" in out and "old" not in out
    with pytest.raises(SystemExit):
        mod.splice("no markers", "CATALOG", "new")


def test_proof_rows_link_into_the_portfolio() -> None:
    links = re.findall(r'class="proof-row" href="([^"]+)"', TEXT)
    assert links and all(u.startswith("https://github.com/brianpelow/") for u in links)
