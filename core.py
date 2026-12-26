import csv
import json
import queue
import re
import statistics
import subprocess
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from math import ceil

CLOCK = time.monotonic_ns
AMPS = [0, 2, -1]
MODES = ['Idle', 'Drive', 'Charge']


@dataclass
class Cell:
    q: float = .625
    capacity: float = 3
    resistance: float = .03
    temp: float = 25
    voltage: float = 3.75

    def advance(self, current, cooling=True):
        q = min(1, max(0, self.q - current * .1 / (3600 * self.capacity)))
        heat = current**2 * self.resistance
        loss = .2 * (self.temp - 25) if cooling else 0
        return replace(self, q=q, voltage=3 + 1.2*q - current*self.resistance,
                       temp=self.temp + .1*(heat-loss)/50)


class Local:
    def __init__(self, path):
        self.proc = subprocess.Popen([str(path)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True)

    def __call__(self, frame):
        self.proc.stdin.write(frame + '\n')
        self.proc.stdin.flush()
        return self.proc.stdout.readline().rstrip('\r\n')

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=2)
        self.proc.stdout.close()


class Session:
    def __init__(self, call, folder, dynamic=False, backend='laptop'):
        self.call, self.backend = call, backend
        self.dynamic, self.cooling = dynamic, True
        self.cells = [Cell() for _ in range(12)]
        self.seq = self.steps = self.current = 0
        self.stale = self.stopped = self.paused = False
        self.lock = threading.Lock()
        self.pending = threading.Lock()
        self.run = time.strftime('%Y%m%d-%H%M%S') + '-' + str(time.time_ns()%1000000)
        folder.mkdir(exist_ok=True, parents=True)
        self.path = folder / (self.run+'.csv')
        self.start = CLOCK()
        self.last = None
        self.rows = []
        print('Recording', self.path, flush=True)

    def block(self):
        with self.lock:
            self.current = 0
            self.stale = True

    def rpc(self, frame):
        # Never queue another command behind a blocked Bridge call.
        if not self.pending.acquire(False):
            return None, None, '', 'pending'
        result = queue.Queue()
        def worker():
            sent = self.sent_at = CLOCK()
            try:
                raw = self.call(frame)
                received = CLOCK()
                error = ''
            except Exception as exc:
                received, raw = None, ''
                error = 'timeout' if isinstance(exc, TimeoutError) else str(exc) or 'transport'
            finally:
                self.pending.release()
            result.put((sent, received, raw, error))
        threading.Thread(target=worker, daemon=True).start()
        try:
            return result.get(timeout=.45)
        except queue.Empty:
            return self.sent_at, None, '', 'timeout'

    def step(self, mode=0, action=0, overrides=None, case='live',
             expected=None, edit=None, inject=None):
        self.seq += 1
        if self.last and CLOCK()-self.last >= 500_000_000 and self.current:
            self.block()
        previous = self.current
        proposed = [c.advance(previous, self.cooling) for c in self.cells] if self.dynamic else self.cells
        values = [round(c.voltage*1000) for c in proposed] + [round(c.temp*10) for c in proposed]
        for i, value in (overrides or {}).items():
            values[i] = value
        volts, temps = values[:12], values[12:]
        frame = ','.join(map(str, [self.seq, mode, action]+values))
        if edit:
            frame = edit(frame)
        self.sent_at = CLOCK()
        sent, received, raw, error = self.rpc(frame)
        wire = raw
        if inject and not error:
            raw = inject(raw)
        elapsed = (received-sent)/1e6 if received else None
        active = latch = allowed = None
        if not error:
            if elapsed >= 450 or CLOCK()-self.sent_at >= 450_000_000:
                error = 'late'
            elif not isinstance(raw, str) or not re.fullmatch(r'[0-9]{1,10},[0-9]{1,2},[0-9]{1,2},[01]', raw):
                error = 'malformed'
            else:
                seq, a, l, ok = map(int, raw.split(','))
                if seq != self.seq:
                    error = 'sequence'
                elif a>63 or l>63 or (ok and (a or l)) or a & ~l:
                    error = 'inconsistent'
                else:
                    active, latch, allowed = a, l, ok
        with self.lock:
            if error or (latch or 0)&32:
                self.stale = True
            if not error and allowed and mode==0 and action==2:
                self.stale = False
            if not error and not (active & 32):
                self.cells = proposed
                self.steps += 1
                self.last = sent
            limit = any((mode==1 and c.q<=0) or (mode==2 and c.q>=1) for c in self.cells)
            self.current = AMPS[mode] if allowed and not (
                self.stale or self.stopped or self.paused or limit or action) else 0
            amps = self.current
        actual = (active, latch, allowed, amps, error)
        row = dict(run_id=self.run, backend=self.backend, case=case, seq=self.seq,
                   sim_time_s=self.steps/10, wall_s=round((CLOCK()-self.start)/1e9,5),
                   send_ns=sent, receive_ns=received, rtt_ms=elapsed, mode=MODES[mode],
                   requested_A=AMPS[mode], applied_A=amps, min_mV=min(volts), max_mV=max(volts),
                   spread=max(volts)-min(volts), pack_mV=sum(volts), max_temp_dC=max(temps),
                   hottest=temps.index(max(temps))+1, expected_flags=expected[0] if expected else None,
                   expected=json.dumps(expected) if expected else '', active_flags=active,
                   latched_flags=latch, allowed=allowed, stale=self.stale,
                   passed=actual==expected if expected else None, error=error,
                   request=frame, reply=raw, wire_reply=wire, model='dynamic' if self.dynamic else 'fixed',
                   cooling=self.cooling, charge_pct=round(self.cells[0].q*100,6))
        with self.path.open('a', newline='') as f:
            writer = csv.DictWriter(f, row.keys(), quoting=csv.QUOTE_ALL)
            if self.seq==1:
                writer.writeheader()
            writer.writerow(row)
        self.rows.append(row)
        self.rows = self.rows[-1000:]
        print(f"{self.seq} {case} {MODES[mode]} {amps:+} A | {min(volts)}..{max(volts)} mV "
              f"spread {max(volts)-min(volts)} | C{row['hottest']} {max(temps)/10} C | "
              f"active {active} latch {latch} permit {allowed} {error} "
              f"{'FAIL' if row['passed'] is False else ''}", flush=True)
        return dict(row, volts=volts, temps=temps)


def report(s):
    rows = s.rows
    times = sorted(r['rtt_ms'] for r in rows if not r['error'])
    normal = [r for r in rows if r['case']=='repeat-drive']
    weak = [r for r in rows if r['case']=='repeat-weak']
    tested = [r for r in rows if r['passed'] is not None]
    data = dict(backend=s.backend, run=s.run, exchanges=len(rows),
                assertions=len(tested), passed=sum(r['passed'] for r in tested),
                successful_rpc=len(times), median_ms=statistics.median(times) if times else None,
                p95_ms=times[ceil(.95*len(times))-1] if times else None,
                timeouts=sum(r['error'] in ('timeout','late') for r in rows),
                target_interval_ms=100, normal_trials=len(normal), injected_trials=len(weak),
                false_trips=sum(r['applied_A']!=2 for r in normal),
                missed_trips=sum(r['active_flags']!=8 or r['applied_A']!=0 for r in weak))
    print(json.dumps(data, indent=2))
    s.path.with_suffix('.json').write_text(json.dumps(data, indent=2))
    return data


