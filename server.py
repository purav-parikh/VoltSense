import json
import time
import threading
import webbrowser
from collections import deque
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def serve(s, board=False):
    page = Path(__file__).with_name('panel.html').read_bytes()
    controls = dict(mode=0, action=0, overrides={})
    history = deque(maxlen=180)
    snapshot = {}
    address = ('0.0.0.0' if board else '127.0.0.1', 7000 if board else 8765)

    def command(key):
        with s.lock:
            if key=='stop':
                s.current = 0
                s.stopped = True
                s.paused = False
                controls.update(mode=0,action=1)
            elif key=='pause':
                s.paused = not s.paused
                s.current = 0
                if s.paused:
                    s.stale = True
            elif key=='weak':
                controls['overrides'][6] = 3500
            elif key=='heat':
                controls['overrides'][15] = 600
            elif key=='clear':
                controls['overrides'].clear()
            elif key=='cool':
                s.cooling = not s.cooling
            elif key=='reset' and not controls['action'] and not s.paused:
                controls.update(mode=0, action=2)
            elif key in ('idle','drive','charge') and not controls['action']:
                controls['mode'] = ['idle','drive','charge'].index(key)
            else:
                return False
            return True

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def send(self, data, kind='application/json'):
            self.send_response(200)
            self.send_header('Content-Type',kind)
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path=='/':
                self.send(page,'text/html; charset=utf-8')
            elif self.path=='/log.csv' and s.path.exists():
                self.send(s.path.read_bytes(),'text/csv')
            elif self.path=='/state':
                with s.lock:
                    value = dict(snapshot, history=list(history), paused=s.paused,
                                 applied_A=s.current, stale=s.stale, stopped=s.stopped)
                self.send(json.dumps(value).encode())
            else:
                self.send_error(404)

        def do_POST(self):
            if self.headers.get('X-Volt')!='1' or not command(self.path[1:]):
                return self.send_error(400)
            self.send(b'{}')

    http = ThreadingHTTPServer(address, Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    print('Panel on port', address[1], flush=True)
    if not board:
        webbrowser.open('http://127.0.0.1:8765/')
    try:
        while True:
            start = time.monotonic()
            with s.lock:
                mode, action = controls['mode'], controls['action']
                values = controls['overrides'].copy()
                paused = s.paused
            if not paused:
                row = s.step(mode,action,values)
                with s.lock:
                    if action and controls['action']==action:
                        if action==1 and row['error']:
                            pass  # Retry a lost stop before accepting other commands.
                        else:
                            controls['action']=0
                            if action==2 and row['allowed']:
                                s.stopped=False
                    snapshot.update(row)
            with s.lock:
                history.append([round(time.monotonic()-s.start/1e9,3),s.current,
                                snapshot.get('max_temp_dC',250)/10])
            time.sleep(max(.001,start+.1-time.monotonic()))
    finally:
        s.block()
        http.shutdown()
        http.server_close()


