"""Command-line interface for creating, running, and inspecting Vara records."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from vara.chess_match import create_chess_match, default_chess_script
from vara.engine import Engine
from vara.state import WorldState
from vara.store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vara", description="Vara simulation CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_new = sub.add_parser("new", help="Create a new two-player chess match log.")
    p_new.add_argument("log", type=Path, help="Path to the JSONL world log file.")
    p_new.add_argument("--force", action="store_true", help="Overwrite an existing file.")

    p_run = sub.add_parser("run", help="Advance the simulation using the scripted adapter.")
    p_run.add_argument("log", type=Path, help="Path to the JSONL world log file.")
    p_run.add_argument("--steps", type=int, default=None, help="Maximum number of steps to run.")
    p_run.add_argument("--until", type=int, default=None, help="Stop once sim_time exceeds value.")

    p_log = sub.add_parser("log", help="Display committed events in chronological order.")
    p_log.add_argument("log", type=Path, help="Path to the JSONL world log file.")
    p_log.add_argument("--limit", type=int, default=None, help="Maximum events to show.")

    p_book = sub.add_parser("book", help="Display scheduled items in the book.")
    p_book.add_argument("log", type=Path, help="Path to the JSONL world log file.")
    p_book.add_argument("--all", action="store_true", help="Include completed items.")

    return parser


def cmd_new(log_path: Path, force: bool) -> int:
    calls_path = log_path.with_suffix(".calls.jsonl")
    if log_path.exists():
        if not force:
            print(
                f"World log already exists: {log_path} (use --force to overwrite)",
                file=sys.stderr,
            )
            return 1
        log_path.unlink()
        if calls_path.exists():
            calls_path.unlink()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with Store(log_path) as store:
        seq = create_chess_match(store)
    print(f"Created chess match at {log_path} (genesis seq={seq})")
    return 0


def cmd_run(log_path: Path, steps: int | None, until: int | None) -> int:
    if not log_path.exists():
        print(f"World log not found: {log_path}", file=sys.stderr)
        return 1
    with Store(log_path) as store:
        engine = Engine(store, default_chess_script())
        results = engine.run(max_steps=steps, until_sim_time=until)
    print(f"Ran {len(results)} step(s).")
    for res in results:
        actors = ", ".join(res.asked_actors) if res.asked_actors else "none"
        print(
            f"  step={res.step} t={res.sim_time}s actors=[{actors}] "
            f"events={res.events_created} perceptions={res.perceptions_created}"
        )
    return 0


def cmd_log(log_path: Path, limit: int | None) -> int:
    if not log_path.exists():
        print(f"World log not found: {log_path}", file=sys.stderr)
        return 1
    with Store(log_path) as store:
        state = WorldState(store)
        events = state.list_events(limit=limit)
    if not events:
        print("No events recorded.")
        return 0
    for ev in events:
        actor = ev.actor_id or "world"
        print(f"[step {ev.step} | t={ev.sim_time:>4}s] ({ev.kind}) {actor}: {ev.content}")
    return 0


def cmd_book(log_path: Path, include_all: bool) -> int:
    if not log_path.exists():
        print(f"World log not found: {log_path}", file=sys.stderr)
        return 1
    with Store(log_path) as store:
        state = WorldState(store)
        items = state.list_all_book_items() if include_all else state.list_pending_book_items()
    if not items:
        print("No book items.")
        return 0
    for item in items:
        actor = item.actor_id or "-"
        print(
            f"t={item.due_at:>4}s  {item.status:<7}  {item.kind:<10}  "
            f"actor={actor}  id={item.id}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "new":
        return cmd_new(args.log, args.force)
    if args.command == "run":
        return cmd_run(args.log, args.steps, args.until)
    if args.command == "log":
        return cmd_log(args.log, args.limit)
    if args.command == "book":
        return cmd_book(args.log, args.all)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
