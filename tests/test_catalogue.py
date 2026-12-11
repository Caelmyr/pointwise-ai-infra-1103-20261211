import unittest

from wearreel.catalogue.service import (acquisition_contact, acquisition_gaps, material, pass_record,
                                       read_pass, read_shelf, shelf_record, source_profile, source_window)

from fixtures import PIECES, data, shelf


class TestCatalogue(unittest.TestCase):
    def test_source_order_is_explicit(self):
        raw = data('shelf')
        raw['pieces'].reverse()
        parsed = read_shelf(raw)
        self.assertEqual([p.name for p in parsed.pieces], PIECES)
        self.assertEqual(shelf_record(parsed), data('shelf'))

    def test_duplicate_source_identity_is_rejected(self):
        raw = data('shelf')
        raw['pieces'][-1]['id'] = PIECES[0]
        with self.assertRaisesRegex(ValueError, 'duplicate source'):
            read_shelf(raw)

    def test_acquisition_positions_support_gaps(self):
        raw = data('shelf')
        raw['pieces'][-1]['order'] = 8
        parsed = read_shelf(raw)
        self.assertEqual(acquisition_gaps(parsed)['gaps'][0]['span'], [5,8])
        self.assertEqual(source_window(parsed,{'start':4,'end':8})['pieces'][0]['id'],PIECES[4])
        self.assertEqual(len(source_window(parsed,{'start':4,'end':8})['pieces']),1)

    def test_blank_cells_are_not_specimens(self):
        raw = data('shelf')
        raw['pieces'][0]['cells'] = [0,31]
        with self.assertRaisesRegex(ValueError, 'gray cell'):
            read_shelf(raw)
        self.assertEqual(material(shelf())['stage_support']['edge']['cells'],12)

    def test_pass_rows_keyed_by_identity(self):
        raw = data('prior')
        raw['assignments'].reverse()
        keyed = pass_record(read_pass(raw,shelf()))
        self.assertEqual(keyed, data('prior'))
        raw['assignments'][0]['piece'] = raw['assignments'][1]['piece']
        with self.assertRaisesRegex(ValueError,'unique known'):
            read_pass(raw,shelf())

    def test_pass_without_observations_is_representable(self):
        raw = data('prior')
        raw['assignments'].clear()
        recorded = read_pass(raw,shelf())
        self.assertEqual(recorded.assignments,())
        self.assertEqual(pass_record(recorded)['assignments'],[])

    def test_raw_profile_retains_bucket_boundary(self):
        profile = source_profile(shelf(),PIECES[0])
        self.assertEqual(profile['values'],[15,16])
        self.assertEqual(profile['gray_buckets'][:3],[1,1,0])
        sheet = acquisition_contact(shelf(),{'pieces':[PIECES[1],PIECES[0]]})
        self.assertEqual([row['order'] for row in sheet['contact']],[1,0])
