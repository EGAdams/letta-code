#!/usr/bin/env python3
"""Read-only acceptance diagnostic for the existing Agent Progress surfaces.

This intentionally consumes a saved /api/worker-activity response when one is
provided. It never calls an endpoint, changes files, or treats missing live
browser evidence as success.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


STATES = {"queued", "running", "failed", "blocked", "completed"}
ACTIVE = {"active", "running", "in_progress"}
DONE = {"completed", "complete", "done", "succeeded", "success"}


def evidence_state(value: Any) -> str:
    raw = str(value or "").strip().lower()
    if raw in STATES:
        return raw
    if raw in ACTIVE:
        return "running"
    if raw in DONE:
        return "completed"
    return "unknown"


def classify(payload: dict[str, Any]) -> dict[str, Any]:
    request_state = payload.get("requests")
    if not isinstance(request_state, dict) or request_state.get("available") is not True:
        reason = request_state.get("reason") if isinstance(request_state, dict) else None
        return {"status": "UNKNOWN", "reason": reason or "request ledger unavailable", "requests": []}
    result = []
    for request in request_state.get("open", []):
        if not isinstance(request, dict):
            continue
        request_status = evidence_state(request.get("phase") or request.get("status"))
        tasks = []
        for task in request.get("child_tasks", request.get("tasks", [])):
            if isinstance(task, dict):
                tasks.append({
                    "id": task.get("task_id", task.get("id", task.get("title", "unknown"))),
                    "status": evidence_state(task.get("state") or task.get("status") or task.get("phase")),
                    "latest_activity": task.get("latest_activity", task.get("updated_at", task.get("since_progress"))),
                })
        result.append({
            "id": request.get("request_id", "unknown"),
            "title": request.get("title", "untitled"),
            "status": request_status,
            "latest_activity": request.get("latest_activity", request.get("since_progress")),
            "tasks": tasks,
        })
    return {"status": "PASS", "watch": request_state.get("watch"), "requests": result}


def source_checks(root: Path) -> dict[str, str]:
    checks = {
        "tab_source": root / "js/boot/agent-progress.js",
        "renderer_source": root / "js/abstract/agent-progress-render.js",
        "existing_endpoint_reference": root / "js/boot/agent-progress.js",
    }
    result = {name: "PASS" if path.is_file() else "FAIL" for name, path in checks.items()}
    if result["existing_endpoint_reference"] == "PASS":
        text = checks["existing_endpoint_reference"].read_text(encoding="utf-8")
        result["existing_endpoint_reference"] = "PASS" if "/api/agent-progress" in text else "FAIL"
    return result


def report(root: Path, payload: dict[str, Any] | None) -> dict[str, Any]:
    classified = classify(payload) if payload is not None else {"status": "UNKNOWN", "reason": "no saved ledger supplied", "requests": []}
    return {
        "request_task_progress": classified,
        "tab_source": source_checks(root),
        "live_rendered_tab": {"status": "UNKNOWN", "reason": "live browser evidence was not available"},
        "functional_acceptance": {"status": "UNKNOWN", "reason": "cannot claim functional acceptance without a live browser test"},
        "adw_id": None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, help="saved JSON response from the existing worker-activity interface")
    parser.add_argument("--dashboard", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    payload = json.loads(args.payload.read_text(encoding="utf-8")) if args.payload else None
    print(json.dumps(report(args.dashboard, payload), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
