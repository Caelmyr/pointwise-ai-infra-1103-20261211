"""Compile a complete work material reel with physical blank ends."""
from wearreel.catalogue.contracts import MAX_PIECES,MAX_STOCK_CELLS
from wearreel.catalogue.service import collection,count,identifier,object_of

from .contracts import ReelOrder,Span,Stock


def read_stock(raw):
    object_of(raw,('capacity','leader','trailer'))
    capacity=count(raw['capacity'],'capacity',1,MAX_STOCK_CELLS)
    leader=count(raw['leader'],'leader',0,capacity-1)
    trailer=count(raw['trailer'],'trailer',0,capacity-leader-1)
    return Stock(capacity,leader,trailer)


def read_order(raw):
    object_of(raw,('id','operator','stock','pieces'),('dossier',))
    items=tuple(identifier(x,'piece') for x in collection(raw['pieces'],'pieces',1,MAX_PIECES))
    if len(set(items))!=len(items):
        raise ValueError('duplicate piece cannot occupy the reel')
    card=raw.get('dossier')
    return ReelOrder(identifier(raw['id'],'reel'),identifier(raw['operator'],'operator'),read_stock(raw['stock']),
                     items,None if card is None else identifier(card,'dossier'))


def assemble(shelf, order):
    depot={piece.name:piece for piece in shelf.pieces}
    payload=[0]*order.stock.leader
    spans=[]
    for name in order.pieces:
        if name not in depot:
            raise ValueError(f'unknown stock piece {name}')
        piece=depot[name]
        first=len(payload)
        payload.extend(piece.cells)
        spans.append(Span(name,piece.order,first,len(payload)))
    if len(payload)+order.stock.trailer>order.stock.capacity:
        raise ValueError('pieces and blank ends exceed stock capacity')
    payload.extend([0]*order.stock.trailer)
    return [span.record() for span in spans],payload
