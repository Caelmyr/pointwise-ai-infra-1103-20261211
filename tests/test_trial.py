import unittest

from wearreel.console.service import Console
from wearreel.store.contracts import AlreadySealed
from wearreel.trial.plan import FAMILY_HOLD, SOURCE_ORDER, TrialRejected, plan_trial
from wearreel.trial.service import print_trial

from fixtures import PIECES, data, shelf


def passes(console):
    for name in ('prior', 'stable', 'mixed'):
        console.perform('rack', 'pass', payload=data(name))


class TestTrialPlan(unittest.TestCase):
    def setUp(self):
        self.shelf = shelf()

    def _passes(self):
        from wearreel.catalogue.service import read_pass
        return (read_pass(data('prior'), self.shelf), read_pass(data('stable'), self.shelf))

    def test_families_are_identity_based_and_label_changes_cannot_move_members(self):
        first, second = self._passes()
        raw = {'id': 'tape', 'operator': 'night-printer', 'first': 'prior', 'second': 'stable'}
        plan = plan_trial(self.shelf, first, second, raw)
        membership = sorted((family.name, family.members) for family in plan.families)
        renamed = data('stable')
        for row in renamed['assignments']:
            row['group'] = 'new-' + row['group']
        from wearreel.catalogue.service import read_pass
        replan = plan_trial(self.shelf, first, read_pass(renamed, self.shelf),
                            {**raw, 'id': 'tape-2'})
        self.assertEqual(sorted((f.name, f.members) for f in replan.families), membership)
        # display labels are carried but are not the identity
        self.assertEqual(plan.families[0].record()['label']['first'], 'g1')

    def test_sub_threshold_run_is_refused_without_a_plan(self):
        from wearreel.catalogue.service import read_pass
        first = read_pass(data('prior'), self.shelf)
        mixed = read_pass(data('mixed'), self.shelf)
        with self.assertRaisesRegex(TrialRejected, '3/4'):
            plan_trial(self.shelf, first, mixed,
                       {'id': 'tape', 'operator': 'night-printer',
                        'first': 'prior', 'second': 'mixed'})

    def test_incomplete_joint_coverage_is_refused(self):
        from wearreel.catalogue.service import read_pass
        first = read_pass(data('prior'), self.shelf)
        partial_raw = data('stable')
        partial_raw['assignments'].pop()
        partial = read_pass(partial_raw, self.shelf)
        with self.assertRaisesRegex(TrialRejected, 'joint coverage'):
            plan_trial(self.shelf, first, partial,
                       {'id': 'tape', 'operator': 'night-printer',
                        'first': 'prior', 'second': 'stable'})

    def test_family_hold_keeps_every_family_and_records_the_seam_tradeoff(self):
        first, second = self._passes()
        plan = plan_trial(self.shelf, first, second,
                          {'id': 'tape', 'operator': 'night-printer',
                           'first': 'prior', 'second': 'stable'})
        self.assertEqual(plan.strategy, FAMILY_HOLD)
        record = print_trial(self.shelf, plan)
        commitment = record['trial']['commitments']
        self.assertEqual(len(record['cells']), 16)
        self.assertEqual([row['family'] for row in commitment['families']
                          if row['contiguous']],
                         [family.name for family in plan.families])
        self.assertEqual(commitment['deliverable']['seams'],
                         [['edge-b', 'edge-c'], ['edge-d', 'edge-e']])
        lost = {tuple(row['seam']) for row in commitment['undeliverable']['seams']}
        self.assertEqual(lost, {('edge-a', 'edge-b'), ('edge-c', 'edge-d'), ('edge-e', 'edge-f')})
        self.assertEqual(commitment['undeliverable']['families'], [])

    def test_source_order_keeps_all_seams_and_sacrifices_families(self):
        first, second = self._passes()
        plan = plan_trial(self.shelf, first, second,
                          {'id': 'tape', 'operator': 'night-printer',
                           'first': 'prior', 'second': 'stable', 'strategy': SOURCE_ORDER})
        record = print_trial(self.shelf, plan)
        commitment = record['trial']['commitments']
        self.assertEqual(commitment['piece_order'], PIECES)
        self.assertEqual(len(commitment['deliverable']['seams']), 5)
        self.assertEqual(commitment['deliverable']['families'], [])
        self.assertEqual(len(commitment['undeliverable']['families']), 3)


class TestTrialConsole(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.console = Console(self.directory.name)
        self.console.register(data('shelf'))
        passes(self.console)

    def request(self, **overrides):
        body = {'id': 'night-tape', 'operator': 'night-printer',
                'first': 'prior', 'second': 'stable'}
        body.update(overrides)
        return body

    def test_rejected_request_creates_no_reel_and_keeps_revision(self):
        before = self.console.perform('rack', 'state')['revision']
        with self.assertRaisesRegex(ValueError, '3/4'):
            self.console.perform('rack', 'trial',
                                 payload=self.request(second='mixed', id='night-tape'))
        after = self.console.perform('rack', 'state')
        self.assertEqual(after['revision'], before)
        self.assertNotIn('night-tape', after['contents']['reels'])

    def test_one_trial_round_seals_one_reel_and_manual_prints_survive(self):
        record = self.console.perform('rack', 'trial', payload=self.request())
        self.assertEqual(record['reel'], 'night-tape')
        with self.assertRaises(AlreadySealed):
            self.console.perform('rack', 'trial', payload=self.request(id='second-tape'))
        # historical manual business still works on the same shelf
        manual = self.console.perform('rack', 'print', payload=data('manual'))
        self.assertIsNone(manual.get('trial'))

    def test_both_review_desks_run_against_the_single_frozen_tape(self):
        record = self.console.perform('rack', 'trial', payload=self.request())
        mounted = self.console.perform('rack', 'mount', payload={
            'id': 'night-slot', 'reel': record['reel'], 'station': 'microscope',
            'orientation': 1, 'trim_front': 0, 'trim_back': 0,
            'reel_digest': record['digest']})

        # process desk: two of the five seams are real continuous windows
        ok = self.console.perform('rack', 'claim', 'night-slot', {
            'id': 'seam-bc', 'purpose': 'seam', 'recipient': 'process-desk',
            'select': ['edge-b', 'edge-c']})
        self.assertEqual(ok['reading']['values'], [25, 26, 35, 36])
        with self.assertRaisesRegex(ValueError, 'contiguous'):
            self.console.perform('rack', 'claim', 'night-slot', {
                'id': 'seam-ab', 'purpose': 'seam', 'recipient': 'process-desk',
                'select': ['edge-a', 'edge-b']})

        # modeling desk: each family is one contiguous window on the same tape
        family = record['trial']['families'][0]['id']
        ticket = self.console.perform('rack', 'claim', 'night-slot', {
            'id': 'family-one', 'purpose': 'family', 'recipient': 'modeling-desk',
            'select': [family]})
        self.assertEqual(ticket['pieces'], ['edge-a', 'edge-d'])
        self.assertEqual(ticket['reading']['values'], [15, 16, 45, 46])

        # a failed claim never seals a ticket
        self.assertNotIn('seam-ab', self.console.perform('rack', 'state')['contents']['receipts'])

    def test_commitments_remain_queryable_after_reopening(self):
        record = self.console.perform('rack', 'trial', payload=self.request())
        reopened = Console(self.directory.name)
        fetched = reopened.perform('rack', 'reel', record['reel'])
        self.assertEqual(fetched['trial']['commitments']['piece_order'],
                         record['trial']['commitments']['piece_order'])
        self.assertEqual(fetched['digest'], record['digest'])


if __name__ == '__main__':
    unittest.main()
