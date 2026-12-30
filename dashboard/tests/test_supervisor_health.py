import json
import subprocess

from monitoring import supervisor_health


class Done:
    def __init__(self, out="", err="", code=0):
        self.stdout, self.stderr, self.returncode = out, err, code


def answering(per_machine):
    def runner(argv, **_kwargs):
        machine = argv[argv.index("--machine") + 1]
        said = per_machine[machine]
        if isinstance(said, Exception):
            raise said
        return Done(out="log line\n" + json.dumps(said) + "\n")
    return runner


def status(colour, reasons, **data):
    return {"ok": True, "line": "x: 11/11 checks passing", "data": dict(data, health={"colour": colour, "reasons": reasons})}


def test_each_machine_keeps_the_colour_its_supervisor_decided():
    runner = answering({
        "BATI": status("green", ["every check passing"]),
        "SQMC": status("yellow_blink", ["1 handoffs waiting"], outbox=1),
        "R46": status("yellow", ["watchdog: unit:x recovered"], watchdog={"last_run": "2026-12-10T17:00:00+00:00"}),
        "DAD": status("red", ["watchdog: watch failed"], failing=["watch-runs"]),
    })
    rows = {r["machine"]: r for r in supervisor_health.read_all(runner)["machines"]}
    assert [rows[m]["colour"] for m in supervisor_health.MACHINES] == ["green", "yellow_blink", "yellow", "red"]
    assert rows["SQMC"]["outbox"] == 1
    assert rows["R46"]["watchdog_last_run"].startswith("2026-12-10")
    assert rows["DAD"]["failing"] == ["watch-runs"]
    assert rows["DAD"]["label"] == "Dad's computer"


def test_a_read_that_fails_is_red_never_an_empty_healthy_row():
    runner = answering({
        "BATI": subprocess.TimeoutExpired(["x"], 120),
        "SQMC": FileNotFoundError("no python"),
        "R46": {"not": "an answer"},
        "DAD": {"ok": False, "line": "DAD could not be reached", "data": {"state": "unreachable"}},
    })
    rows = {r["machine"]: r for r in supervisor_health.read_all(runner)["machines"]}
    assert rows["BATI"]["colour"] == "red" and "did not finish" in rows["BATI"]["reasons"][0]
    assert rows["SQMC"]["colour"] == "red"
    assert rows["R46"]["colour"] == "red"           # no health field: never assumed green
    assert rows["DAD"]["colour"] == "red" and rows["DAD"]["state"] == "unreachable"


def test_an_unknown_colour_is_shown_as_red():
    row = supervisor_health.read_one("BATI", answering({"BATI": status("purple", ["?"])}))
    assert row["colour"] == "red"


def test_the_cache_answers_without_reading_again(monkeypatch):
    monkeypatch.setattr(supervisor_health, "_cache", {"at": 0.0, "value": None, "refreshing": False})
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return answering({m: status("green", ["ok"]) for m in supervisor_health.MACHINES})(argv, **kwargs)

    first = supervisor_health.payload(runner=runner)
    assert first["available"] and len(first["machines"]) == 4 and len(calls) == 4
    supervisor_health.payload(runner=runner)
    assert len(calls) == 4
    supervisor_health.payload(now=supervisor_health._cache["at"] + 61, runner=runner, wait=True)
    assert len(calls) == 8


def test_only_the_run_lock_says_she_is_working():
    """`state` "completed" is the read's own state, and a health colour says nothing about work."""
    said = {"BATI": status("yellow", ["sheila failing"], state="completed", supervisor_awake=False),
            "SQMC": status("yellow", ["the supervisor is working"], state="completed", supervisor_awake=True),
            "R46": status("yellow", ["1 mails held"], state="completed"),
            "DAD": status("green", ["every check passing"], supervisor_awake="yes")}
    rows = {r["machine"]: r for r in supervisor_health.read_all(answering(said))["machines"]}
    assert [rows[m]["awake"] for m in supervisor_health.MACHINES] == [False, True, None, None]
