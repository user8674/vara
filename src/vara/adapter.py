"""Adapter protocol, operational call logging, and deterministic scripted responder."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from vara.models import ActorReply, AdjudicatorReply
from vara.store import Store

ActorHandler = Callable[[dict[str, Any]], ActorReply]
AdjudicatorHandler = Callable[[dict[str, Any]], AdjudicatorReply]


class Adapter(Protocol):
    """Boundary between the deterministic bookkeeping engine and decision makers."""

    def ask_actor(self, actor_id: str, view: dict[str, Any]) -> ActorReply: ...

    def ask_adjudicator(self, view: dict[str, Any]) -> AdjudicatorReply: ...


class Caller:
    """Invokes an Adapter and appends every request/response pair to the call log."""

    def __init__(self, store: Store, adapter: Adapter) -> None:
        self.store = store
        self.adapter = adapter

    def ask_actor(
        self, step: int, sim_time: int, actor_id: str, view: dict[str, Any]
    ) -> ActorReply:
        reply = self.adapter.ask_actor(actor_id, view)
        self.store.append_call(
            step=step,
            sim_time=sim_time,
            role="actor",
            actor_id=actor_id,
            request=view,
            response=reply.model_dump(mode="json"),
        )
        return reply

    def ask_adjudicator(self, step: int, sim_time: int, view: dict[str, Any]) -> AdjudicatorReply:
        reply = self.adapter.ask_adjudicator(view)
        self.store.append_call(
            step=step,
            sim_time=sim_time,
            role="adjudicator",
            actor_id=None,
            request=view,
            response=reply.model_dump(mode="json"),
        )
        return reply


class ScriptedAdapter:
    """Deterministic adapter backed by queued replies or callable handlers."""

    def __init__(
        self,
        *,
        actor_replies: dict[str, list[ActorReply]] | None = None,
        actor_handlers: dict[str, ActorHandler] | None = None,
        adjudicator_replies: list[AdjudicatorReply] | None = None,
        adjudicator_handler: AdjudicatorHandler | None = None,
    ) -> None:
        self._actor_replies: dict[str, list[ActorReply]] = {}
        if actor_replies is not None:
            for actor_id, replies in actor_replies.items():
                self._actor_replies[actor_id] = list(replies)
        self._actor_handlers: dict[str, ActorHandler] = dict(actor_handlers or {})
        self._adjudicator_replies: list[AdjudicatorReply] = list(adjudicator_replies or [])
        self._adjudicator_handler = adjudicator_handler
        self.actor_views: list[tuple[str, dict[str, Any]]] = []
        self.adjudicator_views: list[dict[str, Any]] = []

    def ask_actor(self, actor_id: str, view: dict[str, Any]) -> ActorReply:
        self.actor_views.append((actor_id, view))
        queue = self._actor_replies.get(actor_id)
        if queue:
            return queue.pop(0)
        handler = self._actor_handlers.get(actor_id)
        if handler is not None:
            return handler(view)
        return ActorReply()

    def ask_adjudicator(self, view: dict[str, Any]) -> AdjudicatorReply:
        self.adjudicator_views.append(view)
        if self._adjudicator_replies:
            return self._adjudicator_replies.pop(0)
        if self._adjudicator_handler is not None:
            return self._adjudicator_handler(view)
        return AdjudicatorReply()
