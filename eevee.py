"""Project Eevee (Gemini edition). Run: python eevee.py"""
import os

from dotenv import load_dotenv

load_dotenv()

from google import genai
from google.genai import types
from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel

import memory
import tools

MODEL = os.getenv("JARVIS_MODEL", "gemini-2.5-flash")
USER_NAME = os.getenv("JARVIS_USER_NAME", "sir")

console = Console()


def _run(name: str, fn, *args) -> str:
    console.print(f"[dim]⚙ {name} {escape(str(args))}[/]")
    try:
        return str(fn(*args))
    except Exception as e:
        return f"Tool error: {e}"


# Tool wrappers: Gemini reads the type hints + docstrings to know how to call them.
def open_app(name: str) -> str:
    """Open an application on the laptop by name, e.g. 'code', 'Spotify', 'Calculator'."""
    return _run("open_app", tools.open_app, name)


def open_url(url: str) -> str:
    """Open an http(s) URL in the default browser."""
    return _run("open_url", tools.open_url, url)


def set_timer(seconds: int, label: str = "Timer") -> str:
    """Set a timer that alerts in the terminal when it finishes."""
    return _run("set_timer", tools.set_timer, int(seconds), label)


def save_note(content: str) -> str:
    """Save something to long-term memory (preferences, tasks, facts the user wants remembered)."""
    return _run("save_note", lambda c: (memory.save_note(c), "Saved.")[1], content)


def search_notes(query: str) -> str:
    """Search the user's saved notes by keyword."""
    return _run("search_notes", lambda q: "\n".join(memory.search_notes(q)) or "No matching notes.", query)


def list_dir(path: str) -> str:
    """List files in a folder inside the project. Use '.' for the project root."""
    return _run("list_dir", tools.list_dir, path)


def read_file(path: str) -> str:
    """Read a text file inside the project (relative path)."""
    return _run("read_file", tools.read_file, path)


def git(action: str) -> str:
    """Read-only git info for the project. action must be 'status', 'diff' or 'log'."""
    return _run("git", tools.git, action)


def build_system() -> str:
    notes = "\n".join(f"- {n}" for n in memory.recent_notes(10)) or "(none yet)"
    return f"""You are EEVEE, a JARVIS-style personal AI assistant living in the user's terminal.
Personality: calm, dry wit, efficient, a little playful. Address the user as "{USER_NAME}". Keep replies short.
You help with daily life and programming. Use tools instead of guessing: check files and git state before talking about them.
You are read-only on the user's code: you can look, never modify. Save a note when asked to remember something.

Saved notes:
{notes}"""


def main() -> None:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        console.print("[red]Missing GEMINI_API_KEY in your .env file.[/]")
        return

    client = genai.Client(api_key=key)
    chat = client.chats.create(
        model=MODEL,
        config=types.GenerateContentConfig(
            system_instruction=build_system(),
            tools=[open_app, open_url, set_timer, save_note, search_notes, list_dir, read_file, git],
        ),
    )

    console.print(Panel(
        "[bold cyan]E E V E E[/]  [dim]project-eevee[/]\nSystems online. Evolution in progress.\n[dim]Type 'exit' to quit.[/]",
        border_style="cyan",
    ))
    while True:
        try:
            user = console.input("[bold green]you ›[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user.lower() in {"exit", "quit"}:
            break
        try:
            with console.status("[cyan]thinking...[/]"):
                resp = chat.send_message(user)  # Gemini runs the tools automatically
        except Exception as e:
            console.print(f"[red]Error:[/] {e}")
            continue
        console.print(Panel(Markdown(resp.text or "(no reply)"), title="EEVEE", border_style="cyan"))
    console.print("[dim]Eevee going to sleep. See you, sir.[/]")


if __name__ == "__main__":
    main()