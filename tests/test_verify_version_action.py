import os
from pathlib import Path
import shutil
import subprocess

import pytest

import getfx

REPO_ROOT = Path(__file__).resolve().parents[1]
ACTION_DIR = REPO_ROOT / ".github" / "actions" / "verify-package-version"


def _run_action(env_overrides, cwd=REPO_ROOT):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to execute the GitHub Action")
    env = os.environ.copy()
    env.update(env_overrides)
    return subprocess.run(
        [node, str(ACTION_DIR / "index.js")],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "workflow_name",
    ["publish-dev.yml", "publish-master.yml"],
)
def test_publish_workflows_use_shared_version_action(workflow_name):
    content = (REPO_ROOT / ".github" / "workflows" / workflow_name).read_text(
        encoding="utf-8"
    )
    assert "uses: ./.github/actions/verify-package-version" in content
    assert "enabled: ${{ secrets.VERIFY_TAG_VERSION }}" in content
    assert "GITHUB_SHA_SHORT=" in content
    assert "::set-output" not in content
    assert "GETFX_SRC_VER=v" not in content


def test_action_passes_when_tag_matches_package_version(tmp_path):
    github_env = tmp_path / "github_env"
    github_output = tmp_path / "github_output"
    github_env.write_text("", encoding="utf-8")
    github_output.write_text("", encoding="utf-8")

    expected_ver = f"v{getfx.__version__}"
    proc = _run_action(
        {
            "GITHUB_REF": f"refs/tags/{expected_ver}",
            "GITHUB_ENV": str(github_env),
            "GITHUB_OUTPUT": str(github_output),
            "INPUT_ENABLED": "",
        }
    )

    assert proc.returncode == 0, proc.stderr
    assert github_env.read_text(encoding="utf-8") == (
        f"GETFX_SRC_VER={expected_ver}\n"
    )
    assert github_output.read_text(encoding="utf-8") == (
        f"src-version={expected_ver}\ntag-version={expected_ver}\n"
    )


def test_action_fails_on_version_mismatch_and_respects_enabled_false(tmp_path):
    github_env = tmp_path / "github_env"
    github_env.write_text("", encoding="utf-8")

    fail_proc = _run_action(
        {
            "GITHUB_REF": "refs/tags/v0.0.0-mismatch",
            "GITHUB_ENV": str(github_env),
            "INPUT_ENABLED": "",
        }
    )
    assert fail_proc.returncode == 1
    assert "Different tag and SRC versions" in fail_proc.stderr

    skip_proc = _run_action(
        {
            "GITHUB_REF": "refs/tags/v0.0.0-mismatch",
            "GITHUB_ENV": str(github_env),
            "INPUT_ENABLED": "false",
        }
    )
    assert skip_proc.returncode == 0, skip_proc.stderr


def test_node_unit_tests_pass():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to execute the GitHub Action tests")
    proc = subprocess.run(
        [node, "--test", str(ACTION_DIR / "index.test.js")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
