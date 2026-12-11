from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from wearreel.store.contracts import AlreadySealed, BadSnapshot, Change, Missing
from wearreel.store.service import Vault, record_for, revision_delta, revision_index
from wearreel.store.snapshot import encode

from fixtures import data


class TestStore(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.vault=Vault(self.temp.name)
        self.source=data('shelf')
        self.vault.create(self.source)

    def seal(self, key):
        self.vault.transact('rack',lambda _:Change('receipts',key,{'id':key}))

    def test_reopen_preserves_the_sealed_receipt(self):
        self.seal('first')
        reopened=Vault(self.temp.name)
        self.assertEqual(reopened.list_shelves(),['rack'])
        self.assertEqual(record_for(reopened.snapshot('rack'),'receipts','first'),{'id':'first'})
        with self.assertRaises(AlreadySealed):
            reopened.transact('rack',lambda _:Change('receipts','first',{'id':'wrong'}))
        self.assertEqual(reopened.snapshot('rack')['revision'],1)

    def test_bad_hash_cannot_load_snapshot(self):
        self.seal('first')
        path=Path(self.temp.name)/'rack.rack'
        wrapped=json.loads(path.read_text())
        wrapped['body']['records']['receipts']['first']['id']='modified'
        path.write_text(json.dumps(wrapped))
        with self.assertRaises(BadSnapshot):
            self.vault.snapshot('rack')

    def test_failed_change_leaves_generation_intact(self):
        def abort(state):
            state['records']['receipts']['ghost']={'id':'ghost'}
            raise RuntimeError('interlock')
        with self.assertRaisesRegex(RuntimeError,'interlock'):
            self.vault.transact('rack',abort)
        snap=self.vault.snapshot('rack')
        self.assertEqual(snap['revision'],0)
        with self.assertRaises(Missing):
            record_for(snap,'receipts','ghost')

    def test_two_writers_seal_only_once(self):
        entry=Barrier(2)
        def writer():
            entry.wait(timeout=2)
            try:
                self.seal('joint')
            except AlreadySealed:
                return 'sealed'
            return 'new'
        with ThreadPoolExecutor(2) as pool:
            completions=[pool.submit(writer) for _ in range(2)]
            self.assertCountEqual([job.result(timeout=2) for job in completions],['sealed','new'])
        self.assertEqual(self.vault.snapshot('rack')['revision'],1)

    def test_revision_delta_detects_rewritten_predecessor(self):
        self.seal('first')
        old=self.vault.snapshot('rack')
        self.seal('second')
        new=self.vault.snapshot('rack')
        self.assertNotEqual(revision_index(old)['fingerprint'],revision_index(new)['fingerprint'])
        cooked=revision_delta(new,{'snapshot':encode(old).decode()})
        self.assertEqual(cooked['sealed_after'],{'receipts':['second']})
        old['records']['receipts']['first']['id']='forged'
        with self.assertRaisesRegex(ValueError,'rewritten'):
            revision_delta(new,{'snapshot':encode(old).decode()})

    def test_unsafe_shelf_key_cannot_touch_file(self):
        with self.assertRaisesRegex(ValueError,'identifier'):
            self.vault.snapshot('../rack')
        self.assertEqual(self.vault.list_shelves(),['rack'])

    def test_invalid_revision_is_rejected_even_with_a_valid_hash(self):
        snapshot=self.vault.snapshot('rack')
        snapshot['revision']=1
        (Path(self.temp.name)/'rack.rack').write_bytes(encode(snapshot))
        with self.assertRaisesRegex(BadSnapshot,'generation'):
            self.vault.snapshot('rack')
