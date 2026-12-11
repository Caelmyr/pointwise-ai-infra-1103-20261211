"""Operation entry shared by the local workbench and HTTP installation."""
from wearreel.catalogue.service import (acquisition_contact, acquisition_gaps, identifier, material,
                                        object_of, read_shelf, shelf_record, source_profile, source_window)
from wearreel.claim.service import contrast_report, handover, receipt_identity, receipt_view, source_check
from wearreel.clusters.service import assigned_pieces, compare, group_sheets, inspection_sheet, size_report, support_matrix
from wearreel.exports.service import (acknowledgement_summary, delivery_export, desks, inventory, load_report,
                                      mount_ledger, pending_dispatches, recipient_page, reel_dispatches)
from wearreel.mount.service import (exposure_scan, head_calibration, lamp_range, mount_status, photometer,
                                    print_support, reader_slice, station_check)
from wearreel.reel.service import edge_inventory, print_usage, splice_inspection, stock_report, strip_sample
from wearreel.store.service import Vault, record_for, revision_delta, revision_index

from .actions import UPDATES,drift_view,inspect_claim,model_pass,on_mount,pass_pair


def _summary(snapshot,name,action):
    source=read_shelf(snapshot['shelf'])
    return action(source,model_pass(snapshot,name))


def _comparison(snapshot,name,payload,action):
    object_of(payload,('other',))
    a,b=pass_pair(snapshot,name,payload['other'])
    if action=='compare':
        return compare(a,b)
    return support_matrix(read_shelf(snapshot['shelf']),a,b)


def _slice(snapshot,name,payload):
    request=object_of(payload,('start','end'))
    return strip_sample(record_for(snapshot,'reels',name),request['start'],request['end'])


def get_view(snapshot,operation,name,payload):
    def shelf():
        return read_shelf(snapshot['shelf'])

    def reel():
        return record_for(snapshot, 'reels', name)

    def receipt():
        return record_for(snapshot, 'receipts', name)

    readers={
        'acquisition-contact':lambda:acquisition_contact(shelf(), payload),
        'acquisition-gaps':lambda:acquisition_gaps(shelf()),
        'source-profile':lambda:source_profile(shelf(), name),
        'pass-inspection':lambda:_summary(snapshot, name, inspection_sheet),
        'assigned-pieces':lambda:assigned_pieces(shelf(), model_pass(snapshot, name), payload),
        'edge-inventory':lambda:edge_inventory(shelf(), reel()),
        'print-usage':lambda:print_usage(shelf(), reel()),
        'splices':lambda:splice_inspection(reel(), object_of(payload, ('radius',))['radius']),
        'exposures':lambda:exposure_scan(*on_mount(snapshot, name)),
        'lamp-range':lambda:lamp_range(*on_mount(snapshot, name)),
        'receipt-identity':lambda:receipt_identity(receipt()),
        'station-check':lambda:station_check(*on_mount(snapshot, name), payload),
        'photometer':lambda:photometer(*on_mount(snapshot, name), payload),
        'head-calibration':lambda:head_calibration(*on_mount(snapshot, name), payload),
        'source-check':lambda:source_check(shelf(), receipt()),
        'handover':lambda:handover(shelf(), receipt(), snapshot['records']['acknowledgements'].get(name)),
        'contrast':lambda:contrast_report(receipt(), payload),
        'mount-ledger':lambda:mount_ledger(snapshot, name),
        'reel-dispatches':lambda:reel_dispatches(snapshot, reel()['reel']),
        'pending-dispatches':lambda:pending_dispatches(snapshot, payload),
        'ack-summary':lambda:acknowledgement_summary(snapshot, payload),
        'revision-index':lambda:revision_index(snapshot),
        'revision-delta':lambda:revision_delta(snapshot, payload),
        'summary':lambda:_summary(snapshot,name,size_report),
        'groups':lambda:_summary(snapshot,name,group_sheets),
        'compare':lambda:_comparison(snapshot,name,payload,'compare'),
        'support':lambda:_comparison(snapshot,name,payload,'support'),
        'drift':lambda:drift_view(snapshot,name,payload),
        'material':lambda:material(read_shelf(snapshot['shelf'])),
        'source-window':lambda:source_window(read_shelf(snapshot['shelf']),payload),
        'recipient-page':lambda:recipient_page(snapshot,payload),
        'reel':lambda:record_for(snapshot,'reels',name),
        'stock':lambda:stock_report(record_for(snapshot,'reels',name)),
        'reel-read':lambda:_slice(snapshot,name,payload),
        'mount-status':lambda:mount_status(*on_mount(snapshot,name)),
        'print-support':lambda:print_support(*on_mount(snapshot,name)),
        'mount-read':lambda:reader_slice(*on_mount(snapshot,name),payload),
        'preview-claim':lambda:inspect_claim(snapshot,name,payload),
        'receipt':lambda:record_for(snapshot,'receipts',name),
        'receipt-view':lambda:receipt_view(record_for(snapshot,'receipts',name)),
        'state':lambda:inventory(snapshot),
        'desks':lambda:desks(snapshot),
        'loads':lambda:load_report(snapshot),
        'deliveries-csv':lambda:delivery_export(snapshot),
    }
    return readers[operation]()


class Console:
    def __init__(self,path):
        self.vault=Vault(path)

    def register(self,raw):
        return self.vault.create(shelf_record(read_shelf(raw)))

    def perform(self,shelf,operation,name=None,payload=None):
        shelf=identifier(shelf,'shelf')
        if name is not None:
            name=identifier(name,'record')
        if operation in UPDATES:
            return self.vault.transact(shelf,lambda state:UPDATES[operation](state,name,payload))
        return get_view(self.vault.snapshot(shelf),operation,name,payload)
