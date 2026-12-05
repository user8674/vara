"""Tests for the simulation step loop and scripted chess match execution."""

from __future__ import annotations

import time
from pathlib import Path

from vara.adapter import ScriptedAdapter
from vara.chess_match import create_chess_match, default_chess_script
from vara.engine import Engine
from vara.models import (
    ActorReply,
    AdjudicatorReply,
    Attempt,
    BookItem,
    CommitRecord,
    EntityChange,
    RuledBookItem,
    RuledEvent,
    RuledPerception,
)
from vara.state import WorldState
from vara.store import Store, new_id


def test_default_chess_script_advances_through_break_and_return(tmp_path: Path) -> None:
    log_path = tmp_path / "match.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        engine = Engine(store, default_chess_script())
        results = engine.run(max_steps=5)

        assert len(results) == 5
        assert [res.sim_time for res in results] == [0, 5, 25, 35, 85]

        state = WorldState(store)
        board = state.get_entity("chessboard")
        elena = state.get_entity("elena")
        assert board is not None
        assert board.state["moves"] == ["e4", "c5"]
        assert board.state["turn"] == "white"
        assert elena is not None
        assert elena.location_id == "club_room"
        assert len(state.list_events()) == 6


def test_engine_asks_all_due_actors_and_records_calls(tmp_path: Path) -> None:
    log_path = tmp_path / "calls.jsonl"
    adapter = ScriptedAdapter(
        actor_replies={
            "elena": [
                ActorReply(
                    attempts=[Attempt(kind="speech", text="Shall we begin?", target_id="marcus")],
                    next_wake_in=10,
                )
            ],
            "marcus": [
                ActorReply(
                    attempts=[
                        Attempt(kind="speech", text="Whenever you are ready.", target_id="elena")
                    ],
                    next_wake_in=10,
                )
            ],
        },
        adjudicator_replies=[
            AdjudicatorReply(
                events=[
                    RuledEvent(
                        kind="speech",
                        actor_id="elena",
                        content="Shall we begin?",
                        perceptions=[
                            RuledPerception(actor_id="elena", deliver_at=0),
                            RuledPerception(actor_id="marcus", deliver_at=0),
                        ],
                    )
                ],
                book_items=[RuledBookItem(actor_id="elena", kind="check", due_in=30)],
            )
        ],
    )

    with Store(log_path) as store:
        create_chess_match(store)
        store.append_commit(
            CommitRecord(
                seq=store.next_seq(),
                step=0,
                sim_time=0,
                kind="genesis",
                recorded_at=time.time(),
                book_items_added=[
                    BookItem(id=new_id("due"), due_at=0, kind="turn", actor_id="marcus")
                ],
            )
        )
        engine = Engine(store, adapter)
        result = engine.step()

        assert result is not None
        assert result.asked_actors == ["elena", "marcus"]
        assert result.events_created == 1
        assert result.perceptions_created == 2
        assert result.book_items_created == 3

        calls = store.fetch_calls()
        assert [(c.role, c.actor_id) for c in calls] == [
            ("actor", "elena"),
            ("actor", "marcus"),
            ("adjudicator", None),
        ]


def test_engine_respects_until_sim_time_bound(tmp_path: Path) -> None:
    log_path = tmp_path / "bounded.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        engine = Engine(store, default_chess_script())
        results = engine.run(until_sim_time=30)

        assert [res.sim_time for res in results] == [0, 5, 25]
        state = WorldState(store)
        elena = state.get_entity("elena")
        assert elena is not None
        assert elena.location_id == "hallway"


def test_entity_change_merges_into_existing_entity(tmp_path: Path) -> None:
    log_path = tmp_path / "patch.jsonl"
    adapter = ScriptedAdapter(
        actor_replies={"elena": [ActorReply()], "marcus": [ActorReply()]},
        adjudicator_replies=[
            AdjudicatorReply(
                events=[
                    RuledEvent(
                        kind="system",
                        content="Clock paused by arbiter.",
                        entity_changes=[
                            EntityChange(
                                entity_id="chess_clock",
                                state_patch={"paused": True},
                            )
                        ],
                    )
                ]
            )
        ],
    )

    with Store(log_path) as store:
        create_chess_match(store)
        engine = Engine(store, adapter)
        engine.step()

        clock = WorldState(store).get_entity("chess_clock")
        assert clock is not None
        assert clock.state["paused"] is True
        assert clock.state["white_remaining"] == 1800
