"""Local HTTP bridge for the microscope checkout bench."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from urllib.parse import unquote,urlsplit

from wearreel.store.contracts import AlreadySealed,BadSnapshot,Missing

from .contracts import NAMED_GET,NAMED_POST,Reply,SHELF_GET,SHELF_POST,WRITES,routes


def dispatch(console, method, uri, payload=None):
    try:
        target=urlsplit(uri)
        if target.query or target.fragment:
            raise ValueError('operation parameters belong in a JSON body')
        path=[unquote(piece) for piece in target.path.strip('/').split('/')]
        if path==['healthz'] and method=='GET':
            return Reply(200,{'status':'ok'})
        if path==['routes'] and method=='GET':
            return Reply(200,{'routes':routes()})
        if path==['shelves']:
            if method=='GET':
                return Reply(200,{'shelves':console.vault.list_shelves()})
            if method=='POST':
                return Reply(201,console.register(payload))
        if path[0]=='shelves' and len(path) in (3,4):
            _,shelf,operation,*tail=path
            allowed_get,allowed_post=(NAMED_GET,NAMED_POST) if tail else (SHELF_GET,SHELF_POST)
            if operation in allowed_get|allowed_post:
                expected='POST' if operation in allowed_post else 'GET'
                if method!=expected:
                    return Reply(405,{'error':'operation method differs'})
                result=console.perform(shelf,operation,tail[0] if tail else None,payload)
                if operation.endswith('-csv'):
                    return Reply(200,result,'text/csv; charset=utf-8')
                return Reply(201 if operation in WRITES else 200,result)
    except AlreadySealed as error:
        return Reply(409,{'error':str(error)})
    except (Missing,KeyError) as error:
        return Reply(404,{'error':str(error.args[0])})
    except BadSnapshot as error:
        return Reply(503,{'error':str(error)})
    except (ValueError,TypeError) as error:
        return Reply(400,{'error':str(error)})
    return Reply(404,{'error':'route unavailable'})


def _constant(value):
    raise ValueError(f'invalid number {value}')


def parse_document(raw):
    try:
        return json.loads(raw,parse_constant=_constant)
    except (RecursionError,ValueError,UnicodeError) as error:
        raise ValueError('invalid JSON document') from error


class Handler(BaseHTTPRequestHandler):
    def _send(self,result):
        data=(json.dumps(result.body,ensure_ascii=False,allow_nan=False)
              if result.mime=='application/json' else result.body).encode()
        self.send_response(result.status)
        self.send_header('Content-Type',result.mime)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(dispatch(self.server.console,'GET',self.path))

    def do_POST(self):
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=1_000_000:
                self._send(Reply(413,{'error':'body exceeds the station envelope'}))
                return
            blob=self.rfile.read(length)
            if len(blob)!=length:
                raise ValueError('request ended before its declared length')
            payload=parse_document(blob)
        except ValueError as error:
            self._send(Reply(400,{'error':str(error)}))
            return
        self._send(dispatch(self.server.console,'POST',self.path,payload))

    def log_message(self,*_):
        return


def serve(console,bind,port):
    server=ThreadingHTTPServer((bind,port),Handler)
    server.console=console
    return server
