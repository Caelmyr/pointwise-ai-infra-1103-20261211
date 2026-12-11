from tempfile import TemporaryDirectory
import unittest

from wearreel.console.http import dispatch
from wearreel.console.service import Console

from fixtures import data


def post(console, route, payload):
    return dispatch(console, 'POST', '/shelves/rack/' + route, payload)


def get(console, route):
    return dispatch(console, 'GET', '/shelves/rack/' + route)


class TestTrialHttp(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.console = Console(self.directory.name)
        self.console.register(data('shelf'))
        for name in ('prior', 'stable', 'mixed'):
            self.assertEqual(post(self.console, 'pass', data(name)).status, 201)

    def test_drift_endpoint_reports_exact_ratios(self):
        stable = post(self.console, 'drift/prior', {'other': 'stable'})
        self.assertEqual(stable.status, 200)
        self.assertEqual(stable.body['agreement'], [1, 1])
        mixed = post(self.console, 'drift/prior', {'other': 'mixed'})
        self.assertEqual(mixed.body['agreement'], [-1, 4])

    def test_refused_trial_is_400_without_state_growth(self):
        reply = post(self.console, 'trial',
                     {'id': 'bad', 'operator': 'night-printer',
                      'first': 'prior', 'second': 'mixed'})
        self.assertEqual(reply.status, 400)
        self.assertIn('3/4', reply.body['error'])
        self.assertEqual(get(self.console, 'state').body['contents']['reels'], [])

    def test_trial_tape_mount_and_claims_are_persisted(self):
        tape = post(self.console, 'trial',
                    {'id': 'night-tape', 'operator': 'night-printer',
                     'first': 'prior', 'second': 'stable'})
        self.assertEqual(tape.status, 201)
        second = post(self.console, 'trial',
                      {'id': 'night-tape-2', 'operator': 'night-printer',
                       'first': 'prior', 'second': 'stable'})
        self.assertEqual(second.status, 409)
        mount = post(self.console, 'mount', {
            'id': 'slot', 'reel': 'night-tape', 'station': 'microscope',
            'orientation': 1, 'trim_front': 0, 'trim_back': 0,
            'reel_digest': tape.body['digest']})
        self.assertEqual(mount.status, 201)

        family = tape.body['trial']['families'][0]['id']
        ticket = post(self.console, 'claim/slot', {
            'id': 'f1', 'purpose': 'family', 'recipient': 'modeling-desk',
            'select': [family]})
        self.assertEqual(ticket.status, 201)
        self.assertEqual(ticket.body['reading']['values'], [15, 16, 45, 46])

        # reopen: commitments and the sealed ticket are still queryable
        reopened = Console(self.directory.name)
        record = get(reopened, 'reel/night-tape')
        self.assertEqual(record.status, 200)
        self.assertEqual(record.body['trial']['commitments']['deliverable']['families'],
                         [row['family'] for row in record.body['trial']['commitments']['families']])
        self.assertEqual(get(reopened, 'receipt/f1').body['digest'], ticket.body['digest'])

    def test_manual_attachment_business_still_runs_alongside_trials(self):
        post(self.console, 'trial',
             {'id': 'night-tape', 'operator': 'night-printer',
              'first': 'prior', 'second': 'stable'})
        manual = post(self.console, 'print', data('manual'))
        self.assertEqual(manual.status, 201)
        self.assertIsNone(manual.body.get('trial'))
        self.assertIsNotNone(manual.body['digest'])


class TestVerificationHttp(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.console = Console(self.directory.name)
        self.console.register(data('shelf'))
        raw = data('manual')
        raw['id'] = 'verify-tape'
        self.tape = post(self.console, 'print', raw).body
        self.mount = post(self.console, 'mount', {
            'id': 'acceptance', 'reel': 'verify-tape', 'station': 'verify-bench',
            'orientation': -1, 'trim_front': 1, 'trim_back': 0,
            'reel_digest': self.tape['digest']}).body

    def test_reverse_claim_records_both_windows_and_restored_order(self):
        head = post(self.console, 'mount-read/acceptance', {'start': 9, 'end': 11})
        self.assertEqual(head.body['values'], [26, 25])
        ticket = post(self.console, 'claim/acceptance',
                      {'id': 'edge-b-ticket', 'purpose': 'piece',
                       'recipient': 'inspector', 'select': ['edge-b']})
        self.assertEqual(ticket.status, 201)
        self.assertEqual(ticket.body['reading'],
                         {'native': [4, 6], 'physical': [9, 11], 'values': [25, 26]})

    def test_forward_mount_keeps_native_equal_to_physical(self):
        mount = post(self.console, 'mount', {
            'id': 'forward', 'reel': 'verify-tape', 'station': 'other-bench',
            'orientation': 1, 'trim_front': 0, 'trim_back': 0,
            'reel_digest': self.tape['digest']}).body
        ticket = post(self.console, 'claim/forward',
                      {'id': 'edge-a-ticket', 'purpose': 'piece',
                       'recipient': 'inspector', 'select': ['edge-a']})
        self.assertEqual(ticket.body['reading'],
                         {'native': [2, 4], 'physical': [2, 4], 'values': [15, 16]})


if __name__ == '__main__':
    unittest.main()
