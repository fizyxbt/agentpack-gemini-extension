#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONTEXT_NAMES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", "KIMI.md", ".hermes.md", "README.md", "SKILL.md"}
IGNORED_DIRS = {".git", "node_modules", "dist", "build", "coverage", "logs", "__pycache__"}
SAFETY_FILES = (".gitignore", "LICENSE", "SECURITY.md", "README.md")
SECRET_RISK = (".env", ".env.local", ".env.production", "id_rsa", "id_ed25519")


@dataclass(frozen=True)
class TaskRoute:
    task: str
    agent: str
    role: str


TOOLS = [
    {"name": "agentpack_preflight", "description": "Inspect local repo readiness before an AI coding-agent session.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "out": {"type": "string"}, "force": {"type": "boolean"}}}},
    {"name": "agentpack_budget", "description": "Estimate token usage for local agent context files without returning file contents.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "warn_tokens": {"type": "integer"}, "out": {"type": "string"}, "force": {"type": "boolean"}}}},
    {"name": "agentpack_route", "description": "Route Markdown task list items to Codex, Claude, Kimi, Hermes or Gemini-style roles.", "inputSchema": {"type": "object", "required": ["task_file"], "properties": {"task_file": {"type": "string"}, "out": {"type": "string"}, "force": {"type": "boolean"}}}},
]


def main() -> int:
    for raw in sys.stdin:
        if not raw.strip():
            continue
        response = handle_message(json.loads(raw))
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()
    return 0


def handle_message(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    msg_id = message.get("id")
    try:
        if method == "initialize":
            return result(msg_id, {"protocolVersion": "2025-06-18", "serverInfo": {"name": "agentpack-gemini-extension", "version": "0.1.0"}, "capabilities": {"tools": {}}})
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            return result(msg_id, {"tools": TOOLS})
        if method == "tools/call":
            params = message.get("params") or {}
            return result(msg_id, call_tool(str(params.get("name", "")), params.get("arguments") or {}))
        return error(msg_id, -32601, f"method not found: {method}")
    except Exception as exc:
        return error(msg_id, -32603, str(exc))


def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "agentpack_preflight":
        root = Path(str(args.get("path") or ".")).expanduser().resolve()
        return maybe_write(root, preflight(root), args.get("out"), bool(args.get("force")))
    if name == "agentpack_budget":
        root = Path(str(args.get("path") or ".")).expanduser().resolve()
        return maybe_write(root, budget(root, int(args.get("warn_tokens") or 6000)), args.get("out"), bool(args.get("force")))
    if name == "agentpack_route":
        task_file = Path(str(args.get("task_file") or "")).expanduser().resolve()
        return maybe_write(task_file.parent, route(task_file), args.get("out"), bool(args.get("force")))
    raise ValueError(f"unknown tool: {name}")


def preflight(root: Path) -> str:
    changed = git_lines(root, "status", "--short")
    context = existing(root, tuple(CONTEXT_NAMES))
    safety = existing(root, SAFETY_FILES)
    risky = existing(root, SECRET_RISK)
    return "\n".join(["# Agentpack Preflight", "", f"- Git changed items: `{len(changed)}`", f"- Context files: `{', '.join(context) if context else 'none'}`", f"- Safety files: `{', '.join(safety) if safety else 'none'}`", f"- Secret-risk files: `{', '.join(risky) if risky else 'none'}`", "", "Do not read, print, copy or transmit secrets.", ""])


def budget(root: Path, warn_tokens: int) -> str:
    files = scan_context(root)
    total = sum(tokens for _, tokens in files)
    lines = ["# Agentpack Context Budget", "", f"Total estimated tokens: `{total}`", "", "| File | Estimated tokens | Status |", "| --- | ---: | --- |"]
    for path, tokens in files:
        lines.append(f"| `{path}` | {tokens} | {'review' if tokens >= warn_tokens else 'ok'} |")
    if not files:
        lines.append("| none | 0 | ok |")
    return "\n".join(lines) + "\n"


def route(task_file: Path) -> str:
    routes = [route_task(task) for task in read_tasks(task_file)]
    lines = ["# Agentpack Routes", "", "## Routes", ""]
    for item in routes:
        lines.append(f"- `{item.agent}` as `{item.role}`: {item.task}")
    lines.extend(["", "This plan does not start agents or call APIs.", ""])
    return "\n".join(lines)


def maybe_write(root: Path, text: str, out: Any, force: bool) -> dict[str, Any]:
    if not out:
        return {"content": [{"type": "text", "text": text}], "isError": False}
    target = Path(str(out))
    target = target if target.is_absolute() else root / target
    if target.exists() and not force:
        raise ValueError(f"exists: {display(root, target)}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return {"content": [{"type": "text", "text": f"wrote: {display(root, target)}"}], "isError": False}


def existing(root: Path, names: tuple[str, ...]) -> list[str]:
    return [name for name in names if (root / name).exists()]


def git_lines(root: Path, *args: str) -> list[str]:
    try:
        completed = subprocess.run(("git", *args), cwd=root, check=False, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [line for line in completed.stdout.splitlines() if line.strip()] if completed.returncode == 0 else []


def scan_context(root: Path) -> list[tuple[str, int]]:
    items: list[tuple[str, int]] = []
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in IGNORED_DIRS]
        for filename in filenames:
            path = Path(current) / filename
            if path.name not in CONTEXT_NAMES and not path.as_posix().endswith(".mdc"):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            items.append((path.relative_to(root).as_posix(), round(len(text) / 4)))
    return sorted(items, key=lambda item: item[1], reverse=True)


def read_tasks(path: Path) -> list[str]:
    if not path.exists():
        raise ValueError(f"missing task file: {path}")
    tasks = [line.strip()[1:].strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip().startswith(("-", "*")) and line.strip()[1:].strip()]
    if not tasks:
        raise ValueError("no Markdown task list items found")
    return tasks


def route_task(task: str) -> TaskRoute:
    lowered = task.lower()
    if any(word in lowered for word in ("audit", "review", "verify", "security", "edge case")):
        return TaskRoute(task, "kimi", "auditor")
    if any(word in lowered for word in ("plan", "delegate", "orchestrate", "split")):
        return TaskRoute(task, "hermes", "orchestrator")
    if any(word in lowered for word in ("architecture", "refactor", "migration", "explain", "docs")):
        return TaskRoute(task, "claude", "senior-engineer")
    if any(word in lowered for word in ("large", "monorepo", "summarize", "inventory")):
        return TaskRoute(task, "gemini", "large-context-reviewer")
    return TaskRoute(task, "codex", "implementer")


def result(msg_id: Any, value: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": value}


def error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def display(root: Path, target: Path) -> str:
    try:
        return str(target.relative_to(root))
    except ValueError:
        return str(target)


if __name__ == "__main__":
    raise SystemExit(main())

