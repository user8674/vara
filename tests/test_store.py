"""Tests for the append-only JSONL commit log and world state queries."""

from __future__ import annotations

import time
from pathlib import Path

from vara.chess_match import create_chess_match
from vara.models import CommitRecord, Entity, Event, Perception
from vara.state import WorldState
from vara.store import Store, new_id


def test_genesis_seeds_expected_entities_and_book(tmp_path: Path) -> None:
    log_path = tmp_path / "match.jsonl"
    with Store(log_path) as store:
        seq = create_chess_match(store)
        state = WorldState(store)

        assert seq == 1
        assert state.get_current_step() == 0
        assert state.get_current_sim_time() == 0
        assert state.get_next_due_time() == 0

        ids = [entity.id for entity in state.list_entities()]
        assert ids == [
            "chess_clock",
            "chessboard",
            "club_room",
            "coffee_station",
            "elena",
            "hallway",
            "marcus",
        ]

        due_items = state.list_pending_book_items(due_at=0)
        assert [item.actor_id for item in due_items] == ["elena"]
        all_pending = state.list_pending_book_items()
        assert [(item.actor_id, item.due_at) for item in all_pending] == [
            ("elena", 0),
            ("marcus", 5),
        ]


def test_append_commit_updates_entity_and_replays_on_reopen(tmp_path: Path) -> None:
    log_path = tmp_path / "replay.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        commit = CommitRecord(
            seq=store.next_seq(),
            step=1,
            sim_time=10,
            kind="step",
            recorded_at=time.time(),
            entities_upserted=[
                Entity(
                    id="elena",
                    name="Elena",
                    kind="actor",
                    location_id="hallway",
                    state={"side": "white", "posture": "standing"},
                )
            ],
        )
        store.append_commit(commit)

    with Store(log_path) as reopened:
        state = WorldState(reopened)
        assert state.get_current_step() == 1
        assert state.get_current_sim_time() == 10
        elena = state.get_entity("elena")
        assert elena is not None
        assert elena.location_id == "hallway"
        assert elena.state["posture"] == "standing"
        assert [e.id for e in state.list_entities_in("hallway")] == ["coffee_station", "elena"]


def test_fetch_entity_returns_defensive_copy(tmp_path: Path) -> None:
    log_path = tmp_path / "copy.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        elena = store.fetch_entity("elena")
        assert elena is not None
        elena.location_id = "hallway"
        elena.state["posture"] = "standing"

        fresh = store.fetch_entity("elena")
        assert fresh is not None
        assert fresh.location_id == "club_room"
        assert fresh.state["posture"] == "seated"


def test_perceptions_delivery_marking_persists_across_commits(tmp_path: Path) -> None:
    log_path = tmp_path / "perceptions.jsonl"
    with Store(log_path) as store:
        create_chess_match(store)
        ev = Event(
            id=new_id("evt"),
            seq=2,
            step=1,
            sim_time=10,
            kind="move",
            actor_id="marcus",
            content="Plays c5.",
        )
        perc = Perception(
            id=new_id("prc"),
            event_id=ev.id,
            actor_id="elena",
            deliver_at=15,
            account="A muffled click from the room.",
            delivered=False,
        )
        store.append_commit(
            CommitRecord(
                seq=2,
                step=1,
                sim_time=10,
                kind="step",
                recorded_at=time.time(),
                events_added=[ev],
                perceptions_added=[perc],
            )
        )

        due_ids = store.fetch_due_perception_ids(15)
        assert due_ids == [perc.id]

        store.append_commit(
            CommitRecord(
                seq=3,
                step=2,
                sim_time=15,
                kind="step",
                recorded_at=time.time(),
                delivered_perception_ids=due_ids,
            )
        )

    with Store(log_path) as reopened:
        perceptions = reopened.fetch_perceptions_for_actor("elena")
        assert len(perceptions) == 1
        assert perceptions[0].delivered is True
