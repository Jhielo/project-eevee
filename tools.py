"""Things Jarvis can do. Code access is READ-ONLY and limited to JARVIS_PROJECT_DIR."""
import os
import platform
import re
import subprocess
import threading
import webbrowser
from pathlib import Path

import memory

PROJECT_DIR = Path(os.getenv("JARVIS_PROJECT_DIR") or ".").resolve()
MAX_CHARS = 8000

TOOLS = [
    {
        "name": "open_app",
        "description": "Open an application on the laptop by name (e.g. 'code', 'Spotify', 'Calculator').",
        "input_schema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    },
    {
        "name": "open_url",
        "description": "Open an http(s) URL in the default browser.",
        "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
    },
    {
        "name": "set_timer",
        "description": "Set a timer that alerts in the terminal when done.",
        "input_schema": {
            "type": "object",
            "properties": {"seconds": {"type": "integer"}, "label": {"type": "string"}},
            "required": ["seconds"],
        },
    },
    {
        "name": "save_note",
        "description": "Save something to long-term memory (preferences, tasks, facts the user wants remembered).",
        "input_schema": {"type": "object", "properties": {"content": {"type": "string"}}, "required": ["content"]},
    },
    {
        "name": "search_notes",
        "description": "Search saved notes by keyword.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "list_dir",
        "description": "List files in a folder inside the project (relative path, '.' for root).",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
    {
        "name": "read_file",
        "description": "Read a text file inside the project (relative path).",
        "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
    {
        "name": "git",
        "description": "Read-only git info for the project: status, diff, or log.",
        "input_schema": {
            "type": "object",
            "properties": {"action": {"type": "string", "enum": ["status", "diff", "log"]}},
            "required": ["action"],
        },
    },
]


def _safe_path(p: str) -> Path:
    path = (PROJECT_DIR / p).resolve()
    if path != PROJECT_DIR and PROJECT_DIR not in path.parents:
        raise ValueError("That path is outside the project folder.")
    return path


def open_app(name: str) -> str:
    if not re.fullmatch(r"[\w .+\-]+", name):
        return "Refused: unusual characters in app name."
    system = platform.system()
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if system == "Windows":
        subprocess.Popen(["cmd", "/c", "start", "", name], **quiet)
    elif system == "Darwin":
        subprocess.Popen(["open", "-a", name], **quiet)
    else:
        subprocess.Popen([name], **quiet)
    return f"Opening {name}."


def open_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "Refused: only http(s) URLs."
    webbrowser.open(url)
    return f"Opened {url}."


def set_timer(seconds: int, label: str = "Timer") -> str:
    def ring():
        print(f"\a\n⏰ {label} is done!\n")

    t = threading.Timer(seconds, ring)
    t.daemon = True
    t.start()
    return f"Timer '{label}' set for {seconds}s."


def list_dir(path: str) -> str:
    p = _safe_path(path)
    items = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir()
                   if x.name not in {".git", "node_modules", "__pycache__", ".venv"})
    return "\n".join(items[:200]) or "(empty)"


def read_file(path: str) -> str:
    text = _safe_path(path).read_text(errors="replace")
    return text[:MAX_CHARS] + ("\n...[truncated]" if len(text) > MAX_CHARS else "")


def git(action: str) -> str:
    cmds = {
        "status": ["git", "status", "--short", "--branch"],
        "diff": ["git", "diff"],
        "log": ["git", "log", "--oneline", "-n", "15"],
    }
    r = subprocess.run(cmds[action], cwd=PROJECT_DIR, capture_output=True, text=True, timeout=15)
    out = (r.stdout or r.stderr).strip() or "(no output)"
    return out[:MAX_CHARS]


HANDLERS = {
    "open_app": lambda i: open_app(i["name"]),
    "open_url": lambda i: open_url(i["url"]),
    "set_timer": lambda i: set_timer(int(i["seconds"]), i.get("label", "Timer")),
    "save_note": lambda i: (memory.save_note(i["content"]), "Saved.")[1],
    "search_notes": lambda i: "\n".join(memory.search_notes(i["query"])) or "No matching notes.",
    "list_dir": lambda i: list_dir(i["path"]),
    "read_file": lambda i: read_file(i["path"]),
    "git": lambda i: git(i["action"]),
}


def run_tool(name: str, tool_input: dict) -> str:
    try:
        return str(HANDLERS[name](tool_input))
    except Exception as e:
        return f"Tool error: {e}"
