"""Tool registry with argument validation, plus the inspection tools."""
from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass
from typing import Any, Callable

from .grading import grade


class ToolError(Exception):
    """Raised for unknown tools, bad arguments, or missing data. Fed back to the model as an observation."""


@dataclass
class Tool:
    name: str
    description: str
    params: dict[str, type]  # name -> python type
    fn: Callable[..., Any]
    required: tuple[str, ...] = ()

    def spec(self) -> str:
        args = ", ".join(f"{k}: {v.__name__}{'' if k in self.required else ' (optional)'}" for k, v in self.params.items())
        return f"- {self.name}({args}): {self.description}"


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def names(self) -> list[str]:
        return sorted(self._tools)

    def describe(self) -> str:
        return "\n".join(self._tools[n].spec() for n in self.names())

    def call(self, name: str, args: dict[str, Any]) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise ToolError(f"Unknown tool '{name}'. Available: {', '.join(self.names())}")
        if not isinstance(args, dict):
            raise ToolError("'args' must be a JSON object")
        unknown = set(args) - set(tool.params)
        if unknown:
            raise ToolError(f"Unexpected argument(s) {sorted(unknown)} for {name}")
        missing = [r for r in tool.required if r not in args]
        if missing:
            raise ToolError(f"Missing required argument(s) {missing} for {name}")
        clean: dict[str, Any] = {}
        for key, value in args.items():
            expected = tool.params[key]
            try:
                clean[key] = expected(value) if expected is not bool else bool(value)
            except (TypeError, ValueError):
                raise ToolError(f"Argument '{key}' must be {expected.__name__}")
        return tool.fn(**clean)


def build_inspection_tools(conn: sqlite3.Connection) -> ToolRegistry:
    def _device(device_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        if row is None:
            raise ToolError(f"Device '{device_id}' not found")
        return row

    def _defects(device_id: str, min_severity: int = 1) -> list[dict]:
        rows = conn.execute(
            "SELECT type, severity, length_mm, location FROM defects "
            "WHERE device_id = ? AND severity >= ? ORDER BY severity DESC, id",
            (device_id, min_severity),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_device(device_id: str) -> dict:
        d = dict(_device(device_id))
        d["defect_count"] = len(_defects(device_id))
        return d

    def list_defects(device_id: str, min_severity: int = 1) -> list[dict]:
        _device(device_id)
        return _defects(device_id, min_severity)

    def grade_device(device_id: str) -> dict:
        _device(device_id)
        return {"device_id": device_id, **grade(_defects(device_id))}

    def batch_summary(batch_id: str) -> dict:
        ids = [r["device_id"] for r in conn.execute("SELECT device_id FROM devices WHERE batch_id = ?", (batch_id,))]
        if not ids:
            raise ToolError(f"Batch '{batch_id}' not found")
        grades = Counter(grade(_defects(i))["grade"] for i in ids)
        types = Counter(d["type"] for i in ids for d in _defects(i))
        return {
            "batch_id": batch_id,
            "devices": len(ids),
            "grade_counts": dict(sorted(grades.items())),
            "most_common_defect": types.most_common(1)[0][0] if types else None,
        }

    def compare_devices(device_a: str, device_b: str) -> dict:
        return {"a": grade_device(device_a), "b": grade_device(device_b)}

    reg = ToolRegistry()
    reg.register(Tool("get_device", "Basic info (model, batch, defect count) for a device.", {"device_id": str}, get_device, ("device_id",)))
    reg.register(Tool("list_defects", "List defects of a device, most severe first.", {"device_id": str, "min_severity": int}, list_defects, ("device_id",)))
    reg.register(Tool("grade_device", "Official grade (A-D) with reasons. Always use this for grades.", {"device_id": str}, grade_device, ("device_id",)))
    reg.register(Tool("batch_summary", "Grade distribution and most common defect for a batch (e.g. B1).", {"batch_id": str}, batch_summary, ("batch_id",)))
    reg.register(Tool("compare_devices", "Grades of two devices side by side.", {"device_a": str, "device_b": str}, compare_devices, ("device_a", "device_b")))
    return reg
