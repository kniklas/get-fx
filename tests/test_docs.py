from pathlib import Path

import pytest

import getfx


def test_minimum_python_version_in_docs(tmp_path, monkeypatch):
    build = pytest.importorskip("sphinx.cmd.build")
    monkeypatch.setattr(getfx, "__minPythonVersion__", "3.99")
    source = Path(__file__).resolve().parents[1] / "docs" / "source"

    assert build.main(["-q", "-b", "text", str(source), str(tmp_path)]) == 0
    for page in ("index.txt", "installation.txt"):
        text = (tmp_path / page).read_text(encoding="utf-8")
        assert "Python 3.99 or later" in " ".join(text.split())
