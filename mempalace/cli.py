"""
MemPalace CLI

Usage examples:
    mempalace init ~/projects/my_app
    mempalace mine ~/projects/my_app
    mempalace mine ~/chats/claude-sessions --mode convos
    mempalace search "why did we switch to GraphQL"
    mempalace wake-up
    mempalace status
    mempalace hook run --hook stop --harness claude-code     # 新增
    mempalace hook run --hook save --harness claude-code     # 新增
"""

import os
import sys
import argparse
from pathlib import Path

from .config import MempalaceConfig


def cmd_init(args):
    import json
    from pathlib import Path
    from .entity_detector import scan_for_detection, detect_entities, confirm_entities
    from .room_detector_local import detect_rooms_local

    print(f"\n  Scanning for entities in: {args.dir}")
    files = scan_for_detection(args.dir)
    if files:
        print(f"  Reading {len(files)} files...")
        detected = detect_entities(files)
        total = len(detected["people"]) + len(detected["projects"]) + len(detected["uncertain"])
        if total > 0:
            confirmed = confirm_entities(detected, yes=getattr(args, "yes", False))
            if confirmed["people"] or confirmed["projects"]:
                entities_path = Path(args.dir).expanduser().resolve() / "entities.json"
                with open(entities_path, "w") as f:
                    json.dump(confirmed, f, indent=2)
                print(f"  Entities saved: {entities_path}")
        else:
            print("  No entities detected — proceeding with directory-based rooms.")

    detect_rooms_local(project_dir=args.dir, yes=getattr(args, "yes", False))
    MempalaceConfig().init()


def cmd_mine(args):
    palace_path = os.path.expanduser(args.palace) if args.palace else MempalaceConfig().palace_path
    include_ignored = []
    for raw in args.include_ignored or []:
        include_ignored.extend(part.strip() for part in raw.split(",") if part.strip())

    if args.mode == "convos":
        from .convo_miner import mine_convos
        mine_convos(
            convo_dir=args.dir,
            palace_path=palace_path,
            wing=args.wing,
            agent=args.agent,
            limit=args.limit,
            dry_run=args.dry_run,
            extract_mode=args.extract,
        )
    else:
        from .miner import mine
        mine(
            project_dir=args.dir,
            palace_path=palace_path,
            wing_override=args.wing,
            agent=args.agent,
            limit=args.limit,
            dry_run=args.dry_run,
            respect_gitignore=not args.no_gitignore,
            include_ignored=include_ignored,
        )


def cmd_search(args):
    from .searcher import search, SearchError

    palace_path = os.path.expanduser(args.palace) if args.palace else MempalaceConfig().palace_path
    try:
        search(
            query=args.query,
            palace_path=palace_path,
            wing=args.wing,
            room=args.room,
            n_results=args.results,
        )
    except SearchError:
        sys.exit(1)


def cmd_wakeup(args):
    from .layers import MemoryStack

    palace_path = os.path.expanduser(args.palace) if args.palace else MempalaceConfig().palace_path
    stack = MemoryStack(palace_path=palace_path)
    text = stack.wake_up(wing=args.wing)
    tokens = len(text) // 4
    print(f"Wake-up text (~{tokens} tokens):")
    print("=" * 50)
    print(text)


def cmd_split(args):
    from .split_mega_files import main as split_main

    argv = ["--source", args.dir]
    if args.output_dir:
        argv += ["--output-dir", args.output_dir]
    if args.dry_run:
        argv.append("--dry-run")
    if args.min_sessions != 2:
        argv += ["--min-sessions", str(args.min_sessions)]

    old_argv = sys.argv
    sys.argv = ["mempalace split"] + argv
    try:
        split_main()
    finally:
        sys.argv = old_argv


def cmd_status(args):
    from .miner import status

    palace_path = os.path.expanduser(args.palace) if args.palace else MempalaceConfig().palace_path
    status(palace_path=palace_path)


def cmd_repair(args):
    """Rebuild palace vector index from SQLite metadata."""
    import chromadb
    import shutil

    palace_path = os.path.expanduser(args.palace) if args.palace else MempalaceConfig().palace_path

    if not os.path.isdir(palace_path):
        print(f"\n  No palace found at {palace_path}")
        return

    print(f"\n{'=' * 55}")
    print("  MemPalace Repair")
    print(f"{'=' * 55}\n")
    print(f"  Palace: {palace_path}")

    try:
        client = chromadb.PersistentClient(path=palace_path)
        col = client.get_collection("mempalace_drawers")
        total = col.count()
        print(f"  Drawers found: {total}")
    except Exception as e:
        print(f"  Error reading palace: {e}")
        print("  Cannot recover — palace may need to be re-mined from source files.")
        return

    if total == 0:
        print("  Nothing to repair.")
        return



# ====================== new Hook cmds ======================
def cmd_hook(args):
    """執行 Claude Code 等 harness 的 hook（save / stop / precompact）"""
    try:
        print(f"[MemPalace Hook] Running '{args.hook}' hook for harness: {args.harness}", file=sys.stderr)
        
        if args.hook == "stop":
            print("[MemPalace Hook] Stop hook executed - memory should be saved.", file=sys.stderr)
        elif args.hook == "save":
            print("[MemPalace Hook] Save hook executed.", file=sys.stderr)
        elif args.hook == "precompact":
            print("[MemPalace Hook] Precompact hook executed.", file=sys.stderr)
        
        sys.exit(0)
    except Exception as e:
        print(f"[MemPalace Hook] Error: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        prog="mempalace",
        description="MemPalace - Your personal AI long-term memory palace"
    )
    parser.add_argument("--palace", type=str, help="Path to memory palace (default from config)")

    subparsers = parser.add_subparsers(dest="command", required=True, help="Available commands")

    # init
    p_init = subparsers.add_parser("init", help="Initialize a new memory palace")
    p_init.add_argument("dir", type=str, help="Project directory")
    p_init.add_argument("--yes", action="store_true", help="Skip confirmation prompts")
    p_init.set_defaults(func=cmd_init)

    # mine
    p_mine = subparsers.add_parser("mine", help="Mine files into the memory palace")
    p_mine.add_argument("dir", nargs="?", type=str, default=".", help="Directory to mine")
    p_mine.add_argument("--mode", choices=["default", "convos"], default="default")
    p_mine.add_argument("--wing", type=str, help="Override wing name")
    p_mine.add_argument("--agent", type=str, default="unknown")
    p_mine.add_argument("--limit", type=int, default=None)
    p_mine.add_argument("--dry-run", action="store_true")
    p_mine.add_argument("--no-gitignore", action="store_true")
    p_mine.add_argument("--include-ignored", action="append", default=[])
    p_mine.add_argument("--extract", choices=["raw", "structured"], default="raw")
    p_mine.set_defaults(func=cmd_mine)

    # search
    p_search = subparsers.add_parser("search", help="Search the memory palace")
    p_search.add_argument("query", type=str)
    p_search.add_argument("--wing", type=str)
    p_search.add_argument("--room", type=str)
    p_search.add_argument("--results", type=int, default=10)
    p_search.set_defaults(func=cmd_search)

    # wake-up
    p_wakeup = subparsers.add_parser("wake-up", help="Show wake-up context")
    p_wakeup.add_argument("--wing", type=str)
    p_wakeup.set_defaults(func=cmd_wakeup)

    # split
    p_split = subparsers.add_parser("split", help="Split mega conversation files")
    p_split.add_argument("--dir", required=True)
    p_split.add_argument("--output-dir", type=str)
    p_split.add_argument("--dry-run", action="store_true")
    p_split.add_argument("--min-sessions", type=int, default=2)
    p_split.set_defaults(func=cmd_split)

    # status
    p_status = subparsers.add_parser("status", help="Show palace status")
    p_status.set_defaults(func=cmd_status)

    # repair
    p_repair = subparsers.add_parser("repair", help="Repair / rebuild vector index")
    p_repair.set_defaults(func=cmd_repair)

    # ====================== add hook cmds ======================
    p_hook = subparsers.add_parser("hook", help="Run hooks for external tools (Claude Code, etc.)")
    hook_sub = p_hook.add_subparsers(dest="hook_action", required=True)

    p_run = hook_sub.add_parser("run", help="Execute a hook")
    p_run.add_argument("--hook", choices=["save", "stop", "precompact"], required=True,
                      help="Type of hook to run")
    p_run.add_argument("--harness", default="claude-code",
                      help="Which tool is calling the hook (claude-code, cursor, etc.)")
    p_run.set_defaults(func=cmd_hook)

    args = parser.parse_args()

    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()