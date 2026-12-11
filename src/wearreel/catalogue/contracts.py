"""Opaque acquisition identities and measured gray levels."""
from dataclasses import dataclass

MAX_PIECES = 1200
MAX_PIECE_CELLS = 128
MAX_STOCK_CELLS = 8000


@dataclass(frozen=True)
class Piece:
    name: str
    stage: str
    cells: tuple[int, ...]
    order: int


@dataclass(frozen=True)
class Shelf:
    name: str
    tool: str
    pieces: tuple[Piece, ...]

    def piece(self, name):
        for piece in self.pieces:
            if piece.name == name:
                return piece
        raise KeyError(name)


@dataclass(frozen=True)
class Pass:
    name: str
    model: str
    assignments: tuple[tuple[str, str], ...]
