"""Compose source, reader and evidence operations under a shelf transaction."""
from wearreel.catalogue.service import identifier,object_of,read_pass,read_shelf,pass_record
from wearreel.claim.service import acknowledge,receive,select_window
from wearreel.clusters.drift import drift_report
from wearreel.clusters.service import dossier
from wearreel.mount.service import mount_record
from wearreel.reel.service import print_reel
from wearreel.store.contracts import AlreadySealed,Change
from wearreel.store.service import record_for
from wearreel.trial.plan import TrialRejected,plan_trial
from wearreel.trial.service import print_trial,trial_dossier_view


def model_pass(snapshot,name):
    return read_pass(record_for(snapshot,'passes',name),read_shelf(snapshot['shelf']))


def pass_pair(snapshot,first,second):
    return model_pass(snapshot,identifier(first,'first pass')),model_pass(snapshot,identifier(second,'second pass'))


def put_pass(snapshot,name,payload):
    recorded=read_pass(payload,read_shelf(snapshot['shelf']))
    return Change('passes',recorded.name,pass_record(recorded))


def put_dossier(snapshot,name,payload):
    object_of(payload,('id','first','second','inspector','agreement','families'))
    a,b=pass_pair(snapshot,payload['first'],payload['second'])
    card=dossier(payload,a,b)
    return Change('dossiers',card.name,card.wire())


def print_order(snapshot,name,payload):
    object_of(payload,('id','operator','stock','pieces'),('dossier',))
    card=payload.get('dossier')
    if card is not None:
        card=record_for(snapshot,'dossiers',identifier(card,'dossier'))
    result=print_reel(read_shelf(snapshot['shelf']),payload,card)
    return Change('reels',result['reel'],result)


def print_trial_order(snapshot,name,payload):
    object_of(payload,('id','operator','first','second'),('strategy',))
    shelf=read_shelf(snapshot['shelf'])
    a,b=pass_pair(snapshot,payload['first'],payload['second'])
    plan=plan_trial(shelf,a,b,payload)
    existing=next((record['reel'] for record in snapshot['records']['reels'].values()
                   if record.get('trial') is not None),None)
    if existing is not None:
        raise AlreadySealed(f'trial reel {existing} already seals this trial round')
    result=print_trial(shelf,plan)
    return Change('reels',result['reel'],result)


def insert(snapshot,name,payload):
    object_of(payload,('id','station','orientation','trim_front','trim_back','reel_digest','reel'))
    reel=record_for(snapshot,'reels',identifier(payload['reel'],'reel'))
    mounted=mount_record({k:v for k,v in payload.items() if k!='reel'},reel)
    return Change('mounts',mounted['id'],{**mounted,'reel':reel['reel']})


def on_mount(snapshot,name):
    mounted=record_for(snapshot,'mounts',name)
    return record_for(snapshot,'reels',mounted['reel']),mounted


def reading_context(snapshot,name):
    reel,mounted=on_mount(snapshot,name)
    if reel.get('trial') is not None:
        card=trial_dossier_view(reel)
    else:
        card=record_for(snapshot,'dossiers',reel['dossier']) if reel['dossier'] is not None else None
    return read_shelf(snapshot['shelf']),reel,mounted,card


def drift_view(snapshot,name,payload):
    object_of(payload,('other',))
    a,b=pass_pair(snapshot,name,payload['other'])
    return drift_report(a,b)


def claim(snapshot,name,payload):
    shelf,reel,mounted,card=reading_context(snapshot,name)
    result=receive(shelf,reel,mounted,card,payload)
    return Change('receipts',result['id'],result)


def inspect_claim(snapshot,name,payload):
    shelf,reel,_,card=reading_context(snapshot,name)
    order,span,pieces=select_window(shelf,reel,card,payload)
    return {'id':order.name,'reel':reel['reel'],'purpose':order.purpose,'native':span,'pieces':pieces}


def ack(snapshot,name,payload):
    receipt=record_for(snapshot,'receipts',name)
    return Change('acknowledgements',name,acknowledge(receipt,payload))


UPDATES={'pass':put_pass,'dossier':put_dossier,'print':print_order,'trial':print_trial_order,
         'mount':insert,'claim':claim,'ack':ack}
