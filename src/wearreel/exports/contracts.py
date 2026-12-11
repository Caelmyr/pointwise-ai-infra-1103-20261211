"""Read ledger export records for a reviewing station."""
from dataclasses import asdict,dataclass


@dataclass(frozen=True)
class DeliveryRow:
    identifier: str
    reel: str
    mount: str
    recipient: str
    purpose: str
    pieces: int
    cells: int
    acknowledged: bool
    digest: str

    def record(self):
        return asdict(self)
