"""Builds step views for actors and the joint adjudicator."""

from __future__ import annotations

from typing import Any

from vara.models import BookItem, Event, Perception, StrictModel
from vara.state import WorldState


def _to_dict(model: StrictModel) -> dict[str, Any]:
    return model.model_dump(mode="json")


def _build_perceived_event(event: Event, perception: Perception) -> dict[str, Any]:
    entry = _to_dict(event)
    entry["perception_id"] = perception.id
    entry["deliver_at"] = perception.deliver_at
    entry["account"] = perception.account
    return entry


def build_actor_view(state: WorldState, actor_id: str, sim_time: int) -> dict[str, Any]:
    actor = state.get_entity(actor_id)
    if actor is None:
        raise ValueError(f"Unknown actor entity: {actor_id}")

    perceptions = state.list_actor_perceptions(actor_id)
    perceived_events: list[dict[str, Any]] = []
    for perc in perceptions:
        event = state.get_event(perc.event_id)
        if event is not None:
            perceived_events.append(_build_perceived_event(event, perc))

    serialized_entities: list[dict[str, Any]] = []
    for entity in state.list_entities():
        serialized_entities.append(_to_dict(entity))

    return {
        "actor": _to_dict(actor),
        "sim_time": sim_time,
        "entities": serialized_entities,
        "perceived_events": perceived_events,
    }


def build_adjudicator_view(
    state: WorldState,
    *,
    step: int,
    sim_time: int,
    due_book_items: list[BookItem],
    attempts: list[dict[str, Any]],
) -> dict[str, Any]:
    serialized_due_items: list[dict[str, Any]] = []
    for item in due_book_items:
        serialized_due_items.append(_to_dict(item))

    serialized_entities: list[dict[str, Any]] = []
    for entity in state.list_entities():
        serialized_entities.append(_to_dict(entity))

    serialized_events: list[dict[str, Any]] = []
    for event in state.list_events():
        serialized_events.append(_to_dict(event))

    return {
        "step": step,
        "sim_time": sim_time,
        "due_book_items": serialized_due_items,
        "attempts": attempts,
        "entities": serialized_entities,
        "recent_events": serialized_events,
    }
