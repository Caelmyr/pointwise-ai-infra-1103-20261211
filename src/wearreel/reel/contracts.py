"""Logical reel plans and their immutable strip geometry."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Stock:
    capacity: int
    leader: int
    trailer: int

    def record(self):
        return {'capacity':self.capacity,'leader':self.leader,'trailer':self.trailer}


@dataclass(frozen=True)
class Span:
    piece: str
    point: int
    begin: int
    end: int

    def record(self):
        return {'piece':self.piece,'order':self.point,'start':self.begin,'end':self.end}


@dataclass(frozen=True)
class ReelOrder:
    name: str
    operator: str
    stock: Stock
    pieces: tuple[str,...]
    dossier: str | None
