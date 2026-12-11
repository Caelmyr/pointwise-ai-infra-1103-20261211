"""Reader insertion settings and wire receipt for actual mounted material."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Insertion:
    name: str
    station: str
    orientation: int
    trim_front: int
    trim_back: int
    reel_digest: str

    def record(self):
        return {'id':self.name,'station':self.station,'orientation':self.orientation,
                'trim_front':self.trim_front,'trim_back':self.trim_back,'reel_digest':self.reel_digest}


@dataclass(frozen=True)
class Readout:
    native: tuple[int,int]
    physical: tuple[int,int]
    values: tuple[int,...]

    def record(self):
        return {'native':list(self.native),'physical':list(self.physical),'values':list(self.values)}
