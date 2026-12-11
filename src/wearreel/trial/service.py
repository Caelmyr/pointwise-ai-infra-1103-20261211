"""Print a trial reel from a validated plan and freeze its commitments."""
from wearreel.reel.service import print_reel

from .plan import commitments

NIGHT_CAPACITY = 16
END_BLANKS = 2


def print_trial(shelf, plan):
    order = {
        'id': plan.name,
        'operator': plan.operator,
        'stock': {'capacity': NIGHT_CAPACITY, 'leader': END_BLANKS, 'trailer': END_BLANKS},
        'pieces': list(plan.pieces),
    }
    # The physical reel and its digest come from the same proven machinery as a
    # manual print; trial evidence is attached after the material is frozen.
    record = print_reel(shelf, order)
    record['trial'] = {
        'first': plan.first,
        'second': plan.second,
        'strategy': plan.strategy,
        'families': [family.record() for family in plan.families],
        'commitments': commitments(shelf, plan),
    }
    return record


def trial_dossier_view(record):
    """Adapt the frozen trial families to the claim-time dossier interface."""
    if record.get('trial') is None:
        return None
    return {'id': record['reel'], 'families': record['trial']['families']}
