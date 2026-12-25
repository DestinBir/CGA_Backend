"""Who is acting, from where. Set per request, readable by services and signals."""
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Actor:
    user: Any = None
    ip: str | None = None
    user_agent: str = ''


_actor: ContextVar[Actor] = ContextVar('cga_actor', default=Actor())


def current_actor():
    return _actor.get()


def set_actor(actor):
    return _actor.set(actor)


def reset_actor(token):
    _actor.reset(token)
