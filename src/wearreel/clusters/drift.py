"""Same-tool drift between two model runs, keyed by specimen identity.

Cluster labels are scoped to a single model run, so the two passes are aligned
on the pieces that both runs observed.  The score is the chance-corrected
adjusted Rand agreement expressed as an exact reduced fraction:

    expected pairs  = S1 * S2 / P
    agreement       = (SS - expected) / ((S1 + S2) / 2 - expected)

where P counts the unordered pairs of jointly observed pieces, S1/S2 count the
pairs placed together by each run and SS counts pairs placed together by both.
The computation never reads group labels, so renaming clusters or reordering
the recorded rows cannot change the diagnosis.
"""
from collections import Counter
from fractions import Fraction

from .tally import scope


def _same_cluster_pairs(groups, members):
    """Count unordered pairs that share a group within one joint sample."""
    counts = Counter(groups[name] for name in members)
    return sum(size * (size - 1) // 2 for size in counts.values())


def _joint_sizes(groups, members):
    counts = Counter(groups[name] for name in members)
    return tuple(sorted(counts.values()))


def drift_report(first, second):
    support = scope(first, second)
    joint = support['joint']
    total_pairs = len(joint) * (len(joint) - 1) // 2
    left = dict(first.assignments)
    right = dict(second.assignments)
    report = {
        'first': first.name,
        'second': second.name,
        'support': len(joint),
        'first_only': support['first_only'],
        'second_only': support['second_only'],
        'total_pairs': total_pairs,
        'pair_combinations': {
            'same_same': 0,
            'same_different': 0,
            'different_same': 0,
            'different_different': 0,
        },
        'same_cluster_pairs': {'first': 0, 'second': 0},
        'joint_cluster_sizes': {'first': [], 'second': []},
        'chance_expectation': None,
        'agreement': None,
        'status': 'unsupported',
    }
    if len(joint) < 2:
        report['status_reason'] = 'fewer than two jointly observed pieces'
        return report

    s1 = _same_cluster_pairs(left, joint)
    s2 = _same_cluster_pairs(right, joint)
    report['same_cluster_pairs'] = {'first': s1, 'second': s2}
    report['joint_cluster_sizes'] = {
        'first': list(_joint_sizes(left, joint)),
        'second': list(_joint_sizes(right, joint)),
    }

    combos = Counter()
    for index, one in enumerate(joint):
        for other in joint[index + 1:]:
            together_first = left[one] == left[other]
            together_second = right[one] == right[other]
            combos[(together_first, together_second)] += 1
    report['pair_combinations'] = {
        'same_same': combos[(True, True)],
        'same_different': combos[(True, False)],
        'different_same': combos[(False, True)],
        'different_different': combos[(False, False)],
    }

    # Fixed marginals: redistribute the second run's cluster members uniformly,
    # keeping every cluster size on both sides of the joint sample fixed.
    expected = Fraction(s1 * s2, total_pairs)
    report['chance_expectation'] = [expected.numerator, expected.denominator]

    observed_together = combos[(True, True)]
    denominator = Fraction(s1 + s2, 2) - expected
    if denominator == 0:
        relations_match = combos[(True, False)] == 0 and combos[(False, True)] == 0
        report['status'] = 'identical' if relations_match else 'undefined'
        report['status_reason'] = (
            'both runs induce the same pairwise relations' if relations_match
            else 'zero chance-corrected variance and relations differ'
        )
        return report

    agreement = Fraction(Fraction(observed_together) - expected, denominator)
    report['agreement'] = [agreement.numerator, agreement.denominator]
    report['status'] = 'scored'
    return report


def agreement_fraction(report):
    """Pass/fail threshold helper; an identical pairwise relation scores full."""
    if report['status'] == 'identical':
        return Fraction(1, 1)
    if report['agreement'] is None:
        return None
    return Fraction(*report['agreement'])
