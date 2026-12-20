import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import build_site  # noqa: E402


@pytest.fixture
def site(tmp_path):
    out = tmp_path / "site"
    build_site.build(out)
    return out


@pytest.fixture
def data_copy(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data", d)
    shutil.copy2(ROOT / "geo-ref.lock.json", tmp_path / "geo-ref.lock.json")
    return d
