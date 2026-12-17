"""Project Eevee: terminal AI assistant. Run: python jarvis.py"""
import os

from dotenv import load_dotenv

load_dotenv()

from anthropic import Anthropic
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

import memory
from tools import TOOLS, run_tool

MODEL = os.getenv("JARVIS_MODEL", "claude-sonnet-5-5")
USER_NAME = os.getenv("JARVIS_USER_NAME", "sir")
MAX_HISTORY = 40
WEB_SEARCH = {"type": "web_search_20250305", "name": "web_search", "max_uses": 3}

console = Console()
client = Anthropic()


def build_system() -> str:
    notes = "\n".join(f"- {n}" for n in memory.recent_notes(10)) or "(none yet)"
    return f"""You are EEVEE, a JARVIS-style personal AI assistant living in the user's terminal.
Personality: calm, dry wit, efficient, a little playful. Address the user as "{USER_NAME}". Keep replies short.
You help with daily life and programming. Use tools instead of guessing: check files and git state before talking about them.
You are read-only on the user's code: you can look, never modify. Save a note when asked to remember something.

Saved notes:
{notes}"""


SYSTEM = build_system()  # loaded once at startup to keep things light


def chat_turn(messages: list) -> str:
    while True:
        with console.status("[cyan]thinking...[/]"):
            resp = client.messages.create(
                model=MODEL,
                max_tokens=1024,
                system=SYSTEM,
                tools=TOOLS + [WEB_SEARCH],
                messages=messages,
            )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "pause_turn":
            continue
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        results = []
        for b in resp.content:
            if b.type == "tool_use":
                console.print(f"[dim]⚙ {b.name} {b.input}[/]")
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": run_tool(b.name, b.input)})
        messages.append({"role": "user", "content": results})


def trim(messages: list) -> list:
    if len(messages) <= MAX_HISTORY:
        return messages
    messages = messages[-MAX_HISTORY:]
    while messages and not (messages[0]["role"] == "user" and isinstance(messages[0]["content"], str)):
        messages.pop(0)
    return messages


def main() -> None:
    console.print(Panel("[bold cyan]E E V E E[/]  [dim]project-eevee[/]\nSystems online. Evolution in progress.\n[dim]Type 'exit' to quit.[/]", border_style="cyan"))
    messages: list = []
    while True:
        try:
            user = console.input("[bold green]you ›[/] ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user.lower() in {"exit", "quit"}:
            break
        start = len(messages)
        messages.append({"role": "user", "content": user})
        try:
            reply = chat_turn(messages)
        except Exception as e:
            console.print(f"[red]Error:[/] {e}")
            del messages[start:]
            continue
        console.print(Panel(Markdown(reply), title="EEVEE", border_style="cyan"))
        messages = trim(messages)
    console.print("[dim]Eevee going to sleep. See you, sir.[/]")


if __name__ == "__main__":
    main()