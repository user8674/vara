"""Read-only world state view over the event-sourced store.

Naming convention:
- ``get_*`` returns a single scalar or ``T | None``.
- ``list_*`` returns a collection (``list[T]``).
"""

from __future__ import annotations

from vara.models import BookItem, Entity, Event, Perception
from vara.store import Store


class WorldState:
    """Convenience read queries over the current state of a Vara record."""

    def __init__(self, store: Store) -> None:
        self.store = store

    def get_current_step(self) -> int:
        last = self.store.fetch_last_commit()
        return 0 if last is None else last[1]

    def get_current_sim_time(self) -> int:
        last = self.store.fetch_last_commit()
        return 0 if last is None else last[2]

    def get_next_due_time(self) -> int | None:
        return self.store.fetch_next_due_time()

    def get_entity(self, entity_id: str) -> Entity | None:
        return self.store.fetch_entity(entity_id)

    def get_event(self, event_id: str) -> Event | None:
        return self.store.fetch_event(event_id)

    def list_entities(self) -> list[Entity]:
        return self.store.fetch_entities()

    def list_entities_in(self, location_id: str) -> list[Entity]:
        result: list[Entity] = []
        for entity in self.store.fetch_entities():
            if entity.location_id == location_id:
                result.append(entity)
        return result

    def list_events(self, limit: int | None = None) -> list[Event]:
        return self.store.fetch_events(limit=limit)

    def list_actor_perceptions(self, actor_id: str) -> list[Perception]:
        return self.store.fetch_perceptions_for_actor(actor_id)

    def list_pending_book_items(self, due_at: int | None = None) -> list[BookItem]:
        return self.store.fetch_book_items(due_at=due_at, include_done=False)

    def list_all_book_items(self) -> list[BookItem]:
        return self.store.fetch_book_items(include_done=True)
