import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
from core import Local, Session
from suite import verify, demo

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('task', nargs='?', default='live', choices=['live','verify','demo','dynamic'])
    args = parser.parse_args()
    binary = ROOT/('local.exe' if os.name=='nt' else 'local')
    if not binary.exists():
        sys.exit('Build local first. See README.md.')
    call = Local(binary)
    s = Session(call, ROOT/'results/laptop',args.task=='dynamic')
    try:
        if args.task=='verify':
            sys.exit(0 if verify(s) else 1)
        elif args.task=='demo':
            data = demo(s)
            sys.exit(int(data['passed']!=data['assertions']))
        else:
            from server import serve
            serve(s)
    except KeyboardInterrupt:
        print('Stopped')
    finally:
        call.close()
