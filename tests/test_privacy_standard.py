import hashlib
import subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
SHARED_PATH = ROOT / "shared" / "watch-privacy-shared-section.html"
EXPECTED_SHARED_SHA256 = "53ed3da8555d18ea0f6153fb1f8546fcf74399561517f2995045c2c502a0896b"


def test_shared_privacy_section_sha256():
    raw = SHARED_PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHARED_SHA256


def test_built_privacy_page_and_counter(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "pipeline"))
    import build_site
    out = tmp_path / "site"
    if hasattr(build_site, "build"):
        build_site.build(out)
    else:
        assert build_site.main([str(out)]) == 0
    shared_text = SHARED_PATH.read_text(encoding="utf-8")
    privacy_html = (out / "privacy" / "index.html").read_text(encoding="utf-8")
    assert privacy_html.count(shared_text) == 1
    assert '<section id="about-this-site">' in privacy_html
    assert privacy_html.index(shared_text) < privacy_html.index('<section id="about-this-site">')
    for html_file in sorted(out.rglob("*.html")):
        text = html_file.read_text(encoding="utf-8")
        assert "img-src 'self' https://grokforum.goatcounter.com" in text
        assert "goatcounter.com/counter" not in text
        assert 'src="https://grokforum.goatcounter.com/count?p=/policewatch/' in text


@pytest.fixture(scope="module")
def counter_site(tmp_path_factory):
    import sys
    out = tmp_path_factory.mktemp("counter") / "site"
    subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "build_site.py"), str(out)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    return out


def _run_counter_gate(out):
    import sys
    return subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "site_gate.py"), str(out)],
        cwd=ROOT, capture_output=True, text=True,
    )


@pytest.mark.parametrize("page", ["index.html", "method/index.html"])
@pytest.mark.parametrize("mutation", ["removed", "host-swapped", "lookalike-host", "duplicated", "wrong-path"])
def test_site_gate_rejects_invalid_visitor_counter(counter_site, page, mutation):
    import re
    import sys

    sys.path.insert(0, str(ROOT / "pipeline"))
    import site_gate

    target = counter_site / page
    original = target.read_text(encoding="utf-8")
    pixel = re.search(r'<img src="https://grokforum\.goatcounter\.com/count\?p=[^"]+"[^>]*>', original).group(0)
    changed = {
        "removed": original.replace(pixel, "", 1),
        "host-swapped": original.replace(pixel, pixel.replace("grokforum.goatcounter.com", "counter.example"), 1),
        "lookalike-host": original.replace(
            pixel, pixel.replace("grokforum.goatcounter.com", "grokforum.goatcounter.com.counter.example"), 1
        ),
        "duplicated": original.replace(
            pixel, pixel + pixel, 1
        ),
        "wrong-path": original.replace(pixel, pixel.replace('count?p=/policewatch', 'count?p=/other'), 1),
    }[mutation]
    assert changed != original
    rel = target.relative_to(counter_site).as_posix()
    assert site_gate.check_visitor_counter(rel, original) == []
    try:
        target.write_text(changed, encoding="utf-8")
        result = _run_counter_gate(counter_site)
        assert result.returncode != 0, result.stdout + result.stderr
        failures = result.stdout.splitlines()
        assert any(f"{rel}: must have exactly one GoatCounter count pixel" in item for item in failures)
    finally:
        target.write_text(original, encoding="utf-8")


def test_site_gate_accepts_built_visitor_counters(counter_site):
    result = _run_counter_gate(counter_site)
    assert result.returncode == 0, result.stdout + result.stderr
