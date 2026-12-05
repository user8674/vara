"""Built-in two-player chess match scenario and deterministic scripted play."""

from __future__ import annotations

import time
from typing import Any

from vara.adapter import ScriptedAdapter
from vara.models import (
    ActorReply,
    AdjudicatorReply,
    Attempt,
    BookItem,
    CommitRecord,
    Entity,
    EntityChange,
    RuledBookItem,
    RuledEvent,
    RuledPerception,
)
from vara.store import Store, new_id

INITIAL_PIECES: dict[str, str] = {
    "a1": "w_rook_a",
    "b1": "w_knight_b",
    "c1": "w_bishop_c",
    "d1": "w_queen",
    "e1": "w_king",
    "f1": "w_bishop_f",
    "g1": "w_knight_g",
    "h1": "w_rook_h",
    "a2": "w_pawn_a",
    "b2": "w_pawn_b",
    "c2": "w_pawn_c",
    "d2": "w_pawn_d",
    "e2": "w_pawn_e",
    "f2": "w_pawn_f",
    "g2": "w_pawn_g",
    "h2": "w_pawn_h",
    "a8": "b_rook_a",
    "b8": "b_knight_b",
    "c8": "b_bishop_c",
    "d8": "b_queen",
    "e8": "b_king",
    "f8": "b_bishop_f",
    "g8": "b_knight_g",
    "h8": "b_rook_h",
    "a7": "b_pawn_a",
    "b7": "b_pawn_b",
    "c7": "b_pawn_c",
    "d7": "b_pawn_d",
    "e7": "b_pawn_e",
    "f7": "b_pawn_f",
    "g7": "b_pawn_g",
    "h7": "b_pawn_h",
}


def create_chess_match(store: Store) -> int:
    """Seed a fresh event-sourced store with the two-player chess club match."""
    entities = [
        Entity(
            id="club_room",
            name="Club Study Room",
            kind="room",
            location_id=None,
            state={"door_to_hallway": "closed", "lighting": "warm"},
        ),
        Entity(
            id="hallway",
            name="Club Hallway",
            kind="room",
            location_id=None,
            state={"connects_to": ["club_room"]},
        ),
        Entity(
            id="chessboard",
            name="Tournament Chessboard",
            kind="object",
            location_id="club_room",
            state={
                "turn": "white",
                "move_number": 1,
                "moves": [],
                "pieces": dict(INITIAL_PIECES),
            },
        ),
        Entity(
            id="chess_clock",
            name="Digital Chess Clock",
            kind="object",
            location_id="club_room",
            state={
                "white_remaining": 1800,
                "black_remaining": 1800,
                "active": "white",
                "paused": False,
            },
        ),
        Entity(
            id="coffee_station",
            name="Hallway Coffee Station",
            kind="object",
            location_id="hallway",
            state={"pots_ready": 1},
        ),
        Entity(
            id="elena",
            name="Elena",
            kind="actor",
            location_id="club_room",
            state={"side": "white", "posture": "seated"},
        ),
        Entity(
            id="marcus",
            name="Marcus",
            kind="actor",
            location_id="club_room",
            state={"side": "black", "posture": "seated"},
        ),
    ]

    seq = store.next_seq()
    commit = CommitRecord(
        seq=seq,
        step=0,
        sim_time=0,
        kind="genesis",
        recorded_at=time.time(),
        entities_upserted=entities,
        book_items_added=[
            BookItem(id=new_id("due"), due_at=0, kind="turn", actor_id="elena"),
            BookItem(id=new_id("due"), due_at=5, kind="turn", actor_id="marcus"),
        ],
    )
    store.append_commit(commit)
    return seq


def default_chess_script() -> ScriptedAdapter:
    """Deterministic scripted sequence for `vara run` smoke simulations."""

    def handle_elena(view: dict[str, Any]) -> ActorReply:
        sim_time = int(view["sim_time"])
        if sim_time == 0:
            return ActorReply(
                attempts=[
                    Attempt(
                        kind="move",
                        text="Plays 1. e4 and presses the clock.",
                        target_id="chessboard",
                        intent="Open with the king's pawn to test Marcus's Sicilian prep.",
                    ),
                    Attempt(
                        kind="speech",
                        text="Good luck, Marcus. Ready for a sharp one?",
                        target_id="marcus",
                    ),
                ],
                next_wake_in=25,
            )
        if sim_time == 25:
            return ActorReply(
                attempts=[
                    Attempt(
                        kind="break",
                        text="Steps into the hallway for a quick cup of coffee.",
                        target_id="hallway",
                        intent="Clear my head while he calculates the c5 response.",
                    ),
                ],
                next_wake_in=60,
            )
        return ActorReply(
            attempts=[
                Attempt(
                    kind="action",
                    text="Returns to the club room and takes her seat.",
                    target_id="club_room",
                )
            ]
        )

    def handle_marcus(view: dict[str, Any]) -> ActorReply:
        sim_time = int(view["sim_time"])
        if sim_time == 5:
            return ActorReply(
                attempts=[
                    Attempt(
                        kind="speech",
                        text="Always. Let's see what you've got.",
                        target_id="elena",
                    )
                ],
                next_wake_in=30,
            )
        return ActorReply(
            attempts=[
                Attempt(
                    kind="move",
                    text="Plays 1... c5 and taps the clock.",
                    target_id="chessboard",
                    intent="Steer into a Najdorf where Elena usually burns time.",
                )
            ]
        )

    def handle_adjudicator(view: dict[str, Any]) -> AdjudicatorReply:
        sim_time = int(view["sim_time"])
        attempts: list[dict[str, Any]] = view["attempts"]
        events: list[RuledEvent] = []
        book_items: list[RuledBookItem] = []

        for attempt in attempts:
            actor_id = str(attempt["actor_id"])
            kind = attempt["kind"]
            text = str(attempt["text"])
            intent = attempt.get("intent")
            target_id = attempt.get("target_id")
            entity_changes: list[EntityChange] = []
            perceptions: list[RuledPerception] = []

            if actor_id == "elena" and kind == "move":
                updated_pieces = dict(INITIAL_PIECES)
                updated_pieces["e4"] = updated_pieces.pop("e2")
                entity_changes = [
                    EntityChange(
                        entity_id="chessboard",
                        state_patch={"turn": "black", "moves": ["e4"], "pieces": updated_pieces},
                    ),
                    EntityChange(
                        entity_id="chess_clock",
                        state_patch={"white_remaining": 1795, "active": "black"},
                    ),
                ]
                perceptions = [
                    RuledPerception(actor_id="elena", deliver_at=sim_time),
                    RuledPerception(actor_id="marcus", deliver_at=sim_time),
                ]
            elif actor_id == "elena" and kind == "break":
                entity_changes = [
                    EntityChange(
                        entity_id="elena",
                        location_id="hallway",
                        state_patch={"posture": "standing"},
                    )
                ]
                perceptions = [
                    RuledPerception(actor_id="elena", deliver_at=sim_time),
                    RuledPerception(
                        actor_id="marcus",
                        deliver_at=sim_time + 2,
                        account="Elena steps out into the hallway and closes the door.",
                    ),
                ]
                book_items.append(
                    RuledBookItem(actor_id="elena", kind="break_end", due_in=60)
                )
            elif actor_id == "marcus" and kind == "move":
                updated_pieces = dict(INITIAL_PIECES)
                updated_pieces["e4"] = updated_pieces.pop("e2")
                updated_pieces["c5"] = updated_pieces.pop("c7")
                entity_changes = [
                    EntityChange(
                        entity_id="chessboard",
                        state_patch={
                            "turn": "white",
                            "move_number": 2,
                            "moves": ["e4", "c5"],
                            "pieces": updated_pieces,
                        },
                    ),
                    EntityChange(
                        entity_id="chess_clock",
                        state_patch={"black_remaining": 1765, "active": "white"},
                    ),
                ]
                perceptions = [
                    RuledPerception(actor_id="marcus", deliver_at=sim_time),
                    RuledPerception(
                        actor_id="elena",
                        deliver_at=sim_time + 2,
                        account="A muffled click of a chess clock comes through the closed door.",
                    ),
                ]
            elif actor_id == "elena" and kind == "action":
                entity_changes = [
                    EntityChange(
                        entity_id="elena",
                        location_id="club_room",
                        state_patch={"posture": "seated"},
                    )
                ]
                perceptions = [
                    RuledPerception(actor_id="elena", deliver_at=sim_time),
                    RuledPerception(actor_id="marcus", deliver_at=sim_time),
                ]
            else:
                perceptions = [
                    RuledPerception(actor_id="elena", deliver_at=sim_time),
                    RuledPerception(actor_id="marcus", deliver_at=sim_time),
                ]

            events.append(
                RuledEvent(
                    kind=kind,
                    actor_id=actor_id,
                    content=text,
                    intent=intent,
                    target_id=target_id,
                    duration=2,
                    entity_changes=entity_changes,
                    perceptions=perceptions,
                )
            )

        return AdjudicatorReply(events=events, book_items=book_items)

    return ScriptedAdapter(
        actor_handlers={"elena": handle_elena, "marcus": handle_marcus},
        adjudicator_handler=handle_adjudicator,
    )
