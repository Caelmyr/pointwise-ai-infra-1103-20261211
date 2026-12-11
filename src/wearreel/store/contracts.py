"""Durable shelf snapshot and transaction failures."""
from dataclasses import dataclass

FAMILIES=('passes','dossiers','reels','mounts','receipts','acknowledgements')


class Missing(KeyError):
    """Requested item was never sealed on this shelf."""


class AlreadySealed(ValueError):
    """Second creation conflicts with a sealed identity."""


class BadSnapshot(ValueError):
    """Snapshot content does not identify the expected shelf revision."""


@dataclass(frozen=True)
class Change:
    kind: str
    key: str
    body: dict
