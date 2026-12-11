"""Derive trial tape plans, print strategy and durable delivery commitments."""
import hashlib
from fractions import Fraction

from wearreel.catalogue.service import identifier, object_of
from wearreel.clusters.drift import agreement_fraction, drift_report
from wearreel.clusters.tally import scope

from .contracts import Family, TrialPlan

FAMILY_HOLD = 'family-hold'
SOURCE_ORDER = 'source-order'
STRATEGIES = (FAMILY_HOLD, SOURCE_ORDER)
MIN_AGREEMENT = Fraction(3, 4)


class TrialRejected(ValueError):
    """A gating failure: nothing may be printed or recorded for the request."""


def _families(first, second, joint):
    """Intersection partition: same group on both runs means one family."""
    left, right = dict(first.assignments), dict(second.assignments)
    blocks = {}
    for name in joint:
        blocks.setdefault((left[name], right[name]), []).append(name)
    families = []
    for (label_first, label_second), members in sorted(blocks.items()):
        members = tuple(sorted(members))
        digest = hashlib.sha256('\x1f'.join(members).encode()).hexdigest()[:16]
        families.append(Family(f'fam-{digest}', members, label_first, label_second))
    return tuple(sorted(families, key=lambda family: family.members))


def _family_blocks(families):
    return {family.name: set(family.members) for family in families}


def _family_hold_order(shelf, families):
    """Keep every family contiguous; within that constraint preserve as many
    original directional acquisition seams as possible.

    Families are laid out by their earliest acquisition position.  A block is
    flipped only when flipping exposes an original successor at its boundary,
    which can only add directional seams and never breaks family contiguity.
    """
    ordered = [piece.name for piece in shelf.pieces]
    position = {name: index for index, name in enumerate(ordered)}
    queued = sorted(families, key=lambda family: min(position[m] for m in family.members))
    laid = []
    for family in queued:
        members = sorted(family.members, key=lambda name: position[name])
        if laid:
            predecessor = laid[-1]
            successor = ordered[position[predecessor] + 1] if position[predecessor] + 1 < len(ordered) else None
            if successor is not None and successor in members and members[0] != successor:
                members.reverse()
        laid.extend(members)
    return tuple(laid)


def plan_trial(shelf, first, second, raw):
    object_of(raw, ('id', 'operator', 'first', 'second'), ('strategy',))
    if (raw['first'], raw['second']) != (first.name, second.name) or first.name == second.name:
        raise TrialRejected('trial must identify two different registered passes')
    strategy = raw.get('strategy', FAMILY_HOLD)
    if strategy not in STRATEGIES:
        raise TrialRejected(f'unknown print strategy {strategy}')

    support = scope(first, second)
    observed = set(support['joint'])
    catalogued = {piece.name for piece in shelf.pieces}
    missing_first = sorted(catalogued - observed)
    if observed != catalogued:
        raise TrialRejected(
            'joint coverage misses shelf pieces: ' + ', '.join(missing_first))

    report = drift_report(first, second)
    score = agreement_fraction(report)
    if score is None:
        raise TrialRejected(f"drift diagnosis has no score ({report['status']})")
    if score < MIN_AGREEMENT:
        raise TrialRejected(
            f"agreement {score.numerator}/{score.denominator} is below the "
            f"{MIN_AGREEMENT.numerator}/{MIN_AGREEMENT.denominator} trial threshold")

    families = _families(first, second, support['joint'])
    if strategy == SOURCE_ORDER:
        pieces = tuple(piece.name for piece in shelf.pieces)
    else:
        pieces = _family_hold_order(shelf, families)
    return TrialPlan(identifier(raw['id'], 'reel'), identifier(raw['operator'], 'operator'),
                     first.name, second.name, strategy, pieces, families)


def family_windows(families, pieces):
    """One contiguous window per family: deliverable only when its members are
    adjacent on the finished tape with no outside piece between them."""
    blocks = _family_blocks(families)
    index = {name: position for position, name in enumerate(pieces)}
    windows = []
    for family in families:
        positions = sorted(index[name] for name in family.members)
        contiguous = positions[-1] - positions[0] + 1 == len(positions)
        windows.append({'family': family.name, 'members': list(family.members),
                        'contiguous': contiguous,
                        'tape_indices': [positions[0], positions[-1] + 1] if contiguous else None})
    return windows


def seam_commitments(shelf, pieces):
    """The five original adjacent acquisition seams and their tape fate."""
    ordered = [piece.name for piece in shelf.pieces]
    index = {name: position for position, name in enumerate(pieces)}
    rows = []
    for upstream, downstream in zip(ordered, ordered[1:]):
        left, right = index[upstream], index[downstream]
        if right == left + 1:
            rows.append({'seam': [upstream, downstream], 'deliverable': True,
                         'tape_indices': [left, right + 1]})
        elif left == right + 1:
            rows.append({'seam': [upstream, downstream], 'deliverable': False,
                         'reason': 'pieces are reversed on the finished tape'})
        else:
            rows.append({'seam': [upstream, downstream], 'deliverable': False,
                         'reason': f"{abs(right-left)-1} other piece(s) sit between them"})
    return rows


def commitments(shelf, plan):
    seams = seam_commitments(shelf, plan.pieces)
    windows = family_windows(plan.families, plan.pieces)
    return {
        'strategy': plan.strategy,
        'piece_order': list(plan.pieces),
        'seams': seams,
        'families': windows,
        'deliverable': {
            'seams': [row['seam'] for row in seams if row['deliverable']],
            'families': [row['family'] for row in windows if row['contiguous']],
        },
        'undeliverable': {
            'seams': [{'seam': row['seam'], 'reason': row['reason']}
                      for row in seams if not row['deliverable']],
            'families': [{'family': row['family'], 'reason': 'family members are not contiguous'}
                         for row in windows if not row['contiguous']],
        },
    }
