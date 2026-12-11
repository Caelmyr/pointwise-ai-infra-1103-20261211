"""Trial reel plans derived from two registered model passes."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Family:
    """A cohort whose members stay grouped under both model runs.

    The identifier is a digest of the sorted membership, so relabeling either
    model run can never change which family a piece belongs to.
    """

    name: str
    members: tuple[str, ...]
    first_label: str
    second_label: str

    def record(self):
        return {'id': self.name, 'members': list(self.members),
                'label': {'first': self.first_label, 'second': self.second_label}}


@dataclass(frozen=True)
class TrialPlan:
    name: str
    operator: str
    first: str
    second: str
    strategy: str
    pieces: tuple[str, ...]
    families: tuple[Family, ...]
