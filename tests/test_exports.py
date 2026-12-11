import csv
import io
import unittest

from wearreel.exports.service import (acknowledgement_summary, delivery_export, desks, inventory, load_report,
                                     mount_ledger, pending_dispatches, recipient_page, reel_dispatches)


class TestExports(unittest.TestCase):
    def setUp(self):
        a={'id':'a','reel':'draw','mount':'dock','recipient':'desk-a','purpose':'seam',
           'pieces':['a1','a2'],'reading':{'values':[1,2,3]},'digest':'da'}
        b={**a,'id':'b','recipient':'desk-b','purpose':'piece','pieces':['a1'],'digest':'db'}
        c={**b,'id':'c','mount':'remote','digest':'dc'}
        self.snapshot={'shelf':{'id':'rack'},'revision':9,'records':{
            'receipts':{r['id']:r for r in (c,b,a)},
            'acknowledgements':{'a': {'id':'a','desk':'desk-0','recipient':'desk-a','samples':3}},
            'mounts':{'dock':{'id':'dock','station':'bench','reel':'draw'},
                      'remote':{'id':'remote','station':'other','reel':'draw'}},
            'reels':{'draw':{'dossier':'d','cells':[0,1,2,3,0]}},
            'dossiers':{'d':{'id':'d','first':'base','second':'later'}},
        }}

    def test_csv_has_sealed_rows_and_status(self):
        parsed=list(csv.DictReader(io.StringIO(delivery_export(self.snapshot))))
        self.assertEqual([row['receipt'] for row in parsed],['a','b','c'])
        self.assertEqual([row['acknowledged'] for row in parsed],['1','0','0'])
        self.assertEqual(parsed[1]['digest'],'db')

    def test_recipient_cursor_follows_stable_lexical_progress(self):
        first=recipient_page(self.snapshot,{'recipient':'desk-b','limit':1})
        second=recipient_page(self.snapshot,{'recipient':'desk-b','limit':1,'after':first['after']})
        self.assertEqual(first['after'],'b')
        self.assertIsNone(second['after'])
        self.assertEqual(second['rows'][0]['identifier'],'c')

    def test_pending_can_filter_independently_by_station_and_purpose(self):
        out=pending_dispatches(self.snapshot,{'station':'bench','purpose':'piece','limit':1})
        self.assertEqual(out['matching'],1)
        self.assertEqual(out['dispatches'][0]['identifier'],'b')
        self.assertEqual(out['dispatches'][0]['station'],'bench')
        self.assertEqual(pending_dispatches(self.snapshot,{'purpose':'seam'})['matching'],0)

    def test_ledger_breaks_out_scope_by_mount(self):
        report=mount_ledger(self.snapshot,'dock')
        self.assertEqual(report['purposes']['piece']['receipts'],['b'])
        self.assertEqual(report['purposes']['seam']['accepted'],['a'])
        self.assertEqual(reel_dispatches(self.snapshot,'draw')['delivery_count'],3)

    def test_load_report_follows_dossier_and_acknowledged_reads(self):
        report=load_report(self.snapshot)
        self.assertEqual(report['pass_dossiers'],{'base':['d'],'later':['d']})
        self.assertEqual(report['reels'][0]['mounts'],['dock','remote'])
        self.assertEqual(report['reels'][0]['acknowledged_reads'],['a'])

    def test_inventory_and_desk_views_share_revision(self):
        self.assertEqual(inventory(self.snapshot)['revision'],desks(self.snapshot)['revision'])
        self.assertEqual(inventory(self.snapshot)['contents']['receipts'],['a','b','c'])
        self.assertEqual([item['accepted'] for item in desks(self.snapshot)['desks']],[1,0])

    def test_ack_summary_sums_only_accepted_cells(self):
        totals=acknowledgement_summary(self.snapshot,{'desk':'desk-0'})['totals']
        self.assertEqual(totals,[{'desk':'desk-0','purpose':'seam','count':1,'cells':3}])
        self.assertEqual(acknowledgement_summary(self.snapshot,{'recipient':'desk-b'})['totals'],[])
