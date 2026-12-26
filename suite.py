import time
from core import report

WEAK = {6:3500}
HOT = {15:600}


def verify(s):
    deadline = time.monotonic()
    def check(name, mode=0, action=0, readings=None, active=0, latch=None,
              amps=0, ok=None, **kwargs):
        nonlocal deadline
        time.sleep(max(0, deadline-time.monotonic()))
        deadline = time.monotonic()+.1
        if latch is None:
            latch = active
        if ok is None:
            ok = int(not latch)
        return s.step(mode, action, readings, name, (active,latch,ok,amps,''), **kwargs)

    def reset():
        check('healthy-reset',0,2)

    check('startup-drive',1,ok=0)
    check('baseline')
    check('drive',1,amps=2)
    check('charge',2,amps=-1)
    for name, value, delta, bit, indices in [
            ('upper',4200,1,1,range(12)), ('lower',3000,-1,2,range(12)),
            ('temperature',549,1,4,[15]), ('spread',3550,-1,8,[6])]:
        reset()
        check(name+'-safe',1,0,dict.fromkeys(indices,value),amps=2)
        check(name+'-trip',1,0,dict.fromkeys(indices,value+delta),bit)
    reset()
    check('combined',1,0,{**WEAK,**HOT},12)
    check('persistent',1,latch=12)
    check('reset-hot',0,2,HOT,4,12)
    check('reset-in-drive',1,2,latch=12)
    check('idle-blocked',latch=12)
    reset()
    check('resume',1,amps=2)
    check('stop',1,1,active=16)
    for name, edit in [
        ('missing',lambda x:x.rsplit(',',1)[0]),
        ('extra',lambda x:x+',0'),
        ('overflow',lambda x:x.rsplit(',',1)[0]+',2147483648'),
        ('empty',lambda x:x.replace('3750','',1)),
        ('junk',lambda x:x+'x'),
        ('mode',lambda x:x.replace(',1,0,',',3,0,',1)),
        ('action',lambda x:x.replace(',1,0,',',1,9,',1))]:
        reset()
        check(name,1,active=32,edit=edit)
    reset()
    check('before-pause',1,amps=2)
    time.sleep(1)
    check('watchdog',1,latch=32)
    reset()
    past = check('pre-stale',1,amps=2)['reply']
    s.step(1, case='stale-reply', expected=(None,None,None,0,'sequence'),inject=lambda _:past)
    check('local-inhibit',1,amps=0)
    reset()
    for i in range(10):
        check('repeat-drive',1,amps=2)
        check('repeat-weak',1,0,WEAK,8)
        check('restart-denied',1,latch=8)
        reset()
    data = report(s)
    return data['passed']==data['assertions']


def demo(s):
    for name, mode, action, override, active, latch, amps in [
        ('idle',0,0,{},0,0,0), ('drive',1,0,{},0,0,2),
        ('weak',1,0,WEAK,8,8,0), ('restored',1,0,{},0,8,0),
        ('reset',0,2,{},0,0,0), ('resume',1,0,{},0,0,2),
        ('idle',0,0,{},0,0,0)]:
        for i in range(10):
            start = time.monotonic()
            s.step(mode, action if not i else 0, override, name,
                   (active,latch,int(not latch),amps,''))
            time.sleep(max(0,.1+start-time.monotonic()))
    return report(s)
