import argparse
import logging

import httpx
import uvicorn

from .config import Settings
from .core import ICM
from .proxy import create_app


def main():
    parser = argparse.ArgumentParser(prog="icm")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create the database")
    sub.add_parser("doctor", help="check the LM Studio connection")
    sub.add_parser("proxy", help="run the proxy and dashboard")
    sub.add_parser("stats", help="show token savings")
    add = sub.add_parser("remember", help="save a fact to long-term memory")
    add.add_argument("text")
    add.add_argument("--category", default="general")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = Settings.from_env()
    icm = ICM(settings=settings)

    if args.command == "init":
        print(f"Database ready: {settings.db_path}")
    elif args.command == "remember":
        print("Saved, id", icm.add_memory(args.text, args.category))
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
        print(f"Base URL for your client: {url}/v1\nDashboard: {url}")
        uvicorn.run(create_app(icm), host=settings.proxy_host, port=settings.proxy_port)


if __name__ == "__main__":
    main()
