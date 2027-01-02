import argparse
import logging
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import httpx
import uvicorn

from .chat import run as run_chat
from .config import Settings, home, save_env
from .control import ModelControl, bar
from .core import ICM
from .i18n import LANGUAGES, language, set_language, t
from .memory import MemoryType
from .memory.consolidation import find_duplicates
from .proxy import create_app


def import_old(source: str) -> None:
    """Copy memory and settings from a folder of an earlier version."""
    old = Path(source)
    database = old / "data" / "icm.sqlite3"
    if not database.is_file():
        raise SystemExit(t("No memory found: {}").format(database))
    home().mkdir(parents=True, exist_ok=True)
    if (old / ".env").is_file() and not (home() / ".env").exists():
        shutil.copyfile(old / ".env", home() / ".env")
    target = Path(Settings.from_env().resolved_db_path())
    if target.exists() and ICM(str(target)).memory.list(include_inactive=True):
        raise SystemExit(t("Memory already exists, nothing overwritten: {}").format(target))
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
    print(t("Memory copied to {}").format(target))


SAFE_CONTEXT = 16384


def manage_models(icm, args) -> None:
    control = ModelControl(icm.llm)
    try:
        models = control.models()
    except httpx.HTTPError as exc:
        raise SystemExit(t("No connection to LM Studio: {}").format(exc)) from None
    current = control.loaded(models)

    def show():
        for number, model in enumerate(models, 1):
            mark = "*" if model.get("loaded_instances") else " "
            limit = t("(max context {})").format(model.get("max_context_length") or "?")
            print(f"{mark}{number:>3}  {model['key']}  {limit}")

    if args.command == "models":
        show()
        return
    if args.command == "model":
        choice = args.name
        if not choice:
            show()
            choice = input(t("Number (Enter = cancel): ")).strip()
        if not choice:
            return
        if choice.isdigit() and 1 <= int(choice) <= len(models):
            model = models[int(choice) - 1]
        else:
            model = next((m for m in models if m["key"] == choice), None)
        if model is None:
            raise SystemExit(t("No such model: {}").format(choice))
        # Never carry a huge context over to another model: it may not fit in memory.
        maximum = model.get("max_context_length")
        length = min(current[1] if current else SAFE_CONTEXT, SAFE_CONTEXT, maximum or SAFE_CONTEXT)
        answer = input(t("Context size for this model [{}]: ").format(length)).strip()
        if answer:
            new = int(answer) if answer.isdigit() else 0
            if new < 512 or (maximum and new > maximum):
                raise SystemExit(t("Size must be from 512 to {}.").format(maximum or t("the model maximum")))
            length = new
    else:  # context
        if current is None:
            raise SystemExit(t("No model is loaded. Run: icm model"))
        model, length = current
        print(t("Model: {}").format(model["key"]))
        print(t("Last request:"), bar(icm.store.last_input_tokens(), length))
        maximum = model.get("max_context_length")
        new = args.size
        if new is None:
            if input(t("Change the context size? [y/N] ")).strip().lower() not in ("y", "yes", "д", "да"):
                return
            answer = input(t("New size (maximum {}): ").format(maximum or t("unknown"))).strip()
            new = int(answer) if answer.isdigit() else 0
        if new < 512 or (maximum and new > maximum):
            raise SystemExit(t("Size must be from 512 to {}.").format(maximum or t("the model maximum")))
        length = new
    print(t("Loading {} with context {}, this can take a while...").format(model["key"], length))
    try:
        control.switch(model["key"], length)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
    save_env("ICM_CONTEXT_LIMIT", length)
    print(t("Done."))


def main(argv: list[str] | None = None):
    set_language(Settings.from_env().language)
    parser = argparse.ArgumentParser(prog="icm")
    sub = parser.add_subparsers(dest="command")
    init = sub.add_parser("init", help=t("create the database"))
    init.add_argument("--from", dest="source", metavar="FOLDER", help=t("copy memory from an old version"))
    sub.add_parser("doctor", help=t("check the LM Studio connection"))
    sub.add_parser("proxy", help=t("run the proxy"))
    sub.add_parser("stats", help=t("show token savings"))
    add = sub.add_parser("remember", help=t("save a fact to long-term memory"))
    add.add_argument("text")
    add.add_argument("--category", default="general")
    add.add_argument("--type", default="fact", choices=[t.value for t in MemoryType])
    add.add_argument("--days", type=float, help=t("forget automatically after N days"))
    show = sub.add_parser("memory", help=t("show what is in long-term memory"))
    show.add_argument("query", nargs="?", help=t("search text; omit to list everything"))
    show.add_argument("--type", choices=[t.value for t in MemoryType])
    show.add_argument("--limit", type=int, default=50)
    show.add_argument("--all", action="store_true", help=t("include done, archived, expired"))
    show.add_argument("--since", type=float, metavar="DAYS", help=t("created in the last N days"))
    forget = sub.add_parser("forget", help=t("move memories to the archive"))
    forget.add_argument("ids", type=int, nargs="+")
    forget.add_argument("--permanent", action="store_true", help=t("delete for good"))
    for name, text in (("restore", "bring memories back"), ("done", "mark tasks as done")):
        sub.add_parser(name, help=t(text)).add_argument("ids", type=int, nargs="+")
    update = sub.add_parser("update", help=t("change a memory, keeping the old value"))
    update.add_argument("id", type=int)
    update.add_argument("text")
    sub.add_parser("history", help=t("show old values of a memory")).add_argument("id", type=int)
    dedupe = sub.add_parser("dedupe", help=t("merge duplicate memories"))
    dedupe.add_argument("--yes", action="store_true", help=t("do not ask"))
    sub.add_parser("models", help=t("list the models in LM Studio"))
    sub.add_parser("model", help=t("choose and load a model")).add_argument("name", nargs="?", help=t("number or name"))
    sub.add_parser("context", help=t("show and change the context size")).add_argument("size", nargs="?", type=int)
    sub.add_parser("lang", help=t("choose the language")).add_argument("code", choices=LANGUAGES, nargs="?")
    args = parser.parse_args(argv)

    if args.command is None:
        if sys.stdin.isatty():
            run_chat()
        else:
            parser.print_help()
        return
    if args.command == "lang":
        if args.code:
            save_env("ICM_LANGUAGE", args.code)
            set_language(args.code)
        print(t("Language: {}").format(language()))
        return
    if args.command == "init" and args.source:
        import_old(args.source)
        return

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings.from_env()
    icm = ICM(settings=settings)

    if args.command in ("models", "model", "context"):
        manage_models(icm, args)
    elif args.command == "init":
        print(t("Database ready: {}").format(settings.resolved_db_path()))
    elif args.command == "remember":
        new_id = icm.add_memory(args.text, args.category, type=args.type, days=args.days)
        print(t("Saved, id {}").format(new_id))
        for other in icm.memory.similar(args.text, exclude_id=new_id):
            print(t("Warning: similar to #{}: {}").format(other.id, other.content))
            print(t("  If it replaces the old one: icm forget {}").format(other.id))
    elif args.command == "memory":
        records = (icm.search_memory(args.query, args.limit, type=args.type,
                                     since_days=args.since) if args.query
                   else icm.memory.list(args.limit, args.type, args.all, args.since))
        for record in records:
            print(f"{record.id:>4}  {record.created_at[:10]}  {record.type:<9} {t('used')} {record.use_count:<4} {record.content}"
                  + (f"  [{record.status}]" if record.status != "active" else ""))
        if not records:
            print(t("Nothing found."))
    elif args.command in ("forget", "restore", "done"):
        if args.command == "forget":
            action, word = ((icm.store.delete_memory, "deleted") if args.permanent
                            else (icm.store.archive, "archived"))
        elif args.command == "restore":
            action, word = icm.store.restore, "restored"
        else:
            action, word = icm.store.complete, "done"
        for memory_id in args.ids:
            print(f"{memory_id}: {t(word) if action(memory_id) else t('nothing to change')}")
    elif args.command == "update":
        done = icm.memory.update(args.id, args.text)
        print(f"{args.id}: {t('updated') if done else t('nothing to change')}")
    elif args.command == "history":
        rows = icm.store.history(args.id)
        for row in rows:
            until = t("until {}").format(row["changed_at"][:16])
            print(f"{until}  {row['content']}")
        if not rows:
            print(t("No earlier versions."))
    elif args.command == "dedupe":
        groups = find_duplicates(icm.memory.list(limit=100_000))
        if not groups:
            print(t("No duplicates."))
            return
        for keeper, extras in groups:
            print(t("keep    #{}: {}").format(keeper.id, keeper.content))
            for record in extras:
                print(t("archive #{}: {}").format(record.id, record.content))
        if args.yes or input(t("Merge? [y/N] ")).strip().lower() in ("y", "yes", "д", "да"):
            for keeper, extras in groups:
                icm.store.merge(keeper.id, [r.id for r in extras])
            print(t("Merged. Undo one with: icm restore ID"))
        else:
            print(t("Nothing changed."))
    elif args.command == "stats":
        print(t("Memories: {}\nRequests: {}\nTokens sent: {}\nTokens saved: {}").format(*icm.stats().values()))
    elif args.command == "doctor":
        icm.refresh_context()
        try:
            print(t("Models:"), ", ".join(icm.llm.list_models()) or t("none"))
        except httpx.HTTPError as exc:
            raise SystemExit(t("No connection to {}: {}").format(settings.base_url, exc))
        length = getattr(icm.llm, "loaded_context_length", lambda: None)()
        print(t("Loaded context length:"), length or t("unknown"))
        print("ICM_CONTEXT_LIMIT:", settings.context_limit)
        if length and settings.context_limit > length:
            print(t("WARNING: ICM_CONTEXT_LIMIT is larger than the model's context."))
    else:
        icm.refresh_context()
        url = f"http://{settings.proxy_host}:{settings.proxy_port}"
        print(t("Base URL for your client: {}/v1\nMemory and stats: icm memory, icm stats").format(url))
        uvicorn.run(create_app(icm), host=settings.proxy_host, port=settings.proxy_port)


if __name__ == "__main__":
    main()
