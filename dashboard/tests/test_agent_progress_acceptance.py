import json
import subprocess
import sys
from pathlib import Path

from scripts.agent_progress_acceptance import classify, report


def test_unavailable_ledger_is_unknown_and_never_success():
    result = classify({"requests": {"available": False, "reason": "lease expired"}})
    assert result["status"] == "UNKNOWN"
    assert result["reason"] == "lease expired"


def test_a_ledger_of_the_wrong_shape_is_unknown_and_not_a_crash():
    assert classify({"requests": ["not", "a", "ledger"]})["status"] == "UNKNOWN"


def test_existing_ledger_preserves_request_and_child_evidence():
    result = classify({"requests": {"available": True, "open": [{
        "request_id": "rq-1", "title": "Agent Progress", "phase": "running",
        "since_progress": "2 min", "child_tasks": [
            {"task_id": "t-1", "state": "completed", "updated_at": "now"},
            {"task_id": "t-2", "state": "blocked"},
        ],
    }]}})
    assert result["requests"][0]["status"] == "running"
    assert [task["status"] for task in result["requests"][0]["tasks"]] == ["completed", "blocked"]


def test_report_marks_live_acceptance_unknown_without_browser_evidence(tmp_path):
    result = report(Path(__file__).parents[1], None)
    assert set(result["tab_source"].values()) == {"PASS"}
    assert result["live_rendered_tab"]["status"] == "UNKNOWN"
    assert result["functional_acceptance"]["status"] == "UNKNOWN"


def test_cli_reads_saved_payload_without_writing_to_dashboard(tmp_path):
    payload = tmp_path / "worker.json"
    payload.write_text(json.dumps({"requests": {"available": True, "open": []}}))
    script = Path(__file__).parents[1] / "scripts/agent_progress_acceptance.py"
    completed = subprocess.run([sys.executable, str(script), "--payload", str(payload)], capture_output=True, text=True, check=True)
    output = json.loads(completed.stdout)
    assert output["request_task_progress"]["status"] == "PASS"
    assert output["functional_acceptance"]["status"] == "UNKNOWN"
