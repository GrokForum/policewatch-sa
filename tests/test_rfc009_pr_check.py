"""Pull-request workflow checks a clean checkout without deploying (RFC-009)."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "pr-check.yml"


def text():
    return WORKFLOW.read_text(encoding="utf-8")


def guard_script():
    raw = text()
    start = raw.index("      - name: Check that local-only files are absent\n")
    body = raw[start:]
    body = body[body.index("        run: |\n") + len("        run: |\n"):]
    lines = []
    for line in body.splitlines():
        if line and not line.startswith("          "):
            break
        lines.append(line[10:])
    return "\n".join(lines) + "\n"


def run_guard(root, script=None):
    return subprocess.run(
        ["bash", "-e", "-c", guard_script() if script is None else script],
        cwd=root, capture_output=True, text=True,
    )


def test_triggers_permissions_timeout_and_concurrency():
    raw = text()
    assert "\non:\n  pull_request:\n    branches: [main]\n  workflow_dispatch:\n\n" in raw
    assert raw.count("\npermissions:\n  contents: read\n") == 1
    assert raw.count("\n    permissions:\n      contents: read\n") == 1
    assert "timeout-minutes: 20" in raw
    assert "name: pr-check / build-and-test" in raw
    assert "group: pr-check-${{ github.event.pull_request.number || github.ref }}" in raw
    assert "cancel-in-progress: true" in raw
    assert not re.search(r"(?m)^\s*(if|environment|continue-on-error|paths|paths-ignore|push|schedule|pull_request_target):", raw)
    assert not re.search(r":\s*write", raw)


def test_pinned_actions_and_no_deployment_or_artifacts():
    raw = text()
    actions = re.findall(r"uses:\s*(\S+)", raw)
    assert actions == [
        "actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
        "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065",
    ]
    assert "persist-credentials: false" in raw
    assert 'python-version: "3.12"' in raw
    for forbidden in ("upload-artifact", "upload-pages-artifact", "deploy-pages", "id-token", "secrets."):
        assert forbidden not in raw


def test_install_build_and_full_tests_run_in_order():
    runs = re.findall(r"(?m)^        run:\s*(.+)$", text())
    expected = [
        "python -m pip install -r requirements.txt",
        "python3 pipeline/popia_gate.py data",
        "python3 pipeline/build_site.py",
        "python3 pipeline/site_gate.py build/site",
        "python -m pytest -q -p no:cacheprovider",
    ]
    assert runs == ["|", *expected]


def test_codeowners_covers_github_directory():
    owners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8")
    assert owners.splitlines() == ["/.github/ @GrokForum"]


def test_guard_accepts_clean_tree(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "public.json").write_text("{}")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "ignored.local.txt").write_text("synthetic")
    result = run_guard(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("name", [
    ".env",
    ".env.production",
    "nested/production.env",
    "drafts-local/draft.txt",
    "nested/drafts-local/draft.txt",
    "private-evidence.txt",
    "nested/private_evidence/item.txt",
    "nested/private evidence/item.txt",
    "tests/names.local.txt",
    "nested/UPPER.LOCAL.JSON",
    "key.pem",
    "key.key",
    "secrets/value.txt",
    "raw/source.txt",
    "logs/run.txt",
])
def test_guard_rejects_local_only_files_without_printing_contents(tmp_path, name):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("synthetic-content")
    result = run_guard(tmp_path)
    assert result.returncode != 0
    assert "Unexpected local-only files" in result.stdout
    assert "synthetic-content" not in result.stdout + result.stderr


def test_guard_rejects_dangling_symlink(tmp_path):
    (tmp_path / "broken.local.txt").symlink_to(tmp_path / "missing")
    assert run_guard(tmp_path).returncode != 0
