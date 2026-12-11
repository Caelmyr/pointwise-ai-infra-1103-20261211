"""WearReel executable operations."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from .console.contracts import NAMED_GET,NAMED_POST,SHELF_GET,SHELF_POST,routes
from .console.http import parse_document,serve
from .console.service import Console
from .diagnostics import benchmark,demo,fuzz
from .store.contracts import AlreadySealed


def arguments():
    root=argparse.ArgumentParser(prog='wearreel')
    root.add_argument('--vault',default='state/shelves')
    subs=root.add_subparsers(dest='command',required=True)
    for action in sorted(NAMED_GET|NAMED_POST|SHELF_GET|SHELF_POST):
        cmd=subs.add_parser(action)
        cmd.add_argument('shelf')
        if action in NAMED_GET|NAMED_POST:
            cmd.add_argument('name')
        if action in NAMED_POST|SHELF_POST:
            cmd.add_argument('file')
    create=subs.add_parser('load')
    create.add_argument('file')
    subs.add_parser('demo')
    subs.add_parser('routes')
    subs.add_parser('shelves')
    host=subs.add_parser('serve')
    host.add_argument('--bind',default='127.0.0.1')
    host.add_argument('--port',type=int,default=22503)
    bench=subs.add_parser('bench')
    bench.add_argument('--rows',type=int,default=14000)
    check=subs.add_parser('fuzz')
    check.add_argument('--seed',type=int,default=89)
    check.add_argument('--trials',type=int,default=120)
    return root.parse_args()


def _read(path):
    return parse_document(sys.stdin.buffer.read() if path=='-' else Path(path).read_bytes())


def execute(args):
    command=args.command
    if command=='demo':
        with tempfile.TemporaryDirectory(prefix='wear-reel-demo-') as folder:
            return demo(Console(folder))
    if command=='bench':
        return benchmark(args.rows)
    if command=='fuzz':
        return fuzz(args.seed,args.trials)
    if command=='routes':
        return {'routes':routes()}
    console=Console(args.vault)
    if command=='shelves':
        return {'shelves':console.vault.list_shelves()}
    if command=='load':
        return console.register(_read(args.file))
    if command=='serve':
        with serve(console,args.bind,args.port) as http:
            print(json.dumps({'port':http.server_port}),flush=True)
            http.serve_forever()
        return None
    return console.perform(args.shelf,command,getattr(args,'name',None),
                           _read(args.file) if command in NAMED_POST|SHELF_POST else None)


def main():
    try:
        response=execute(arguments())
    except AlreadySealed as error:
        print(json.dumps({'error':str(error),'status':'sealed'}),file=sys.stderr)
        return 3
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(json.dumps({'error':str(error)}),file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0
    if isinstance(response,str):
        sys.stdout.write(response)
    elif response is not None:
        print(json.dumps(response,sort_keys=True,ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
