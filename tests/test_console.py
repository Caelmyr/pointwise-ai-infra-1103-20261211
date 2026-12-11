from tempfile import TemporaryDirectory
import unittest

from wearreel.console.contracts import routes
from wearreel.console.http import dispatch, parse_document
from wearreel.console.service import Console

from fixtures import PIECES, claim, data, witness


class TestConsole(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.console=Console(temp.name)
        self.console.register(data('shelf'))

    def op(self, method, route, payload=None):
        return dispatch(self.console,method,'/shelves/rack/'+route,payload)

    def start_reel(self):
        printed=self.op('POST','print',data('manual'))
        self.assertEqual(printed.status,201)
        inserted=self.op('POST','mount',{
            'id':'fixture','reel':'manual','station':'desk','orientation':1,'trim_front':0,
            'trim_back':0,'reel_digest':printed.body['digest'],
        })
        self.assertEqual(inserted.status,201)
        return printed.body

    def test_missing_and_wrong_method_have_distinct_statuses(self):
        self.assertEqual(self.op('GET','receipt/nope').status,404)
        self.assertEqual(self.op('GET','print').status,405)
        self.assertEqual(self.op('POST','state',{}).status,405)

    def test_second_delivery_cannot_replace_frozen_id(self):
        self.start_reel()
        first=self.op('POST','claim/fixture',claim())
        self.assertEqual(first.status,201)
        second=self.op('POST','claim/fixture',claim('piece',[PIECES[2]]))
        self.assertEqual(second.status,409)
        self.assertEqual(self.op('GET','receipt/sample').body,first.body)

    def test_inspection_has_no_transaction_side_effects(self):
        self.start_reel()
        dry=self.op('POST','preview-claim/fixture',claim())
        self.assertEqual(dry.body['native'],[4,6])
        self.assertEqual(self.op('GET','state').body['revision'],2)
        self.assertEqual(self.op('GET','receipt/sample').status,404)

    def test_real_delivery_csv_returns_the_file_mime(self):
        self.start_reel()
        receipt=self.op('POST','claim/fixture',claim()).body
        ack=self.op('POST','ack/sample',{'recipient':'reviewer','desk':'bench','digest':receipt['digest']})
        self.assertEqual(ack.status,201)
        csv=self.op('GET','deliveries-csv')
        self.assertEqual(csv.mime,'text/csv; charset=utf-8')
        self.assertIn(receipt['digest'],csv.body)

    def test_dossier_links_existing_pass_ids(self):
        self.assertEqual(self.op('POST','dossier',witness()).status,404)
        for name in ('prior','stable'):
            self.assertEqual(self.op('POST','pass',data(name)).status,201)
        approved=self.op('POST','dossier',witness())
        self.assertEqual(approved.status,201)
        self.assertEqual(approved.body['agreement'],[1,1])

    def test_nonfinite_or_query_arguments_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'invalid JSON'):
            parse_document(b'{"power":NaN}')
        reply=dispatch(self.console,'GET','/shelves/rack/state?operation=print')
        self.assertEqual(reply.status,400)

    def test_physical_visibility_lives_on_named_mount_route(self):
        self.start_reel()
        path='GET /shelves/<shelf>/lamp-range/<id>'
        self.assertIn(path,routes())
        report=self.op('GET','lamp-range/fixture')
        self.assertEqual(report.status,200)
        self.assertEqual(report.body['active_cells'],12)
        self.assertEqual(self.op('GET','source-profile/edge-a').body['values'],[15,16])
