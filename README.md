# Vara

A compact, event-sourced simulation engine persisted as an append-only JSONL commit log.

Code keeps the books: commits, entities, events, perceptions, the schedule of due
items, and a separate operational call log. Adapters supply actor decisions and joint
step rulings.

## Layout

- `src/vara/models.py` — Typed domain records, commit/call records, actor replies, and step rulings.
- `src/vara/store.py` — Append-only JSONL commit log projected into in-memory collections.
- `src/vara/state.py` — Read-only `get_*` / `list_*` queries over current world state.
- `src/vara/adapter.py` — Adapter protocol, call logging wrapper, and deterministic `ScriptedAdapter`.
- `src/vara/projection.py` — Builds step views for actors and the adjudicator.
- `src/vara/engine.py` — Step loop advancing simulation time from the schedule book.
- `src/vara/chess_match.py` — Built-in two-player chess match scenario and scripted play sequence.
- `src/vara/cli.py` — Command-line interface (`vara new`, `run`, `log`, `book`).

## Quick Start

```sh
uv sync
uv run vara new match.jsonl
uv run vara run match.jsonl --steps 5
uv run vara log match.jsonl
uv run vara book match.jsonl
```

## Checks

```sh
uv run ruff check src tests
uv run mypy src tests
uv run pytest
```

## License

MIT — see [LICENSE](LICENSE).
