"""Convert a frozen reel into actual read-head cells."""
import re

from wearreel.catalogue.service import count,identifier,object_of

from .contracts import Insertion,Readout

_HEX = re.compile(r'[0-9a-f]{64}\Z')


def insertion(raw, reel):
    object_of(raw,('id','station','orientation','trim_front','trim_back','reel_digest'))
    orientation = count(raw['orientation'],'orientation',-1,1)
    if not orientation:
        raise ValueError('orientation must be +1 or -1')
    digest=raw['reel_digest']
    if not isinstance(digest,str) or not _HEX.fullmatch(digest) or digest!=reel['digest']:
        raise ValueError('reader mounted a different edition of the reel')
    blank=(reel['stock']['leader'],reel['stock']['trailer'])[::orientation]
    return Insertion(identifier(raw['id'],'mount'),identifier(raw['station'],'station'),orientation,
                     count(raw['trim_front'],'trim_front',0,blank[0]),
                     count(raw['trim_back'],'trim_back',0,blank[1]),digest)


def tape(reel, mount):
    if mount['reel_digest']!=reel['digest']:
        raise ValueError('reel does not match insertion')
    ordered=reel['cells'][::mount['orientation']]
    return ordered[mount['trim_front']:len(ordered)-mount['trim_back']]


def read_nominal(reel, mounted, span):
    """Read a window expressed in the original reel's native coordinates.

    The physical window is where the head actually sits on the mounted tape;
    the delivered values are restored to original piece order and direction,
    so a reversed insertion hands the claimant the original gray sequence even
    though the head traverses the strip backwards.
    """
    native_cells = len(reel['cells'])
    start = count(span[0], 'from', 0, native_cells)
    end = count(span[1], 'to', start + 1, native_cells)
    orientation = mounted['orientation']
    if orientation == 1:
        physical_start = start + mounted['trim_front']
        physical_end = end + mounted['trim_front']
    else:
        physical_start = native_cells - end - mounted['trim_front']
        physical_end = native_cells - start - mounted['trim_front']
    physical = tape(reel, mounted)
    observed = tuple(physical[physical_start:physical_end])
    values = observed[::-1] if orientation == -1 else observed
    return Readout((start, end), (physical_start, physical_end), values)
