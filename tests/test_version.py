"""The version the service reports is the version that was released."""

import re
from pathlib import Path

import llmgw


def test_reported_version_matches_the_project_file():
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert llmgw.__version__ == re.search(r'^version = "([^"]+)"', text, re.M).group(1)
