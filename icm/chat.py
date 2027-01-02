"""Interactive terminal interface: type `icm` and talk to the loaded model."""
import os
import sys

import httpx

from . import __version__
from .config import Settings, save_env
from .control import ModelControl, bar
from .core import ICM
from .engines.compression import THINK
from .i18n import HELP, language, set_language, t
from .manual import compress
from .sessions import Sessions
from .summary import SummaryState

# Each version gets its own logo and colour.
LOGO = ("██╗ ██████╗███╗   ███╗",
        "██║██╔════╝████╗ ████║",
        "██║██║     ██╔████╔██║",
        "██║██║     ██║╚██╔╝██║",
        "██║╚██████╗██║ ╚═╝ ██║",
        "╚═╝ ╚═════╝╚═╝     ╚═╝")
ACCENT = "38;5;44"  # turquoise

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
        print(paint(line, ACCENT) + version)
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


def answer(icm, history: list[dict], state: SummaryState) -> None:
    model, _ = current_model(icm)
    icm.refresh_context(model)
    messages = history
    s = icm.settings
    if s.history_mode == "summary":
        if state.pending_turns(history, s.keep_recent_turns) >= s.summary_every:
            update_summary(icm, history, state, s.keep_recent_turns)
    if s.history_mode == "summary" or state.carried:
        messages = state.view(icm, history)
    result = icm.build_context(messages)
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


def chats(icm, rest: str, history: list[dict], chat_id: int | None) -> int | None:
    """/chat [new | N | delete N]. Returns the id of the active chat."""
    sessions = Sessions(icm.store)
    words = rest.split()
    if not words:
        rows = sessions.list()
        for row in rows:
            mark = "*" if row["id"] == chat_id else " "
            print(f"{mark}{row['id']:>3}  {row['updated_at'][:10]}  ({row['messages']})  {row['title']}")
        if not rows:
            print(t("No saved chats."))
        return chat_id
    if words == ["new"]:
        history.clear()
        print(t("New conversation."))
        return None
    if len(words) == 2 and words[0] == "delete" and words[1].isdigit():
        number = int(words[1])
        if not sessions.delete(number):
            print(t("No chat #{}.").format(number))
            return chat_id
        print(t("Chat #{} deleted.").format(number))
        if number == chat_id:
            history.clear()
            return None
        return chat_id
    if len(words) == 1 and words[0].isdigit():
        number = int(words[0])
        saved = sessions.messages(number)
        if not saved:
            print(t("No chat #{}.").format(number))
            return chat_id
        history[:] = saved
        for message in saved[-4:]:
            mark = "> " if message["role"] == "user" else ""
            print(mark + message["content"][:300])
        print(t("Chat #{} opened.").format(number))
        return number
    print("/chat [new | N | delete N]")
    return chat_id


def compress_command(icm, rest: str, history: list[dict]) -> None:
    """/compress [turns] | auto on|off | threshold N | status"""
    s, words = icm.settings, rest.split()
    if words[:1] == ["auto"] and words[1:] in (["on"], ["off"]):
        s.compression_enabled = words[1] == "on"
        save_env("ICM_COMPRESSION_ENABLED", "true" if s.compression_enabled else "false")
    elif words[:1] == ["threshold"] and len(words) == 2 and words[1].isdigit():
        s.compression_threshold = int(words[1])
        save_env("ICM_COMPRESSION_THRESHOLD", s.compression_threshold)
    elif words and words != ["status"] and not (len(words) == 1 and words[0].isdigit()):
        print("/compress [N] | auto on|off | threshold N | status")
        return
    if words and not words[0].isdigit():
        state = t("on") if s.compression_enabled else t("off")
        limit = s.compression_threshold or f"{int(s.compression_ratio * 100)}%"
        print(t("Auto compression: {}, threshold: {}").format(state, limit))
        return
    keep = max(1, int(words[0])) if words else s.keep_recent_turns
    print(paint(t("thinking..."), "90"), flush=True)
    icm.llm.model = current_model(icm)[0] or ""
    result = compress(icm, history, keep)
    if result is None:
        print(t("Nothing to compress: only {} turns or fewer.").format(keep))
        return
    shorter, summary = result
    before, after = icm.context.count(history), icm.context.count(shorter)
    print(paint(summary, "90"))
    print(t("Context: {} -> {} tokens").format(before, after))
    if after >= before:
        print(t("No gain, nothing changed."))
    elif input(t("Apply? [y/N] ")).strip().lower() in ("y", "yes", "д", "да"):
        history[:] = shorter
        print(t("Compressed. The saved chat is still complete."))
    else:
        print(t("Nothing changed."))


def update_summary(icm, history, state, keep: int) -> None:
    print(paint(t("updating the summary..."), "90"), flush=True)
    icm.llm.model = current_model(icm)[0] or ""
    spent = state.update(icm, history, keep)
    print(paint(t("Summary updated (cost about {} tokens).").format(spent) if spent
                else t("Summary not changed."), "90"))


def preserve(icm, history, state: SummaryState) -> SummaryState | None:
    """/clear --preserve. None means: keep the current conversation."""
    if not history:
        print(t("Nothing to preserve yet."))
        return None
    if state.current["covered"] < len(history):
        update_summary(icm, history, state, 0)
    if state.current["covered"] < len(history):
        print(t("Could not summarize, the conversation was not cleared."))
        return None
    return state.carry_over(history)


def summary_command(icm, rest: str, history, state: SummaryState, chat_id) -> None:
    """/summary [on|off|update|undo|reset]"""
    s = icm.settings
    if rest in ("on", "off"):
        s.history_mode = "summary" if rest == "on" else "standard"
        save_env("ICM_HISTORY_MODE", s.history_mode)
    elif rest == "update":
        update_summary(icm, history, state, 1)
    elif rest == "undo" and state.versions:
        state.versions.pop()
    elif rest == "reset":
        state.versions.clear()
    elif rest not in ("", "undo"):
        print("/summary [on|off|update|undo|reset]")
        return
    state.save(icm.store, chat_id)
    now = state.current
    print(t("Summary mode: {}").format(t("on") if s.history_mode == "summary" else t("off")))
    print(now["summary"] or t("No summary yet. It appears after {} messages, or run /summary update.")
          .format(s.keep_recent_turns + s.summary_every))
    for fact in now["facts"]:
        print(f"  - {fact}")


def run() -> None:
    if os.name == "nt":
        os.system("")  # turns on ANSI colours in the Windows console
    sys.stdout.reconfigure(errors="replace")
    icm = ICM(settings=Settings.from_env())
    set_language(icm.settings.language)
    header(icm)
    history: list[dict] = []
    chat_id: int | None = None  # saved after the first answer
    state = SummaryState()
    while True:
        try:
            line = input(paint("> ", ACCENT)).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line in ("/exit", "/quit"):
            return
        if line == "/help":
            print(HELP[language()])
        elif line == "/clear --preserve":
            carried = preserve(icm, history, state)
            if carried:
                history.clear()
                chat_id, state = None, carried
                print(t("New conversation. The model keeps notes about the previous one."))
        elif line == "/clear":
            history.clear()
            chat_id, state = None, SummaryState()
            print(t("New conversation."))
        elif line == "/chat" or line.startswith("/chat "):
            previous = chat_id
            chat_id = chats(icm, line[5:], history, chat_id)
            if chat_id != previous or line.split()[1:] == ["new"]:
                state = SummaryState.load(icm.store, chat_id)
        elif line == "/summary" or line.startswith("/summary "):
            summary_command(icm, line[8:].strip(), history, state, chat_id)
        elif line == "/compress" or line.startswith("/compress "):
            rest = line[9:].strip()
            if icm.settings.history_mode == "summary" and (not rest or rest.isdigit()):
                print(t("Summary mode is on: use /summary update."))
            else:
                compress_command(icm, rest, history)
        elif line.startswith("/"):
            command(line)
            icm = ICM(settings=Settings.from_env())  # a command may change settings
        else:
            history.append({"role": "user", "content": line})
            try:
                answer(icm, history, state)
                if history[-1]["role"] == "assistant":
                    chat_id = Sessions(icm.store).save(chat_id, history[-2:])
                    state.save(icm.store, chat_id)
                else:
                    history.pop()  # stopped before the model wrote anything
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                print(t("Error: {}").format(exc))
                if history and history[-1]["role"] == "user":
                    history.pop()
