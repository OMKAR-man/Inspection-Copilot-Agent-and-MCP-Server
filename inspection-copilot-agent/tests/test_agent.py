import json

import pytest

from agent.db import connect, seed
from agent.grading import grade
from agent.llm import ScriptedLLM
from agent.loop import Agent, parse_action
from agent.tools import ToolError, build_inspection_tools


@pytest.fixture()
def registry():
    conn = connect()
    seed(conn)
    return build_inspection_tools(conn)


def call(tool, **args):
    return json.dumps({"tool": tool, "args": args})


def final(text):
    return json.dumps({"final": text})


# ---- grading -------------------------------------------------------------
def test_grade_rules():
    assert grade([])["grade"] == "A"
    assert grade([{"type": "scratch", "severity": 2, "location": "back"}])["grade"] == "B"
    assert grade([{"type": "dent", "severity": 3, "location": "back"}])["grade"] == "C"
    assert grade([{"type": "dent", "severity": 5, "location": "back"}] * 2)["grade"] == "D"


def test_severe_crack_forces_d_regardless_of_score():
    g = grade([{"type": "crack", "severity": 3, "location": "front"}])
    assert g["grade"] == "D" and "crack" in g["reasons"][0]


# ---- tools ---------------------------------------------------------------
def test_tool_validation(registry):
    with pytest.raises(ToolError, match="Unknown tool"):
        registry.call("delete_everything", {})
    with pytest.raises(ToolError, match="Missing required"):
        registry.call("grade_device", {})
    with pytest.raises(ToolError, match="Unexpected argument"):
        registry.call("grade_device", {"device_id": "DEV001", "evil": 1})
    with pytest.raises(ToolError, match="must be int"):
        registry.call("list_defects", {"device_id": "DEV001", "min_severity": "high"})
    with pytest.raises(ToolError, match="not found"):
        registry.call("grade_device", {"device_id": "NOPE"})


def test_batch_summary_counts_all_devices(registry):
    summary = registry.call("batch_summary", {"batch_id": "B1"})
    assert summary["devices"] == 10 and sum(summary["grade_counts"].values()) == 10


def test_sql_injection_is_inert(registry):
    with pytest.raises(ToolError, match="not found"):
        registry.call("get_device", {"device_id": "DEV001' OR '1'='1"})


# ---- parsing -------------------------------------------------------------
def test_parse_action_handles_fences_and_prose():
    assert parse_action('Sure!\n```json\n{"final": "ok"}\n```')["final"] == "ok"
    with pytest.raises(ValueError):
        parse_action("no json here")
    with pytest.raises(ValueError):
        parse_action('{"hello": 1}')


# ---- agent loop ----------------------------------------------------------
def test_tool_then_final(registry):
    llm = ScriptedLLM([call("grade_device", device_id="DEV001"), final("DEV001 is graded.")])
    result = Agent(llm, registry).run("Grade DEV001")
    assert result.completed and result.answer == "DEV001 is graded."
    assert [s.kind for s in result.steps] == ["tool_call", "tool_result"]
    # the tool result must be fed back to the model on the next turn
    assert "Tool result" in llm.calls[1][-1]["content"]


def test_recovers_from_invalid_json(registry):
    llm = ScriptedLLM(["I think the grade is A", call("grade_device", device_id="DEV002"), final("done")])
    result = Agent(llm, registry).run("Grade DEV002")
    assert result.completed
    assert [s.kind for s in result.steps][0] == "invalid_output"


def test_tool_error_is_reported_back_and_model_can_correct(registry):
    llm = ScriptedLLM([call("grade_device", device_id="NOPE"), call("grade_device", device_id="DEV003"), final("fixed")])
    result = Agent(llm, registry).run("Grade the device")
    kinds = [s.kind for s in result.steps]
    assert "tool_error" in kinds and result.completed
    assert "Tool error" in llm.calls[1][-1]["content"]


def test_unknown_tool_cannot_run(registry):
    llm = ScriptedLLM([call("drop_table", name="devices"), final("sorry")])
    result = Agent(llm, registry).run("do something bad")
    assert result.steps[1].kind == "tool_error" and "Unknown tool" in result.steps[1].detail


def test_step_limit_stops_runaway_loops(registry):
    llm = ScriptedLLM([call("get_device", device_id="DEV001")] * 10)
    result = Agent(llm, registry, max_steps=3).run("loop forever")
    assert not result.completed and len(llm.calls) == 3


def test_api_with_scripted_llm():
    from fastapi.testclient import TestClient

    from agent.api import create_app

    client = TestClient(create_app(ScriptedLLM([call("get_device", device_id="DEV001"), final("It is Model-X1 or similar.")])))
    assert "grade_device" in client.get("/health").json()["tools"]
    r = client.post("/ask", json={"question": "What is DEV001?"})
    assert r.status_code == 200 and r.json()["completed"] and len(r.json()["trace"]) == 2
    assert client.post("/ask", json={"question": ""}).status_code == 422
