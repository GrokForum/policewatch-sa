import hashlib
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
