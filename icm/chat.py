"""Interactive terminal interface: type `icm` and talk to the loaded model."""
import os
import sys

import httpx

from . import __version__
from .config import Settings
from .control import ModelControl, bar
from .core import ICM
from .engines.compression import THINK
from .i18n import HELP, language, set_language, t

LOGO = (" ████   ████  █   █",
        "  ██   █      ██ ██",
        "  ██   █      █ █ █",
        "  ██   █      █   █",
        " ████   ████  █   █")

COMMANDS = ("memory", "remember", "forget", "restore", "done", "update", "history",
            "dedupe", "models", "model", "context", "stats", "doctor", "lang")


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def current_model(icm):
    """(model key, context length) of the loaded model, or (None, None)."""
    try:
        control = ModelControl(icm.llm)
        found = control.loaded(control.models())
    except (httpx.HTTPError, KeyError, ValueError):
        return None, None
    return (found[0]["key"], found[1]) if found else (None, None)


def header(icm) -> None:
    print()
    for number, line in enumerate(LOGO):
        version = f"   v{__version__}" if number == len(LOGO) - 1 else ""
        print(paint(line, "38;5;208") + version)
    model, length = current_model(icm)
    print("\n" + (t("Model: {} · context: {}").format(model, length) if model else
                  t("No model. Start the LM Studio server, then /model")))
    try:
        control = ModelControl(icm.llm)
        count = sum(len(m.get("loaded_instances") or []) for m in control.models())
    except (httpx.HTTPError, KeyError, ValueError):
        count = 0
    if count > 1:
        print(paint(t("Warning: {} models are loaded at once and share memory. "
                      "Use /model to keep only one.").format(count), "33"))
    print(paint(t("/help commands · /exit quit"), "90") + "\n")


def command(line: str) -> None:
    """Run a slash command through the same code as `icm <command>`."""
    from .cli import main

    name, _, rest = line[1:].partition(" ")
    if name not in COMMANDS:
        print(t("Unknown command /{}. See /help").format(name))
        return
    # Free text stays one argument; ids and options are split.
    if name in ("remember", "memory"):
        args = [name] + ([rest] if rest else [])
    elif name == "update":
        args = [name, *rest.split(" ", 1)] if rest else [name]
    else:
        args = [name, *rest.split()]
    try:
        main(args)
    except SystemExit as exc:  # argparse and our own messages must not end the chat
        if isinstance(exc.code, str):
            print(exc.code)
    except (ValueError, httpx.HTTPError) as exc:
        print(exc)


def answer(icm, history: list[dict]) -> None:
    model, _ = current_model(icm)
    icm.refresh_context(model)
    result = icm.build_context(history)
    text, thinking = "", False
    try:
        extra = {"model": model} if model else {}
        for kind, piece in icm.llm.stream(result.messages, **extra):
            if kind == "reasoning":
                if not thinking:
                    print(paint(t("thinking..."), "90"), flush=True)
                    thinking = True
                continue
            text += piece
            print(piece, end="", flush=True)
    except KeyboardInterrupt:
        print(paint(t(" [stopped]"), "90"), end="")
    finally:
        if text:
            history.append({"role": "assistant", "content": THINK.sub("", text)})
    print()
    icm.store.record_usage(result.estimated_tokens, result.saved_tokens)
    notes = [f"{t('request')} {bar(result.estimated_tokens, icm.settings.context_limit, 10)}"]
    if result.memory_ids:
        notes.append(t("memory") + " " + " ".join(f"#{i}" for i in result.memory_ids))
    if result.saved_tokens:
        notes.append(f"{t('saved')} {result.saved_tokens}")
    print(paint(" · ".join(notes), "90") + "\n")


def run() -> None:
    if os.name == "nt":
        os.system("")  # turns on ANSI colours in the Windows console
    sys.stdout.reconfigure(errors="replace")
    icm = ICM(settings=Settings.from_env())
    set_language(icm.settings.language)
    header(icm)
    history: list[dict] = []
    while True:
        try:
            line = input(paint("> ", "38;5;208")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line in ("/exit", "/quit"):
            return
        if line == "/help":
            print(HELP[language()])
        elif line == "/clear":
            history.clear()
            print(t("New conversation."))
        elif line.startswith("/"):
            command(line)
            icm = ICM(settings=Settings.from_env())  # a command may change settings
        else:
            history.append({"role": "user", "content": line})
            try:
                answer(icm, history)
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                print(t("Error: {}").format(exc))
                if history and history[-1]["role"] == "user":
                    history.pop()
