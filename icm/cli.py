import argparse
import logging

import httpx
import uvicorn

from .config import Settings
from .core import ICM
from .memory import MemoryType
from .memory.consolidation import find_duplicates
from .proxy import create_app


def main():
    parser = argparse.ArgumentParser(prog="icm-ctx")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create the database")
    sub.add_parser("doctor", help="check the LM Studio connection")
    sub.add_parser("proxy", help="run the proxy")
    sub.add_parser("stats", help="show token savings")
    add = sub.add_parser("remember", help="save a fact to long-term memory")
    add.add_argument("text")
    add.add_argument("--category", default="general")
    add.add_argument("--type", default="fact", choices=[t.value for t in MemoryType])
    add.add_argument("--days", type=float, help="forget automatically after N days")
    show = sub.add_parser("memory", help="show what is in long-term memory")
    show.add_argument("query", nargs="?", help="search text; omit to list everything")
    show.add_argument("--type", choices=[t.value for t in MemoryType])
    show.add_argument("--limit", type=int, default=50)
    show.add_argument("--all", action="store_true", help="include done, archived, expired")
    show.add_argument("--since", type=float, metavar="DAYS", help="created in the last N days")
    forget = sub.add_parser("forget", help="move memories to the archive")
    forget.add_argument("ids", type=int, nargs="+")
    forget.add_argument("--permanent", action="store_true", help="delete for good")
    for name, text in (("restore", "bring memories back"), ("done", "mark tasks as done")):
        sub.add_parser(name, help=text).add_argument("ids", type=int, nargs="+")
    update = sub.add_parser("update", help="change a memory, keeping the old value")
    update.add_argument("id", type=int)
    update.add_argument("text")
    sub.add_parser("history", help="show old values of a memory").add_argument("id", type=int)
    dedupe = sub.add_parser("dedupe", help="merge duplicate memories")
    dedupe.add_argument("--yes", action="store_true", help="do not ask")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings.from_env()
    icm = ICM(settings=settings)

    if args.command == "init":
        print(f"Database ready: {settings.db_path}")
    elif args.command == "remember":
        new_id = icm.add_memory(args.text, args.category, type=args.type, days=args.days)
        print("Saved, id", new_id)
        for other in icm.memory.similar(args.text, exclude_id=new_id):
            print(f"Warning: similar to #{other.id}: {other.content}")
            print(f"  If it replaces the old one: icm-ctx forget {other.id}")
    elif args.command == "memory":
        records = (icm.search_memory(args.query, args.limit, type=args.type,
                                     since_days=args.since) if args.query
                   else icm.memory.list(args.limit, args.type, args.all, args.since))
        for record in records:
            print(f"{record.id:>4}  {record.created_at[:10]}  {record.type:<9} used {record.use_count:<4} {record.content}"
                  + (f"  [{record.status}]" if record.status != "active" else ""))
        if not records:
            print("Nothing found.")
    elif args.command in ("forget", "restore", "done"):
        if args.command == "forget":
            action, word = ((icm.store.delete_memory, "deleted") if args.permanent
                            else (icm.store.archive, "archived"))
        elif args.command == "restore":
            action, word = icm.store.restore, "restored"
        else:
            action, word = icm.store.complete, "done"
        for memory_id in args.ids:
            print(f"{memory_id}: {word if action(memory_id) else 'nothing to change'}")
    elif args.command == "update":
        print(f"{args.id}: {'updated' if icm.memory.update(args.id, args.text) else 'nothing to change'}")
    elif args.command == "history":
        rows = icm.store.history(args.id)
        for row in rows:
            print(f"until {row['changed_at'][:16]}  {row['content']}")
        if not rows:
            print("No earlier versions.")
    elif args.command == "dedupe":
        groups = find_duplicates(icm.memory.list(limit=100_000))
        if not groups:
            print("No duplicates.")
            return
        for keeper, extras in groups:
            print(f"keep    #{keeper.id}: {keeper.content}")
            for record in extras:
                print(f"archive #{record.id}: {record.content}")
        if args.yes or input("Merge? [y/N] ").strip().lower() in ("y", "yes", "д", "да"):
            for keeper, extras in groups:
                icm.store.merge(keeper.id, [r.id for r in extras])
            print("Merged. Undo one with: icm-ctx restore ID")
        else:
            print("Nothing changed.")
    elif args.command == "stats":
        print(icm.stats())
    elif args.command == "doctor":
        try:
            print("Models:", ", ".join(icm.llm.list_models()) or "none")
        except httpx.HTTPError as exc:
            raise SystemExit(f"No connection to {settings.base_url}: {exc}")
        length = getattr(icm.llm, "loaded_context_length", lambda: None)()
        print("Loaded context length:", length or "unknown")
        print("ICM_CONTEXT_LIMIT:", settings.context_limit)
        if length and settings.context_limit > length:
            print("WARNING: ICM_CONTEXT_LIMIT is larger than the model's context.")
    else:
        url = f"http://{settings.proxy_host}:{settings.proxy_port}"
        print(f"Base URL for your client: {url}/v1\nMemory and stats: icm-ctx memory, icm-ctx stats")
        uvicorn.run(create_app(icm), host=settings.proxy_host, port=settings.proxy_port)


if __name__ == "__main__":
    main()
