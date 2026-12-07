import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "coleta.yml"
REQUIRED_SECRETS = {
    "S3_ENDPOINT",
    "S3_ACCESS_KEY",
    "S3_SECRET_KEY",
    "S3_REGION",
    "S3_BUCKET",
}


def test_workflow_runs_daily_and_manually_with_fixed_python():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert re.search(
        r'(?m)^\s*-\s*cron:\s*["\']0 21 \* \* \*["\']\s*$',
        workflow,
    )
    assert re.search(r"(?m)^  workflow_dispatch:\s*$", workflow)
    assert re.search(r"(?m)^permissions:\n  contents: read$", workflow)
    assert re.search(
        r"(?m)^concurrency:\n  group: [a-z0-9-]+\n"
        r"  cancel-in-progress: false$",
        workflow,
    )
    assert re.search(r'(?m)^\s*python-version:\s*["\']3\.12["\']\s*$', workflow)
    assert "python -m pip install -r requirements.txt" in workflow


def test_s3_secrets_are_only_mapped_in_the_collection_step():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    collect_start = workflow.index("      - name: Executar coleta")
    before_collection = workflow[:collect_start]
    collection_step = workflow[collect_start:]

    assert "secrets." not in before_collection
    mappings = re.findall(
        r"(?m)^\s+(S3_[A-Z_]+):\s*\$\{\{\s*secrets\.(S3_[A-Z_]+)\s*\}\}$",
        collection_step,
    )
    assert {name for name, _ in mappings} == REQUIRED_SECRETS
    assert all(name == secret_name for name, secret_name in mappings)
    assert "PYTHONPATH: src" in collection_step
    assert "python -m tcg_pipeline.cli collect" in collection_step
    assert "set -x" not in workflow
    credential_mappings = re.findall(
        r"(?m)^\s*(S3_ACCESS_KEY|S3_SECRET_KEY):\s*(.*?)\s*$",
        workflow,
    )
    assert len(credential_mappings) == 2
    assert all(
        value == f"${{{{ secrets.{name} }}}}"
        for name, value in credential_mappings
    )


def test_local_env_file_is_not_versioned():
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ".env"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
