"""Tests for actor and adjudicator view projection helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from vara.chess_match import create_chess_match
from vara.projection import build_actor_view, build_adjudicator_view
from vara.state import WorldState
from vara.store import Store


def test_build_actor_view_contains_actor_and_sim_time(tmp_path: Path) -> None:
    log_path = tmp_path / "proj.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        state = WorldState(store)
        view = build_actor_view(state, "elena", sim_time=0)

        assert view["actor"]["id"] == "elena"
        assert view["sim_time"] == 0
        assert isinstance(view["entities"], list)
        assert view["perceived_events"] == []


def test_build_actor_view_raises_for_unknown_actor(tmp_path: Path) -> None:
    log_path = tmp_path / "proj_err.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        state = WorldState(store)
        with pytest.raises(ValueError, match="Unknown actor entity"):
            build_actor_view(state, "nobody", sim_time=0)


def test_build_adjudicator_view_includes_due_items_and_attempts(tmp_path: Path) -> None:
    log_path = tmp_path / "adj.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        state = WorldState(store)
        due = state.list_pending_book_items(due_at=0)
        attempts = [{"id": "a1", "actor_id": "elena", "kind": "speech", "text": "Hello."}]
        view = build_adjudicator_view(
            state,
            step=1,
            sim_time=0,
            due_book_items=due,
            attempts=attempts,
        )

        assert view["step"] == 1
        assert view["sim_time"] == 0
        assert len(view["due_book_items"]) == 1
        assert view["attempts"] == attempts
