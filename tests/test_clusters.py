import unittest

from wearreel.catalogue.service import read_pass
from wearreel.clusters.service import (assigned_pieces, compare, dossier, group_sheets,
                                      inspection_sheet, size_report, support_matrix)

from fixtures import PIECES, data, pass_recorded, shelf, witness


class TestClusters(unittest.TestCase):
    def test_label_and_row_orders_do_not_change_size_view(self):
        baseline = pass_recorded('prior')
        renamed = data('stable')
        renamed['assignments'].reverse()
        comparison = compare(baseline, read_pass(renamed,shelf()))
        self.assertTrue(comparison['size_signature_matches'])
        self.assertEqual(comparison['joint'],PIECES)
        self.assertEqual(comparison['first_only'],[])

    def test_empty_effective_support_remains_empty(self):
        raw = data('stable')
        raw['assignments'].clear()
        empty = read_pass(raw,shelf())
        first = pass_recorded('prior')
        self.assertEqual(compare(first,empty)['joint'],[])
        self.assertEqual(size_report(shelf(),empty)['coverage'],0)
        self.assertEqual(support_matrix(shelf(),first,empty)['stages']['edge']['joint_cells'],0)

    def test_support_separates_absent_sides(self):
        a,b = data('prior'),data('stable')
        del a['assignments'][1:3]
        del b['assignments'][:2]
        support = support_matrix(shelf(),read_pass(a,shelf()),read_pass(b,shelf()))['stages']['edge']
        self.assertEqual(support,{'none':1,'first':1,'second':1,'joint':3,'joint_cells':6})

    def test_dossier_cannot_switch_its_passes(self):
        evidence = witness()
        evidence['second'] = 'mixed'
        with self.assertRaisesRegex(ValueError,'registered passes'):
            dossier(evidence,pass_recorded('prior'),pass_recorded('stable'))

    def test_dossier_rejects_overlapping_families(self):
        evidence = witness()
        evidence['families'][1]['members'][0] = PIECES[0]
        with self.assertRaisesRegex(ValueError,'disjoint'):
            dossier(evidence,pass_recorded('prior'),pass_recorded('stable'))

    def test_dossier_rejects_unwitnessed_items(self):
        evidence = witness()
        partial = data('stable')
        partial['assignments'].pop()
        with self.assertRaisesRegex(ValueError,'jointly observed'):
            dossier(evidence,pass_recorded('prior'),read_pass(partial,shelf()))

    def test_individual_group_sheet_distinguishes_members(self):
        pic = inspection_sheet(shelf(),pass_recorded('prior'))
        self.assertEqual(pic['occupancy'][0]['gray_total'],122)
        group = group_sheets(shelf(),pass_recorded('prior'))['groups'][0]
        self.assertEqual(group['members'],[PIECES[0],PIECES[3]])
        members = assigned_pieces(shelf(),pass_recorded('stable'),{'group':'p6','stage':'edge'})
        self.assertEqual([row['piece'] for row in members['pieces']],group['members'])
