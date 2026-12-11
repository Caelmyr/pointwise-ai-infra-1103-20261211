"""A request identifying intended pieces and an independently acknowledged receipt."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ClaimOrder:
    name: str
    purpose: str
    recipient: str
    selection: tuple[str,...]


@dataclass(frozen=True)
class ClaimReceipt:
    name: str
    mount: str
    reel: str
    recipient: str
    purpose: str
    pieces: tuple[str,...]
    reading: dict
    digest: str

    def record(self):
        return {'id':self.name,'mount':self.mount,'reel':self.reel,'recipient':self.recipient,
                'purpose':self.purpose,'pieces':list(self.pieces),'reading':self.reading,'digest':self.digest}
