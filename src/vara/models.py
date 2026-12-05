"""Domain models for world state, commit records, actor decisions, and step rulings."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


EntityKind = Literal["actor", "room", "object"]
EventKind = Literal["move", "speech", "break", "action", "system"]
BookItemKind = Literal["turn", "break_end", "check"]
BookItemStatus = Literal["pending", "done"]
CommitKind = Literal["genesis", "step"]
CallRole = Literal["actor", "adjudicator"]


class Entity(StrictModel):
    id: str
    name: str
    kind: EntityKind
    location_id: str | None = None
    state: dict[str, Any] = Field(default_factory=dict)


class Event(StrictModel):
    id: str
    seq: int
    step: int
    sim_time: int
    kind: EventKind
    actor_id: str | None = None
    content: str
    intent: str | None = None
    target_id: str | None = None
    end_time: int | None = None


class Perception(StrictModel):
    id: str
    event_id: str
    actor_id: str
    deliver_at: int
    account: str | None = None
    delivered: bool = False


class BookItem(StrictModel):
    id: str
    due_at: int
    kind: BookItemKind
    actor_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    status: BookItemStatus = "pending"


class CommitRecord(StrictModel):
    seq: int
    step: int
    sim_time: int
    kind: CommitKind
    recorded_at: float
    entities_upserted: list[Entity] = Field(default_factory=list)
    events_added: list[Event] = Field(default_factory=list)
    perceptions_added: list[Perception] = Field(default_factory=list)
    delivered_perception_ids: list[str] = Field(default_factory=list)
    book_items_added: list[BookItem] = Field(default_factory=list)
    done_book_item_ids: list[str] = Field(default_factory=list)


class CallRecord(StrictModel):
    id: str
    step: int
    sim_time: int
    role: CallRole
    actor_id: str | None = None
    request: dict[str, Any]
    response: dict[str, Any]
    recorded_at: float


class Attempt(StrictModel):
    kind: EventKind
    text: str = Field(min_length=1)
    target_id: str | None = None
    intent: str | None = None


class ActorReply(StrictModel):
    attempts: list[Attempt] = Field(default_factory=list)
    next_wake_in: int | None = None


class EntityChange(StrictModel):
    entity_id: str
    location_id: str | None = None
    state_patch: dict[str, Any] = Field(default_factory=dict)


class RuledPerception(StrictModel):
    actor_id: str
    deliver_at: int
    account: str | None = None


class RuledEvent(StrictModel):
    kind: EventKind
    actor_id: str | None = None
    content: str = Field(min_length=1)
    intent: str | None = None
    target_id: str | None = None
    duration: int = 0
    entity_changes: list[EntityChange] = Field(default_factory=list)
    perceptions: list[RuledPerception] = Field(default_factory=list)


class RuledBookItem(StrictModel):
    actor_id: str | None = None
    kind: BookItemKind = "turn"
    due_in: int = 0
    payload: dict[str, Any] = Field(default_factory=dict)


class AdjudicatorReply(StrictModel):
    events: list[RuledEvent] = Field(default_factory=list)
    book_items: list[RuledBookItem] = Field(default_factory=list)


class StepResult(StrictModel):
    step: int
    sim_time: int
    commit_seq: int
    asked_actors: list[str]
    events_created: int
    perceptions_created: int
    book_items_created: int
