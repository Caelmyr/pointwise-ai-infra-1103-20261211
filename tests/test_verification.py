import unittest

from wearreel.console.service import Console
from wearreel.mount.service import mount_status, reader_slice, tape
from wearreel.mount.transport import read_nominal
from wearreel.reel.service import print_reel
from wearreel.store.contracts import AlreadySealed

from fixtures import data, shelf


def verification_reel():
    """The independent acceptance bench tape, printed a..f in source order."""
    raw = data('manual')
    raw['id'] = 'verify-tape'
    return print_reel(shelf(), raw)


class TestReverseReadout(unittest.TestCase):
    def test_native_and_physical_coordinates_split_forward_and_reverse(self):
        record = verification_reel()
        forward = {'id': 'fwd', 'station': 'bench', 'orientation': 1,
                   'trim_front': 0, 'trim_back': 0, 'reel_digest': record['digest']}
        reverse = {'id': 'rev', 'station': 'bench', 'orientation': -1,
                   'trim_front': 1, 'trim_back': 0, 'reel_digest': record['digest']}
        from wearreel.mount.service import mount_record
        mounted_fwd = mount_record(forward, record)
        mounted_rev = mount_record(reverse, record)

        # forward mount: native window equals the physical window
        out = read_nominal(record, mounted_fwd, [4, 6])
        self.assertEqual((out.native, out.physical, out.values),
                         ((4, 6), (4, 6), (25, 26)))

        # reverse mount with one front blank trimmed: physical [9,11) reads
        # [26,25] straight from the head, restored to original [25,26].
        rev_out = read_nominal(record, mounted_rev, [4, 6])
        self.assertEqual(rev_out.native, (4, 6))
        self.assertEqual(rev_out.physical, (9, 11))
        self.assertEqual(rev_out.values, (25, 26))
        head = tape(record, mounted_rev)[9:11]
        self.assertEqual(head, [26, 25])

    def test_only_blank_cells_may_be_trimmed_and_asymmetry_is_rejected(self):
        record = verification_reel()
        from wearreel.mount.service import mount_record
        with self.assertRaisesRegex(ValueError, 'trim_front'):
            mount_record({'id': 'x', 'station': 'bench', 'orientation': -1,
                          'trim_front': 3, 'trim_back': 0,
                          'reel_digest': record['digest']}, record)
        with self.assertRaisesRegex(ValueError, 'trim_back'):
            mount_record({'id': 'y', 'station': 'bench', 'orientation': 1,
                          'trim_front': 0, 'trim_back': 3,
                          'reel_digest': record['digest']}, record)
        okay = mount_record({'id': 'z', 'station': 'bench', 'orientation': -1,
                             'trim_front': 2, 'trim_back': 1,
                             'reel_digest': record['digest']}, record)
        self.assertEqual(mount_status(record, okay)['leading_blank'], 0)


class TestVerificationBench(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.console = Console(self.directory.name)
        self.console.register(data('shelf'))
        raw = data('manual')
        raw['id'] = 'verify-tape'
        self.record = self.console.perform('rack', 'print', payload=raw)
        self.mount = self.console.perform('rack', 'mount', payload={
            'id': 'acceptance', 'reel': self.record['reel'], 'station': 'verify-bench',
            'orientation': -1, 'trim_front': 1, 'trim_back': 0,
            'reel_digest': self.record['digest']})

    def test_edge_b_claim_delivers_restored_originals_with_physical_proof(self):
        # head-side evidence: the reader literally sees reversed grays
        head = self.console.perform('rack', 'mount-read', 'acceptance',
                                    {'start': 9, 'end': 11})
        self.assertEqual(head['values'], [26, 25])
        self.assertEqual(head['physical'], [9, 11])

        ticket = self.console.perform('rack', 'claim', 'acceptance', {
            'id': 'edge-b-ticket', 'purpose': 'piece', 'recipient': 'inspector',
            'select': ['edge-b']})
        self.assertEqual(ticket['pieces'], ['edge-b'])
        self.assertEqual(ticket['reading']['native'], [4, 6])
        self.assertEqual(ticket['reading']['physical'], [9, 11])
        self.assertEqual(ticket['reading']['values'], [25, 26])

        ack = self.console.perform('rack', 'ack', 'edge-b-ticket', {
            'recipient': 'inspector', 'desk': 'verify-desk',
            'digest': ticket['digest']})
        self.assertEqual(ack['samples'], 2)
        # frozen mount identity governs reel, orientation, trims and digest
        self.assertEqual((self.mount['orientation'], self.mount['trim_front'],
                          self.mount['trim_back']), (-1, 1, 0))
        self.assertEqual(self.mount['reel_digest'], self.record['digest'])

    def test_neighbor_grays_cannot_be_signed_off_as_edge_b(self):
        ticket = self.console.perform('rack', 'claim', 'acceptance', {
            'id': 'edge-b-ticket', 'purpose': 'piece', 'recipient': 'inspector',
            'select': ['edge-b']})
        check = self.console.perform('rack', 'source-check', 'edge-b-ticket')
        self.assertEqual(check['difference_count'], 0)
        self.assertEqual(check['pieces'], ['edge-b'])
        # the delivered sequence is edge-b's own grays, not edge-a/edge-c
        self.assertNotEqual(ticket['reading']['values'], [15, 16])
        self.assertNotEqual(ticket['reading']['values'], [35, 36])

    def test_reopen_and_forgery_matrix_never_rewrites_the_delivery(self):
        ticket = self.console.perform('rack', 'claim', 'acceptance', {
            'id': 'edge-b-ticket', 'purpose': 'piece', 'recipient': 'inspector',
            'select': ['edge-b']})
        digest = ticket['digest']
        reopened = Console(self.directory.name)

        # same ticket id cannot be claimed twice
        with self.assertRaises(AlreadySealed):
            reopened.perform('rack', 'claim', 'acceptance', {
                'id': 'edge-b-ticket', 'purpose': 'piece', 'recipient': 'inspector',
                'select': ['edge-b']})
        # wrong digest cannot acknowledge
        with self.assertRaisesRegex(ValueError, 'issued readout'):
            reopened.perform('rack', 'ack', 'edge-b-ticket',
                             {'recipient': 'inspector', 'desk': 'verify-desk',
                              'digest': '0' * 64})
        # a foreign recipient cannot acknowledge someone else's ticket
        with self.assertRaisesRegex(ValueError, 'issued readout'):
            reopened.perform('rack', 'ack', 'edge-b-ticket',
                             {'recipient': 'intruder', 'desk': 'verify-desk',
                              'digest': digest})
        # duplicate acknowledgement after the real one is sealed
        reopened.perform('rack', 'ack', 'edge-b-ticket',
                         {'recipient': 'inspector', 'desk': 'verify-desk',
                          'digest': digest})
        with self.assertRaises(AlreadySealed):
            reopened.perform('rack', 'ack', 'edge-b-ticket',
                             {'recipient': 'inspector', 'desk': 'verify-desk',
                              'digest': digest})

        stored = reopened.perform('rack', 'receipt', 'edge-b-ticket')
        self.assertEqual(stored['reading']['values'], [25, 26])
        self.assertEqual((stored['reading']['native'], stored['reading']['physical']),
                         ([4, 6], [9, 11]))
        self.assertEqual(stored['digest'], digest)


if __name__ == '__main__':
    unittest.main()
