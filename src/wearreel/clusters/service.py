"""Compare existing size reports and validate independent dossier provenance."""
from fractions import Fraction

from wearreel.catalogue.service import collection, count, identifier, object_of

from .contracts import Dossier
from .tally import by_stage, export_grouped, occupancy, scope, sizes


def size_report(shelf, recorded):
    return {'id':recorded.name,'model':recorded.model,'shelf':shelf.name,
            **sizes(recorded.assignments).wire(),'stages':by_stage(shelf,recorded)}


def compare(first,second):
    support=scope(first,second)
    a,b=sizes(first.assignments),sizes(second.assignments)
    return {'first':first.name,'second':second.name,**support,
            'size_signature_matches':a.counts==b.counts,'first_sizes':list(a.counts),'second_sizes':list(b.counts)}


def group_sheets(shelf, recorded):
    return {'pass':recorded.name,'shelf':shelf.name,'groups':export_grouped(shelf,recorded)}


def _agreement(raw):
    num,den = collection(raw,'agreement',2,2)
    value = Fraction(count(num,'numerator',-10**20,10**20),count(den,'denominator',1,10**20))
    if not -1 <= value <= 1:
        raise ValueError('agreement outside ratio bounds')
    return value


def dossier(raw,first,second):
    object_of(raw,('id','first','second','inspector','agreement','families'))
    if (raw['first'],raw['second'])!=(first.name,second.name) or first.name==second.name:
        raise ValueError('dossier must identify two different registered passes')
    support=scope(first,second)
    eligible=set(support['joint'])
    seen=set()
    names=set()
    families=[]
    for row in collection(raw['families'],'families',1,1200):
        object_of(row,('id','members'))
        label=identifier(row['id'],'family')
        members=tuple(sorted(identifier(piece,'piece') for piece in collection(row['members'],'members',1,1200)))
        if label in names or len(set(members))!=len(members) or seen.intersection(members):
            raise ValueError('family identities and membership must be disjoint')
        names.add(label)
        seen.update(members)
        families.append((label,members))
    if seen!=eligible:
        raise ValueError('families must cover exactly the jointly observed pieces')
    return Dossier(identifier(raw['id'],'dossier'),first.name,second.name,
                   identifier(raw['inspector'],'inspector'),_agreement(raw['agreement']),tuple(sorted(families)))


def support_matrix(shelf,first,second):
    sides = (dict(first.assignments),dict(second.assignments))
    report = {}
    for item in shelf.pieces:
        counters=report.setdefault(item.stage,{'none':0,'first':0,'second':0,'joint':0,'joint_cells':0})
        l,r=[item.name in side for side in sides]
        counters[{(False,False):'none',(True,False):'first',(False,True):'second',(True,True):'joint'}[l,r]]+=1
        if l and r:
            counters['joint_cells'] += len(item.cells)
    return {'shelf':shelf.name,'passes':[first.name,second.name],'stages':report}


def inspection_sheet(shelf, recorded):
    rows = occupancy(shelf, recorded)
    summary = []
    for item in by_stage(shelf, recorded):
        count = item['absent']
        summary.append({'stage': item['stage'], 'without_prediction': count})
    return {
        'shelf': shelf.name,
        'pass': recorded.name,
        'occupancy': rows,
        'stage_absences': summary,
    }


def assigned_pieces(shelf, recorded, raw):
    object_of(raw, ('group',), ('stage',))
    label = identifier(raw['group'], 'group')
    stage = raw.get('stage')
    if stage is not None:
        stage = identifier(stage, 'stage')
    assignments = dict(recorded.assignments)
    rows = []
    for piece in shelf.pieces:
        if assignments.get(piece.name) != label:
            continue
        if stage is not None and stage != piece.stage:
            continue
        rows.append({
            'piece': piece.name,
            'order': piece.order,
            'stage': piece.stage,
            'cell_count': len(piece.cells),
        })
    return {'pass': recorded.name, 'group': label, 'stage': stage, 'pieces': rows}
