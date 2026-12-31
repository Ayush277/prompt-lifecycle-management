"""Command line: python -m plm <command>. Run it with --help to see every command."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import MODEL, lifecycle, load_examples
from .llm import LLMUnavailable


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m plm", description="Prompt Lifecycle Management")
    parser.add_argument("--db", help="database file (default: plm.db)")
    parser.add_argument("--model", default=MODEL)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="register the ten example prompts")
    commands.add_parser("list", help="show every prompt and its version in use")
    commands.add_parser("verify", help="check that no stored version or log entry was altered")
    serve = commands.add_parser("serve", help="start the web page")
    serve.add_argument("--port", type=int, default=8000)
    for name, text in (("history", "show the versions of a prompt"), ("log", "show the log of a prompt")):
        commands.add_parser(name, help=text).add_argument("prompt")
    submit = commands.add_parser("submit", help="commit a text file as a new version and check it")
    submit.add_argument("prompt")
    submit.add_argument("file", type=Path)
    restore = commands.add_parser("restore", help="restore an earlier version")
    restore.add_argument("prompt")
    restore.add_argument("version", type=int)
    restore.add_argument("--reason", required=True)
    for c in (submit, restore):
        c.add_argument("--author", required=True)
    args = parser.parse_args()

    if args.command == "serve":
        import uvicorn
        from .web import create_app
        uvicorn.run(create_app(lifecycle(args.db, args.model)), port=args.port, log_level="warning")
        return 0

    life = lifecycle(args.db, args.model)
    store = life.repository
    if args.command == "setup":
        print("Registered:", ", ".join(load_examples(life)))
    elif args.command == "list":
        for p in store.prompts():
            print(f"{p['name']:<20} v{p['approved']:<4} {p['purpose']}")
    elif args.command == "history":
        for v in store.versions(args.prompt):
            print(f"v{v['number']:<3} {v['status']:<12} {v['created_at']}  {v['author']:<10} {v['sha256'][:12]}  {v['note']}")
    elif args.command == "log":
        for e in store.events(args.prompt):
            print(f"{e['seq']:<4} {e['at']}  {e['actor']:<8} {e['action']:<12} v{e['number']:<3} {e['hash'][:12]}  {e['detail'].get('reason') or e['detail'].get('decision') or ''}")
    elif args.command == "submit":
        r = life.submit(args.prompt, args.file.read_text().strip(), args.author)
        print(f"v{r['number']}  {r['decision']}: {r['reason']}")
    elif args.command == "restore":
        print(f"v{life.restore(args.prompt, args.version, args.author, args.reason)} is now in use (same text as v{args.version})")
    elif args.command == "verify":
        problems = store.verify()
        print("\n".join(problems) or f"Log intact: {len(store.events())} entries checked")
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, ValueError, LLMUnavailable) as error:
        sys.exit(f"Error: {error.args[0]}")
