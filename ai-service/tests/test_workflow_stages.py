import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.workflow_stages import mark_stage, resume_from, stage_manifest


def test_stage_manifest_and_resume_point():
    manifest = stage_manifest("delay_monitor")

    assert [stage["name"] for stage in manifest] == [
        "perceive",
        "analyze",
        "notify",
        "propose",
        "sync",
    ]
    assert resume_from(manifest) == "perceive"


def test_resume_from_next_incomplete_stage():
    manifest = stage_manifest("change_request")
    manifest = mark_stage(manifest, "retrieve", "completed")
    manifest = mark_stage(manifest, "forecast", "completed")

    assert resume_from(manifest) == "synthesize"


def test_completed_manifest_resumes_as_completed():
    manifest = stage_manifest("delay_monitor")
    for stage in manifest:
        stage["status"] = "completed"

    assert resume_from(manifest) == "completed"


def test_unknown_chain_is_rejected():
    try:
        stage_manifest("unknown")
        assert False, "Expected ValueError"
    except ValueError:
        pass
