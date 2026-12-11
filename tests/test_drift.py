import unittest
from fractions import Fraction

from wearreel.catalogue.service import read_pass
from wearreel.clusters.drift import agreement_fraction, drift_report

from fixtures import PIECES, data, pass_recorded, shelf


class TestDrift(unittest.TestCase):
    def test_stable_runs_score_full_agreement(self):
        report = drift_report(pass_recorded('prior'), pass_recorded('stable'))
        self.assertEqual(report['support'], 6)
        self.assertEqual(report['first_only'], [])
        self.assertEqual(report['second_only'], [])
        self.assertEqual(report['total_pairs'], 15)
        self.assertEqual(report['pair_combinations'],
                         {'same_same': 3, 'same_different': 0,
                          'different_same': 0, 'different_different': 12})
        self.assertEqual(report['same_cluster_pairs'], {'first': 3, 'second': 3})
        self.assertEqual(report['joint_cluster_sizes'],
                         {'first': [2, 2, 2], 'second': [2, 2, 2]})
        self.assertEqual(report['chance_expectation'], [3, 5])
        self.assertEqual(report['agreement'], [1, 1])
        self.assertEqual(agreement_fraction(report), Fraction(1, 1))

    def test_mixed_runs_score_negative_quarter(self):
        report = drift_report(pass_recorded('prior'), pass_recorded('mixed'))
        self.assertEqual(report['pair_combinations'],
                         {'same_same': 0, 'same_different': 3,
                          'different_same': 3, 'different_different': 9})
        self.assertEqual(report['agreement'], [-1, 4])
        self.assertEqual(agreement_fraction(report), Fraction(-1, 4))

    def test_renaming_and_reordering_keep_the_diagnosis(self):
        baseline = drift_report(pass_recorded('prior'), pass_recorded('mixed'))
        raw = data('mixed')
        raw['assignments'].reverse()
        for row in raw['assignments']:
            row['group'] = 'other-' + row['group']
        replayed = drift_report(pass_recorded('prior'), read_pass(raw, shelf()))
        self.assertEqual(replayed['pair_combinations'], baseline['pair_combinations'])
        self.assertEqual(replayed['agreement'], baseline['agreement'])

    def test_single_side_observations_have_no_support(self):
        partial = data('stable')
        partial['assignments'] = partial['assignments'][:1]
        report = drift_report(pass_recorded('prior'), read_pass(partial, shelf()))
        self.assertEqual((report['support'], report['total_pairs']), (1, 0))
        self.assertIsNone(report['agreement'])
        self.assertEqual(report['status'], 'unsupported')

    def test_two_pieces_identically_grouped_is_complete_agreement(self):
        tiny_a = {'id': 'a', 'model': 'm', 'assignments': [
            {'piece': PIECES[0], 'group': 'x'}, {'piece': PIECES[1], 'group': 'x'}]}
        tiny_b = {'id': 'b', 'model': 'm', 'assignments': [
            {'piece': PIECES[0], 'group': 'y'}, {'piece': PIECES[1], 'group': 'y'}]}
        report = drift_report(read_pass(tiny_a, shelf()), read_pass(tiny_b, shelf()))
        self.assertEqual(report['status'], 'identical')
        self.assertEqual(agreement_fraction(report), Fraction(1, 1))

    def test_single_cluster_on_both_sides_is_complete_agreement(self):
        one = {'id': 'one', 'model': 'm', 'assignments': [
            {'piece': name, 'group': 'x'} for name in PIECES]}
        two = {'id': 'two', 'model': 'm', 'assignments': [
            {'piece': name, 'group': 'y'} for name in PIECES]}
        report = drift_report(read_pass(one, shelf()), read_pass(two, shelf()))
        self.assertEqual(report['status'], 'identical')
        self.assertIsNone(report['agreement'])
        self.assertEqual(report['chance_expectation'], [15, 1])
        self.assertEqual(report['pair_combinations']['same_same'], 15)

    def test_unilateral_absences_are_counted_on_each_side(self):
        a, b = data('prior'), data('stable')
        del a['assignments'][1:3]
        del b['assignments'][:2]
        report = drift_report(read_pass(a, shelf()), read_pass(b, shelf()))
        self.assertEqual(report['support'], 3)
        self.assertEqual(report['first_only'], ['edge-a'])
        self.assertEqual(report['second_only'], ['edge-c'])
        self.assertEqual(report['total_pairs'], 3)


if __name__ == '__main__':
    unittest.main()
