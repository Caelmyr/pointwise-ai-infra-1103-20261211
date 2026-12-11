import unittest

from wearreel.reel.service import (edge_inventory, find_contiguous, print_reel, print_usage,
                                   splice_inspection, stock_report, strip_sample)

from fixtures import PIECES, data, reel, shelf, witness


class TestReel(unittest.TestCase):
    def test_stock_capacity_accounts_for_both_blank_leads(self):
        request=data('manual')
        request['stock']['capacity']=15
        with self.assertRaisesRegex(ValueError,'stock'):
            print_reel(shelf(),request)
        self.assertEqual(stock_report(reel())['unused_stock'],0)
        self.assertEqual(print_usage(shelf(),reel())['printed_by_stage']['edge']['cells'],12)

    def test_unrelated_piece_cannot_appear_inside_claim_window(self):
        with self.assertRaisesRegex(ValueError,'contiguous'):
            find_contiguous(reel(),[PIECES[0],PIECES[2]])
        self.assertEqual(find_contiguous(reel(),PIECES[:2]),([2,6],PIECES[:2]))

    def test_changing_material_order_changes_reel_identity(self):
        whole=reel()
        swapped=reel([PIECES[1],PIECES[0],*PIECES[2:]])
        self.assertNotEqual(whole['digest'],swapped['digest'])
        self.assertEqual(strip_sample(swapped,2,4)['values'],[25,26])

    def test_attachment_requires_an_independent_inspector(self):
        raw=data('manual')
        raw['dossier']='card'
        evidence=witness()
        evidence['inspector']=raw['operator']
        with self.assertRaisesRegex(ValueError,'independent inspector'):
            print_reel(shelf(),raw,evidence)

    def test_dossier_cannot_mint_a_partial_cassette(self):
        raw=data('manual')
        raw['dossier']='card'
        raw['pieces'].pop()
        with self.assertRaisesRegex(ValueError,'common observed'):
            print_reel(shelf(),raw,witness())

    def test_empty_window_touches_no_images(self):
        sample=strip_sample(reel(),5,5)
        self.assertEqual(sample['values'],[])
        self.assertEqual(sample['pieces'],[])

    def test_directional_splice_view_records_reversal(self):
        record=reel([PIECES[1],PIECES[0],*PIECES[2:]])
        joint=edge_inventory(shelf(),record)['joints'][0]
        self.assertEqual(joint['condition'],'reverse-order')
        splice=splice_inspection(record,1)['samples'][0]
        self.assertEqual((splice['left_values'],splice['right_values']),([26],[15]))
