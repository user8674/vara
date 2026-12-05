"""The core simulation step loop."""

from __future__ import annotations

import time
from typing import Any
from uuid import uuid4

from vara.adapter import Adapter, Caller
from vara.models import (
    ActorReply,
    BookItem,
    CommitRecord,
    Entity,
    Event,
    Perception,
    StepResult,
)
from vara.projection import build_actor_view, build_adjudicator_view
from vara.state import WorldState
from vara.store import Store, new_id


class Engine:
    """Advances a world one scheduled step at a time."""

    def __init__(self, store: Store, adapter: Adapter) -> None:
        self.store = store
        self.state = WorldState(store)
        self.caller = Caller(store, adapter)

    def step(self) -> StepResult | None:
        sim_time = self.state.get_next_due_time()
        if sim_time is None:
            return None

        next_step = self.state.get_current_step() + 1
        due_book_items = self.state.list_pending_book_items(due_at=sim_time)
        if not due_book_items:
            return None

        due_perception_ids = self.store.fetch_due_perception_ids(sim_time)

        asked_actors: list[str] = []
        collected_attempts: dict[str, dict[str, Any]] = {}
        wake_requests: list[tuple[str, int]] = []

        for item in due_book_items:
            if item.kind != "turn" or item.actor_id is None:
                continue
            actor_id = item.actor_id
            if actor_id in asked_actors:
                continue
            asked_actors.append(actor_id)
            view = build_actor_view(self.state, actor_id, sim_time)
            reply: ActorReply = self.caller.ask_actor(next_step, sim_time, actor_id, view)
            for attempt in reply.attempts:
                attempt_id = uuid4().hex[:12]
                collected_attempts[attempt_id] = {
                    "id": attempt_id,
                    "actor_id": actor_id,
                    "kind": attempt.kind,
                    "text": attempt.text,
                    "target_id": attempt.target_id,
                    "intent": attempt.intent,
                }
            if reply.next_wake_in is not None:
                wake_requests.append((actor_id, reply.next_wake_in))

        ordered_attempts: list[dict[str, Any]] = []
        for aid in sorted(collected_attempts):
            ordered_attempts.append(collected_attempts[aid])
        adjudicator_view = build_adjudicator_view(
            self.state,
            step=next_step,
            sim_time=sim_time,
            due_book_items=due_book_items,
            attempts=ordered_attempts,
        )
        adjudicator_reply = self.caller.ask_adjudicator(next_step, sim_time, adjudicator_view)

        seq = self.store.next_seq()
        working_entities: dict[str, Entity] = {}
        for entity in self.store.fetch_entities():
            working_entities[entity.id] = entity
        changed_entity_ids: list[str] = []
        events_added: list[Event] = []
        perceptions_added: list[Perception] = []

        for ruled in adjudicator_reply.events:
            end_time = sim_time + ruled.duration if ruled.duration > 0 else sim_time
            event = Event(
                id=new_id("evt"),
                seq=seq,
                step=next_step,
                sim_time=sim_time,
                kind=ruled.kind,
                actor_id=ruled.actor_id,
                content=ruled.content,
                intent=ruled.intent,
                target_id=ruled.target_id,
                end_time=end_time,
            )
            events_added.append(event)

            for change in ruled.entity_changes:
                existing = working_entities.get(change.entity_id)
                if existing is None:
                    continue
                merged_state = dict(existing.state)
                merged_state.update(change.state_patch)
                working_entities[existing.id] = Entity(
                    id=existing.id,
                    name=existing.name,
                    kind=existing.kind,
                    location_id=(
                        change.location_id
                        if change.location_id is not None
                        else existing.location_id
                    ),
                    state=merged_state,
                )
                if existing.id not in changed_entity_ids:
                    changed_entity_ids.append(existing.id)

            for perc in ruled.perceptions:
                perceptions_added.append(
                    Perception(
                        id=new_id("prc"),
                        event_id=event.id,
                        actor_id=perc.actor_id,
                        deliver_at=perc.deliver_at,
                        account=perc.account,
                        delivered=perc.deliver_at <= sim_time,
                    )
                )

        book_items_added: list[BookItem] = []
        for book_item in adjudicator_reply.book_items:
            book_items_added.append(
                BookItem(
                    id=new_id("due"),
                    due_at=sim_time + book_item.due_in,
                    kind=book_item.kind,
                    actor_id=book_item.actor_id,
                    payload=book_item.payload,
                    status="pending",
                )
            )
        for actor_id, due_in in wake_requests:
            book_items_added.append(
                BookItem(
                    id=new_id("due"),
                    due_at=sim_time + due_in,
                    kind="turn",
                    actor_id=actor_id,
                    status="pending",
                )
            )

        entities_upserted: list[Entity] = []
        for eid in changed_entity_ids:
            entities_upserted.append(working_entities[eid])

        done_book_item_ids: list[str] = []
        for item in due_book_items:
            done_book_item_ids.append(item.id)

        commit = CommitRecord(
            seq=seq,
            step=next_step,
            sim_time=sim_time,
            kind="step",
            recorded_at=time.time(),
            entities_upserted=entities_upserted,
            events_added=events_added,
            perceptions_added=perceptions_added,
            delivered_perception_ids=due_perception_ids,
            book_items_added=book_items_added,
            done_book_item_ids=done_book_item_ids,
        )
        self.store.append_commit(commit)

        return StepResult(
            step=next_step,
            sim_time=sim_time,
            commit_seq=seq,
            asked_actors=asked_actors,
            events_created=len(events_added),
            perceptions_created=len(perceptions_added),
            book_items_created=len(book_items_added),
        )

    def run(
        self,
        *,
        max_steps: int | None = None,
        until_sim_time: int | None = None,
    ) -> list[StepResult]:
        results: list[StepResult] = []
        while True:
            if max_steps is not None and len(results) >= max_steps:
                break
            next_due = self.state.get_next_due_time()
            if next_due is None:
                break
            if until_sim_time is not None and next_due > until_sim_time:
                break
            result = self.step()
            if result is None:
                break
            results.append(result)
        return results
