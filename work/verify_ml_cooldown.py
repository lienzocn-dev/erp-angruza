import difflib
from pathlib import Path
from ml_suite.safety import Problem

path = Path('work/ml_suite/safety.py')
original = path.read_text(encoding='utf-8')
patched = original.replace('import hashlib,json,random', 'import hashlib,json,math,random')
start = patched.index('                    for scope in ')
end = patched.index('                    delay=', start)
patched = patched[:start] + '''                    for scope in ((uid,'auth'),key,endpoint):
                        until,status,message=self.breaks.get(scope,(0,None,None))
                        if until>now:
                            self.counts['blocked']+=1
                            remaining=math.ceil(until-now)
                            raise Problem(f'{message} · {remaining} 秒后可重试',status)
''' + patched[end:]
patched = patched.replace("self.breaks[endpoint]=max(self.breaks.get(endpoint,0),self.clock()+max(60,int(wait) if str(wait).isdigit() else 60))","until=self.clock()+max(60,int(wait) if str(wait).isdigit() else 60)\n                        previous=self.breaks.get(endpoint,(0,None,None))[0]\n                        self.breaks[endpoint]=(max(previous,until),429,'平台限流 · HTTP 429')")
patched = patched.replace("if code in (401,403):self.breaks[(uid,'auth') if code==401 else key]=self.clock()+60","if code in (401,403):\n                        scope=(uid,'auth') if code==401 else key\n                        message=str(e) if isinstance(e,Problem) else f'平台拒绝访问 · HTTP {code}'\n                        self.breaks[scope]=(self.clock()+60,424,message)")
patched = patched.replace('self.breaks[key]=self.clock()+90',"self.breaks[key]=(self.clock()+90,503,'平台接口暂时不可用')").replace('sum(v>reads.clock() for v in reads.breaks.values())','sum(until>reads.clock() for until,_,_ in reads.breaks.values())')
from types import ModuleType
module = ModuleType('ml_suite.patched_safety')
exec(compile(patched,str(path),'exec'), module.__dict__)
class Timer:
    now=100
    def clock(self): return self.now
    def sleep(self, seconds): self.now+=seconds
timer=Timer()
reads=module.Reads(timer.clock,timer.sleep)
def fail(code):
    error=Problem(f'Upstream HTTP {code}',424)
    error.upstream=code
    error.wait='120' if code==429 else None
    raise error
def expect(uid,endpoint,fn,status,part):
    try: reads.read(uid,endpoint,fn)
    except Problem as error: assert error.status==status and part in str(error),(error.status,str(error))
    else: raise AssertionError('Expected error')
def never(): raise AssertionError('Unexpected upstream call')
expect('1','/seller-promotions/users/1',lambda:fail(403),424,'403')
expect('1','/seller-promotions/users/1',never,424,'60')
assert reads.read('2','/seller-promotions/users/2',lambda:'ok')=='ok'
expect('2','/advertising/advertisers',lambda:fail(429),424,'429')
expect('1','/advertising/advertisers',never,429,'120')
expect('1','/questions/search',lambda:fail(401),424,'401')
expect('1','/messages/unread',never,424,'401')
expect('2','/items/ABC',lambda:fail(503),424,'503')
expect('2','/items/ABC',never,503,'90')
timer.sleep(121)
for endpoint in ('/advertising/advertisers','/seller-promotions/users/1','/items/ABC'):
    assert reads.read('1',endpoint,lambda:'ok')=='ok'
patch=''.join(difflib.unified_diff(original.splitlines(True),patched.splitlines(True),fromfile='a/ml_suite/safety.py',tofile='b/ml_suite/safety.py'))
Path('outputs/mercadolibre-cooldown.patch').write_text(patch,encoding='utf-8',newline='\n')
print('PASS: 403 preservation, store isolation, 429 backoff, 401 protection, 503 outage, cooldown expiry')

