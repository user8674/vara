"""Append-only JSONL commit log and in-memory projected world store."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from vara.models import (
    BookItem,
    CallRecord,
    CallRole,
    CommitRecord,
    Entity,
    Event,
    Perception,
)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class Store:
    """Event-sourced JSONL store projecting commits into in-memory collections."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.calls_path = self.path.with_suffix(".calls.jsonl")
        self.path.parent.mkdir(parents=True, exist_ok=True)

        self.commits: list[CommitRecord] = []
        self.entities: dict[str, Entity] = {}
        self.events: list[Event] = []
        self._events_by_id: dict[str, Event] = {}
        self.perceptions: list[Perception] = []
        self._perceptions_by_id: dict[str, Perception] = {}
        self.book_items: dict[str, BookItem] = {}
        self.calls: list[CallRecord] = []

        self._load()

    def close(self) -> None:
        return None

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _load(self) -> None:
        if self.path.exists():
            for raw_line in self.path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                commit = CommitRecord.model_validate_json(line)
                self._apply_commit(commit)
        if self.calls_path.exists():
            for raw_line in self.calls_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                self.calls.append(CallRecord.model_validate_json(line))

    def _apply_commit(self, commit: CommitRecord) -> None:
        self.commits.append(commit)

        for entity in commit.entities_upserted:
            self.entities[entity.id] = entity.model_copy(deep=True)

        for event in commit.events_added:
            self.events.append(event)
            self._events_by_id[event.id] = event

        for perc_id in commit.delivered_perception_ids:
            existing = self._perceptions_by_id.get(perc_id)
            if existing is not None:
                existing.delivered = True

        for perc in commit.perceptions_added:
            copied = perc.model_copy(deep=True)
            self.perceptions.append(copied)
            self._perceptions_by_id[copied.id] = copied

        for item_id in commit.done_book_item_ids:
            book_item = self.book_items.get(item_id)
            if book_item is not None:
                book_item.status = "done"

        for item in commit.book_items_added:
            self.book_items[item.id] = item.model_copy(deep=True)

    def next_seq(self) -> int:
        return 1 if not self.commits else self.commits[-1].seq + 1

    def append_commit(self, commit: CommitRecord) -> CommitRecord:
        line = commit.model_dump_json() + "\n"
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
        self._apply_commit(commit)
        return commit

    def append_call(
        self,
        *,
        step: int,
        sim_time: int,
        role: CallRole,
        actor_id: str | None,
        request: dict[str, Any],
        response: dict[str, Any],
    ) -> CallRecord:
        record = CallRecord(
            id=new_id("call"),
            step=step,
            sim_time=sim_time,
            role=role,
            actor_id=actor_id,
            request=request,
            response=response,
            recorded_at=time.time(),
        )
        line = record.model_dump_json() + "\n"
        with self.calls_path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
        self.calls.append(record)
        return record

    def fetch_entity(self, entity_id: str) -> Entity | None:
        entity = self.entities.get(entity_id)
        return None if entity is None else entity.model_copy(deep=True)

    def fetch_entities(self) -> list[Entity]:
        result: list[Entity] = []
        for eid in sorted(self.entities):
            result.append(self.entities[eid].model_copy(deep=True))
        return result

    def fetch_events(self, limit: int | None = None) -> list[Event]:
        selected = self.events if limit is None else self.events[:limit]
        return list(selected)

    def fetch_event(self, event_id: str) -> Event | None:
        return self._events_by_id.get(event_id)

    def fetch_perceptions_for_actor(self, actor_id: str) -> list[Perception]:
        result: list[Perception] = []
        for perc in self.perceptions:
            if perc.actor_id == actor_id:
                result.append(perc.model_copy(deep=True))
        return result

    def fetch_due_perception_ids(self, up_to_sim_time: int) -> list[str]:
        result: list[str] = []
        for perc in self.perceptions:
            if not perc.delivered and perc.deliver_at <= up_to_sim_time:
                result.append(perc.id)
        return result

    def fetch_next_due_time(self) -> int | None:
        pending: list[int] = []
        for item in self.book_items.values():
            if item.status == "pending":
                pending.append(item.due_at)
        return min(pending) if pending else None

    def fetch_book_items(
        self,
        *,
        due_at: int | None = None,
        include_done: bool = False,
    ) -> list[BookItem]:
        items: list[BookItem] = []
        for item in self.book_items.values():
            if not include_done and item.status != "pending":
                continue
            if due_at is not None and item.due_at != due_at:
                continue
            items.append(item.model_copy(deep=True))
        items.sort(key=lambda item: item.due_at)
        return items

    def fetch_last_commit(self) -> tuple[int, int, int] | None:
        if not self.commits:
            return None
        last = self.commits[-1]
        return last.seq, last.step, last.sim_time

    def fetch_calls(self) -> list[CallRecord]:
        return list(self.calls)
