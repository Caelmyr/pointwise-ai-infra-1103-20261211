"""Summarize unnamed groups without assuming a shared ID space."""
from collections import Counter

from .contracts import Inventory


def sizes(pairs):
    counts = Counter(group for _,group in pairs)
    population = sum(counts.values())
    return Inventory(population,len(counts),tuple(sorted(counts.values())),max(counts.values(),default=0))


def scope(first,second):
    left,right = dict(first.assignments),dict(second.assignments)
    return {'joint':sorted(left.keys()&right.keys()),'first_only':sorted(left.keys()-right.keys()),
            'second_only':sorted(right.keys()-left.keys())}


def by_stage(shelf, recorded):
    data = dict(recorded.assignments)
    grouped = {}
    missed = Counter()
    for piece in shelf.pieces:
        items = grouped.setdefault(piece.stage, [])
        if piece.name in data:
            items.append((piece.name,data[piece.name]))
        else:
            missed[piece.stage] += 1
    return [{'stage':stage,**sizes(items).wire(),'absent':missed[stage]}
            for stage,items in sorted(grouped.items())]


def export_grouped(shelf, data):
    assignments = dict(data.assignments)
    groups = {}
    for piece in shelf.pieces:
        if piece.name in assignments:
            groups.setdefault(assignments[piece.name], []).append(piece)
    return [{'id':name,'members':[p.name for p in group], 'cells':sum(len(p.cells) for p in group),
             'stages':sorted({p.stage for p in group})} for name,group in sorted(groups.items())]


def occupancy(shelf, recorded):
    """Display per-stage occupancy and source gray support for a single model."""
    assignments = dict(recorded.assignments)
    counts = {}
    for piece in shelf.pieces:
        label = assignments.get(piece.name)
        if label is None:
            continue
        stage = counts.setdefault(piece.stage, {})
        entry = stage.setdefault(label, [0, 0, 0])
        entry[0] += 1
        entry[1] += len(piece.cells)
        entry[2] += sum(piece.cells)
    result = []
    for stage, entries in sorted(counts.items()):
        for label, measure in sorted(entries.items()):
            pieces, cells, total_gray = measure
            result.append({
                'stage': stage, 'group': label, 'pieces': pieces,
                'cells': cells, 'gray_total': total_gray,
            })
    return result
