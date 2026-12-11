"""Prepare read windows and record actual samples received by review desks."""
import hashlib
import json

from wearreel.catalogue.service import identifier,object_of
from wearreel.mount.service import read_nominal
from wearreel.reel.service import find_contiguous

from .contracts import ClaimReceipt
from .validate import intended,read_claim


def select_window(shelf,reel,dossier,raw):
    order=read_claim(raw)
    if reel['operator']==order.recipient:
        raise ValueError('independent recipient required')
    selection=intended(shelf,order,dossier)
    span,pieces=find_contiguous(reel,selection)
    if order.purpose=='seam' and list(order.selection)!=pieces:
        raise ValueError('seam order was lost at assembly')
    return order,span,pieces


def receive(shelf,reel,mounted,dossier,raw):
    order,span,pieces=select_window(shelf,reel,dossier,raw)
    delivered=read_nominal(reel,mounted,span).record()
    payload=[order.name,order.recipient,mounted['id'],reel['digest'],order.purpose,pieces,delivered]
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return ClaimReceipt(order.name,mounted['id'],reel['reel'],order.recipient,order.purpose,
                        tuple(pieces),delivered,digest).record()


def acknowledge(receipt,raw):
    object_of(raw,('recipient','digest','desk'))
    name=identifier(raw['recipient'],'recipient')
    if name!=receipt['recipient'] or raw['digest']!=receipt['digest']:
        raise ValueError('acknowledgement does not identify the issued readout')
    return {'id':receipt['id'],'recipient':name,'desk':identifier(raw['desk'],'review desk'),
            'samples':len(receipt['reading']['values']),'digest':receipt['digest']}


def receipt_view(receipt):
    values=receipt['reading']['values']
    sums=sum(values)
    return {'id':receipt['id'],'reel':receipt['reel'],'purpose':receipt['purpose'],'count':len(values),
            'sum_gray':sums,'max_gray':max(values,default=0),'blank_cells':values.count(0),
            'native':receipt['reading']['native'],'physical':receipt['reading']['physical']}


def source_check(shelf, receipt):
    """Compare the stored delivery with independent source measurements."""
    pieces = [shelf.piece(name) for name in receipt['pieces']]
    native = [cell for piece in pieces for cell in piece.cells]
    observed = receipt['reading']['values']
    differences = []
    for offset in range(max(len(native), len(observed))):
        intended = native[offset] if offset < len(native) else None
        read = observed[offset] if offset < len(observed) else None
        if intended != read:
            differences.append({'offset': offset, 'source_gray': intended, 'delivered_gray': read})
    return {
        'id': receipt['id'], 'pieces': receipt['pieces'],
        'source_count': len(native), 'delivered_count': len(observed),
        'difference_count': len(differences), 'first_discrepancies': differences[:16],
    }


def handover(shelf, receipt, acknowledgement=None):
    reading = receipt['reading']
    rows = []
    offset = 0
    for name in receipt['pieces']:
        piece = shelf.piece(name)
        end = offset + len(piece.cells)
        values = reading['values'][offset:end]
        rows.append({
            'piece': name,
            'stage': piece.stage,
            'delivery_span': [offset, end],
            'read_mean': [sum(values), len(values)] if values else None,
        })
        offset = end
    return {
        'id': receipt['id'], 'recipient': receipt['recipient'],
        'mount': receipt['mount'], 'digest': receipt['digest'],
        'pieces': rows, 'ack_desk': acknowledgement['desk'] if acknowledgement else None,
    }


def contrast_report(receipt, raw):
    object_of(raw, ('from', 'to'))
    values = receipt['reading']['values']
    first = raw['from']
    last = raw['to']
    if type(first) is not int or type(last) is not int or not 0 <= first < last <= len(values):
        raise ValueError('contrast window is outside the issued sample')
    selected = values[first:last]
    steps = [second - first for first, second in zip(selected, selected[1:])]
    nonzero_steps = [step for step in steps if step]
    return {
        'id': receipt['id'],
        'offsets': [first, last],
        'gray_extent': [min(selected), max(selected)],
        'rising': sum(step > 0 for step in nonzero_steps),
        'falling': sum(step < 0 for step in nonzero_steps),
        'unchanged': len(steps) - len(nonzero_steps),
        'largest_jump': max(map(abs, nonzero_steps), default=0),
    }


def receipt_identity(receipt):
    return {
        'id': receipt['id'], 'recipient': receipt['recipient'], 'digest': receipt['digest'],
        'sample_count': len(receipt['reading']['values']),
    }
