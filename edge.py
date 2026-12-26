"""Additional tests for timing, replay protection and model integration."""
import tempfile
import time
import unittest
import sys
from pathlib import Path
from run import Local, Session, ROOT, os
from core import Cell


class Edges(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.call = Local(ROOT/('local.exe' if os.name=='nt' else 'local'))
        self.addCleanup(self.call.close)
        self.s = Session(self.call, Path(temp.name), True)
        self.s.step()

    def test_sequence(self):
        frame = self.s.step(1,1)['request']
        for number in (2,1):
            stale = str(number)+',0,2,'+frame.split(',',3)[3]
            self.assertEqual(self.call(stale),f'{number},32,16,0')
        self.assertEqual(self.s.step(1)['latched_flags'],16)

    def test_blocked(self):
        self.s.step(1)
        self.s.call = lambda x: (time.sleep(.65),self.call(x))[1]
        before = self.s.steps
        self.assertEqual(self.s.step(1)['error'],'timeout')
        self.assertEqual(self.s.current,0)
        self.assertEqual(self.s.step(1)['error'],'pending')
        self.assertEqual(self.s.steps,before)
        time.sleep(.3)
        self.s.call = self.call
        self.assertEqual(self.s.step(1)['applied_A'],0)
        self.assertFalse(self.s.step(0,2)['stale'])

    def test_bad_replies(self):
        for raw in ['','3,0',None,'5,4,4,1','6,64,64,0']:
            r = self.s.step(1,inject=lambda _:raw)
            self.assertTrue(r['error'])
            self.assertEqual(r['applied_A'],0)
        self.assertEqual(self.s.steps,1)

    def test_charge_limits(self):
        self.s.cells[0].q = 0
        self.s.cells = [Cell(q=0) for _ in range(12)]
        self.assertEqual(self.s.step(1)['applied_A'],0)
        self.s.cells = [Cell(q=1) for _ in range(12)]
        self.assertEqual(self.s.step(2)['applied_A'],0)

    def test_physics(self):
        self.assertEqual(self.s.step(1)['min_mV'],3750)
        self.assertEqual(self.s.step(1)['min_mV'],3690)
        c = self.s.cells[0]
        self.assertAlmostEqual(c.q,.625-.2/10800)
        self.assertAlmostEqual(c.temp,25.00024)
        self.assertLess(c.advance(0).temp,c.advance(0,False).temp)
        self.assertGreater(c.advance(-1).q,c.q)
        self.s.step(1,overrides={6:3400,15:600})
        self.assertEqual(self.s.step()['spread'],0)
        self.assertLess(self.s.cells[3].temp,26)

    def test_extremes(self):
        self.assertEqual(self.s.step(overrides={1:2147483647,3:-2147483648})['active_flags'],11)


if __name__=='__main__':
    unittest.main(verbosity=2)
