import unittest

from wearreel.claim.service import (acknowledge, contrast_report, handover, receipt_identity,
                                   receipt_view, receive, select_window, source_check)

from fixtures import PIECES, claim, inserted, reel, shelf, witness


class TestClaim(unittest.TestCase):
    def test_accepting_original_successor_spends_actual_read(self):
        record=reel()
        issued=receive(shelf(),record,inserted(record),None,claim('seam',PIECES[:2]))
        self.assertEqual(issued['reading']['values'],[15,16,25,26])
        self.assertEqual(receipt_view(issued)['native'],[2,6])
        self.assertEqual(source_check(shelf(),issued)['difference_count'],0)

    def test_seam_requires_original_successor(self):
        record=reel([PIECES[0],PIECES[2],PIECES[1]])
        with self.assertRaisesRegex(ValueError,'original successor'):
            select_window(shelf(),record,None,claim('seam',[PIECES[0],PIECES[2]]))

    def test_reversed_splice_order_cannot_claim_source_seam(self):
        record=reel([PIECES[1],PIECES[0],*PIECES[2:]])
        with self.assertRaisesRegex(ValueError,'order was lost'):
            select_window(shelf(),record,None,claim('seam',PIECES[:2]))

    def test_unreviewed_family_is_unavailable(self):
        with self.assertRaisesRegex(ValueError,'needs a dossier'):
            select_window(shelf(),reel(),None,claim('family',['g1']))
        with self.assertRaisesRegex(ValueError,'unknown certified family'):
            select_window(shelf(),reel(),witness(),claim('family',['g4']))

    def test_family_can_be_issued_as_one_actual_window(self):
        record=reel([PIECES[0],PIECES[3],*PIECES[1:3],*PIECES[4:]])
        issued=receive(shelf(),record,inserted(record),witness(),claim('family',['g1']))
        self.assertEqual(issued['pieces'],[PIECES[0],PIECES[3]])
        self.assertEqual(issued['reading']['values'],[15,16,45,46])
        self.assertEqual(contrast_report(issued,{'from':1,'to':4})['largest_jump'],29)

    def test_acknowledgement_checks_digest_and_recipient(self):
        record=reel()
        issued=receive(shelf(),record,inserted(record),None,claim())
        payload={'recipient':'reviewer','digest':issued['digest'],'desk':'review'}
        for altered in ({**payload,'digest':'invalid'},{**payload,'recipient':'other'}):
            with self.subTest(altered=altered), self.assertRaisesRegex(ValueError,'issued readout'):
                acknowledge(issued,altered)
        ack=acknowledge(issued,payload)
        self.assertEqual(ack['samples'],2)
        self.assertEqual(receipt_identity(issued)['digest'],ack['digest'])
        self.assertEqual(handover(shelf(),issued,ack)['ack_desk'],'review')

    def test_impression_operator_cannot_take_own_delivery(self):
        record=reel()
        request={**claim(),'recipient':record['operator']}
        with self.assertRaisesRegex(ValueError,'independent recipient'):
            select_window(shelf(),record,None,request)
