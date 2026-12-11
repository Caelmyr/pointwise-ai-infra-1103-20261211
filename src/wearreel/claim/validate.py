"""Check semantic eligibility before spending an uninterrupted read."""
from wearreel.catalogue.service import collection,identifier,object_of

from .contracts import ClaimOrder


def read_claim(raw):
    object_of(raw,('id','purpose','recipient','select'))
    purpose=identifier(raw['purpose'],'purpose')
    length={'piece':1,'family':1,'seam':2}.get(purpose)
    if length is None:
        raise ValueError('unknown reading purpose')
    values=tuple(identifier(x,'selection') for x in collection(raw['select'],'select',length,length))
    if len(set(values))!=length:
        raise ValueError('selection contains duplicates')
    return ClaimOrder(identifier(raw['id'],'claim'),purpose,identifier(raw['recipient'],'recipient'),values)


def intended(shelf,order,dossier):
    if order.purpose=='family':
        if dossier is None:
            raise ValueError('family reading needs a dossier')
        mapping={family['id']:family['members'] for family in dossier['families']}
        if order.selection[0] not in mapping:
            raise ValueError('unknown certified family')
        return mapping[order.selection[0]]
    sequence=[piece.name for piece in shelf.pieces]
    if any(piece not in sequence for piece in order.selection):
        raise ValueError('unknown source piece')
    if order.purpose=='seam':
        first,second=map(sequence.index,order.selection)
        if second-first!=1:
            raise ValueError('wear seam requires an original successor')
    return order.selection
