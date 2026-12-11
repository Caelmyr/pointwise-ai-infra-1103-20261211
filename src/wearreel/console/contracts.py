"""Request forms and application response."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Reply:
    status: int
    body: object
    mime: str='application/json'


NAMED_GET=frozenset({'summary','groups','reel','stock','mount-status','print-support','receipt','receipt-view','source-profile','pass-inspection','edge-inventory','print-usage','exposures','source-check','handover','mount-ledger','reel-dispatches','lamp-range','receipt-identity'})
NAMED_POST=frozenset({'compare','support','drift','reel-read','mount-read','claim','preview-claim','ack','assigned-pieces','splices','station-check','photometer','head-calibration','contrast'})
SHELF_GET=frozenset({'state','material','deliveries-csv','desks','loads','acquisition-gaps','revision-index'})
SHELF_POST=frozenset({'pass','dossier','print','trial','mount','source-window','recipient-page','acquisition-contact','revision-delta','pending-dispatches','ack-summary'})
WRITES=frozenset({'pass','dossier','print','trial','mount','claim','ack'})


def routes():
    groups=(('GET',SHELF_GET,False),('POST',SHELF_POST,False),('GET',NAMED_GET,True),('POST',NAMED_POST,True))
    output=['GET /healthz','GET /routes','GET /shelves','POST /shelves']
    for method,commands,named in groups:
        for name in sorted(commands):
            output.append(f'{method} /shelves/<shelf>/{name}'+('/<id>' if named else ''))
    return output
