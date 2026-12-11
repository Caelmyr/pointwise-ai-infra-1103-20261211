"""Current model pass counts and externally assessed cohort dossiers."""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Dossier:
    name: str
    first: str
    second: str
    inspector: str
    agreement: Fraction
    families: tuple[tuple[str, tuple[str, ...]], ...]

    def wire(self):
        return {'id':self.name,'first':self.first,'second':self.second,'inspector':self.inspector,
                'agreement':[self.agreement.numerator,self.agreement.denominator],
                'families':[{'id':n,'members':list(m)} for n,m in self.families]}


@dataclass(frozen=True)
class Inventory:
    coverage: int
    groups: int
    counts: tuple[int,...]
    largest: int

    def wire(self):
        return {'coverage':self.coverage,'groups':self.groups,'sizes':list(self.counts),'largest':self.largest}
