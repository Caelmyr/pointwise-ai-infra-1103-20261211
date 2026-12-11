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
    physical=tape(reel,mounted)
    start=count(span[0],'from',0,len(physical))
    end=count(span[1],'to',start+1,len(physical))
    return Readout((start,end),(start,end),tuple(physical[start:end]))
