"""Single ERP process. Only reads can reach a network adapter."""
import hashlib,json,random,re,sqlite3,threading,time,urllib.error
from contextlib import contextmanager
from pathlib import Path
from .communication import Problem,require

def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

class Reads:
    def __init__(self,clock=time.monotonic,sleep=time.sleep):
        self.clock,self.sleep=clock,sleep
        self.lock=threading.Lock()
        self.next={}
        self.breaks={}
        self.fail={}
        self.cache={}
        self.locks={}
        self.counts={'requests':0,'cached':0,'limited':0,'blocked':0}
        self.paused=lambda uid:False

    def shared(self,key,fn,ttl=900):
        with self.lock:lock=self.locks.setdefault(key,threading.Lock())
        with lock:
            if self.paused(key[0]):raise Problem('店铺已暂停',503)
            with self.lock:
                expiry,data=self.cache.get(key,(0,None))
                if expiry>self.clock():
                    self.counts['cached']+=1
                    return data
            result=fn()
            with self.lock:
                self.cache[key]=(self.clock()+(min(60,ttl) if result.get('warnings') else ttl),result)
            return result

    def read(self,uid,path,fn):
        group=re.sub(r'/[0-9]+(?=/|$)','/:id',path.partition('?')[0]).split('/')
        endpoint=group[2] if group[1]=='marketplace' else group[1]
        key=(uid,endpoint)
        for attempt in range(3):
            deadline=self.clock()+30
            while True:
                if self.paused(uid):raise Problem('任务已暂停',503)
                with self.lock:
                    now=self.clock()
                    for scope in (endpoint,key,(uid,'auth')):
                        if self.breaks.get(scope,0)>now:
                            self.counts['blocked']+=1
                            raise Problem('接口冷却中，请稍后再试',429)
                    delay=max(self.next.get('*',0),self.next.get(uid,0))-now
                    if delay<=0:
                        self.next['*']=now+.2
                        self.next[uid]=now+.5
                        self.counts['requests']+=1
                        break
                if now+delay>deadline:raise Problem('请求排队超时',503)
                self.sleep(delay)
            try:result=fn()
            except Exception as e:
                cause=e
                while cause and not isinstance(cause,urllib.error.HTTPError):
                    cause=cause.__context__
                code=vars(e).get('upstream') or getattr(cause,'code',None)
                temporary=code in (500,502,503,504) or isinstance(e,(TimeoutError,urllib.error.URLError)) and not code
                with self.lock:
                    if code==429:
                        self.counts['limited']+=1
                        wait=vars(e).get('wait') or (cause.headers.get('Retry-After') if cause and cause.headers else None)
                        self.breaks[endpoint]=max(self.breaks.get(endpoint,0),self.clock()+max(60,int(wait) if str(wait).isdigit() else 60))
                    if code in (401,403):self.breaks[(uid,'auth') if code==401 else key]=self.clock()+60
                    if temporary:
                        self.fail[key]=self.fail.get(key,0)+1
                        if self.fail[key]>=3:
                            self.breaks[key]=self.clock()+90
                            self.fail[key]=0
                            raise
                if not temporary or attempt>=2:raise
                self.sleep(2**attempt+random.random())
            else:
                with self.lock:self.fail[key]=0
                return result

reads=Reads()

class Sandbox:
    """SQLite queue and simulated remote store. No HTTP client, no credentials."""
    def __init__(self,path,clock=time.time):
        self.path=Path(path)
        self.clock=clock
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.tx() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS flags(scope TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, uniq TEXT UNIQUE, batch TEXT, actor TEXT, shop TEXT, target TEXT, kind TEXT, before TEXT, after TEXT, state TEXT, reason TEXT, stamp REAL);
            CREATE INDEX IF NOT EXISTS pending ON jobs(state,id);
            CREATE TABLE IF NOT EXISTS ledger(shop TEXT,target TEXT,kind TEXT,value TEXT,PRIMARY KEY(shop,target,kind));
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,stamp REAL,actor TEXT,job INTEGER,event TEXT);
            CREATE TABLE IF NOT EXISTS throttle(id INTEGER PRIMARY KEY,until REAL);
            """)
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,timeout=12)
        db.row_factory=sqlite3.Row
        try:
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        finally:db.close()
    def log(self,db,actor,j,event):
        db.execute('insert into audit(stamp,actor,job,event) values(?,?,?,?)',(self.clock(),actor,j,event))
    def flag(self,actor,scope,on):
        require(re.fullmatch(r'all|writes|shop:[0-9]+|batch:[a-f0-9]{16}',scope) and type(on)==bool)
        with self.tx() as db:
            db.execute(('insert or ignore into flags values(?)' if on else 'delete from flags where scope=?'),(scope,))
            self.log(db,actor,None,('暂停 ' if on else '恢复 ')+scope)
    def stopped(self,uid):
        with self.tx() as db:return bool(db.execute("select 1 from flags where scope in ('all',?)",('shop:'+uid,)).fetchone())

    def submit(self,actor,shop,rows):
        require(isinstance(rows,list) and 0<len(rows)<=1000 and re.fullmatch('[0-9]+',shop))
        batch=digest([shop,rows])[:16]
        ids=[]
        with self.tx() as db:
            for r in rows:
                target,kind=r['target'],r['kind']
                require(re.fullmatch('[A-Za-z0-9_-]{1,64}',target) and kind in ('商品','广告','优惠券','回复','折扣','刊登','自配送','备注','发票','广告草稿'))
                before,after=r['before'],r['after']
                require(isinstance(before,dict) and isinstance(after,dict) and before!=after)
                require(set(before)==set(after) and set(after)<=set(['价格','库存','状态','预算','摘要','币种','成本']))
                for v in (before,after):
                    for k,x in v.items():
                        if k=='摘要':require(bool(re.fullmatch('[a-f0-9]{64}',x)))
                        elif k=='状态':require(x in ('active','paused'))
                        elif k=='币种':require(x in ('MXN','ARS','USD'))
                        else:require(type(x)==int and (0 if k in ('库存','成本') else 1)<=x<10**12)
                old,new=[json.dumps(v,sort_keys=True,ensure_ascii=False) for v in (before,after)]
                rev=r.get('revision',0)
                require(type(rev)==int and rev>=0)
                key=digest([shop,target,kind,old,new,rev])
                existing=db.execute('select id from jobs where uniq=?',(key,)).fetchone()
                if existing:
                    ids.append(existing[0]);continue
                state='排队';reason=[]
                if len(rows)>100:state='待审批';reason.append('批量超过100')
                if kind in ('商品','折扣'):
                    if target.startswith(('MLM','MLA')):
                        expected='MXN' if target.startswith('MLM') else 'ARS'
                        if before.get('币种')!=expected:
                            reason.append('站点币种不匹配')
                    require('价格' in after and '币种' in after)
                    a,b=before['价格'],after['价格']
                    if '成本' not in before:reason.append('成本未知')
                    if b*100<=a*85:reason.append('降价至少15%')
                    if b*100<=a*70:state='待确认'
                    if b*100<=a*50 or len(rows)>100:state='待审批'
                    if '站点币种不匹配' in reason or before['币种']!=after['币种'] or before.get('成本')!=after.get('成本') or b<before.get('成本',0):
                        state='拦截';reason.append('币种或成本校验失败')
                ident=(shop,target,kind)
                if state!='拦截':db.execute('insert or ignore into ledger values(?,?,?,?)',(*ident,old))
                if state!='拦截' and db.execute('select value from ledger where shop=? and target=? and kind=?',ident).fetchone()[0]!=old:
                    state='冲突';reason.append('旧值已变')
                job=db.execute('insert into jobs(uniq,batch,actor,shop,target,kind,before,after,state,reason,stamp) values(?,?,?,?,?,?,?,?,?,?,?)',(key,batch,actor,shop,target,kind,old,new,state,' / '.join(reason),self.clock())).lastrowid
                self.log(db,actor,job,state)
                ids.append(job)
        return ids
    def control(self,actor,batch,action):
        require(action in ('批准','取消'))
        with self.tx() as db:
            states=('待审批','待确认') if action=='批准' else ('排队','待审批','待确认')
            for r in db.execute('select * from jobs where batch=?',(batch,)).fetchall():
                if r['state'] not in states:continue
                db.execute('update jobs set state=? where id=?',('排队' if action=='批准' else '取消',r['id']))
                self.log(db,actor,r['id'],action)
    def tick(self,fault=None):
        with self.tx() as db:
            now=self.clock()
            if db.execute('select 1 from throttle where until>?',(now,)).fetchone():return False
            r=db.execute("""select * from jobs j where state='排队'
                and not exists(select 1 from flags where scope in ('all','writes','shop:'||j.shop,'batch:'||j.batch))
                and not exists(select 1 from jobs x where x.shop=j.shop and x.target=j.target and x.state in ('执行中','待核对'))
                order by id limit 1""").fetchone()
            if not r:return False
            ident=r['shop'],r['target'],r['kind']
            job=r['id']
            if db.execute('select value from ledger where shop=? and target=? and kind=?',ident).fetchone()[0]!=r['before']:
                db.execute("update jobs set state='冲突' where id=?",(job,))
                self.log(db,'系统',job,'旧值已变，停止')
                return True
            db.execute("update jobs set state='执行中' where id=?",(job,))
            db.execute('insert or replace into throttle values(1,?)',(now+1,))
            self.log(db,'系统',job,'开始模拟')
        if fault=='crash':return True
        with self.tx() as db:
            if fault!='offline':
                db.execute('update ledger set value=? where shop=? and target=? and kind=? and value=?',(r['after'],*ident,r['before']))
            if fault=='lost':return True
        self.verify(job)
        return True
    def verify(self,job):
        with self.tx() as db:
            r=db.execute('select * from jobs where id=?',(job,)).fetchone()
            require(r and r['state'] in ('执行中','待核对'))
            value=db.execute('select value from ledger where shop=? and target=? and kind=?',(r['shop'],r['target'],r['kind'])).fetchone()[0]
            state='已核实' if value==r['after'] else '待核对'
            db.execute('update jobs set state=? where id=?',(state,job))
            self.log(db,'系统',job,state)
    def recover(self):
        with self.tx() as db:ids=[r[0] for r in db.execute("select id from jobs where state='执行中'")]
        for job in ids:self.verify(job)
    def report(self,offset=0):
        with self.tx() as db:
            return dict(flags=[r[0] for r in db.execute('select scope from flags')],
              summary={r[0]:r[1] for r in db.execute('select state,count(*) from jobs group by state')},
              batches=[dict(r) for r in db.execute("select batch,shop,count(*) n,sum(state in ('待审批','待确认')) pending from jobs where state in ('排队','待审批','待确认') group by batch,shop")],
              jobs=[dict(r) for r in db.execute('select * from jobs order by id desc limit 100 offset ?',(offset,))],
              events=[dict(r) for r in db.execute('select * from audit order by id desc limit 100')])

    def resolve(self,actor,job):
        with self.tx() as db:
            r=db.execute("select * from jobs where id=? and state='待核对'",(job,)).fetchone()
            require(r,'任务不在待核对状态',409)
            found=db.execute('select value from ledger where shop=? and target=? and kind=?',(r['shop'],r['target'],r['kind'])).fetchone()[0]
            require(found==r['before'],'模拟账本已变化，不能取消',409)
            db.execute("update jobs set state='取消' where id=?",(job,))
            self.log(db,actor,job,'已核实未生效，取消')
    def rollback(self,actor,job):
        with self.tx() as db:
            r=db.execute("select * from jobs where id=? and state='已核实'",(job,)).fetchone()
            require(r and r['kind'] in ('商品','广告'),'该类型不能恢复',409)
            require(db.execute("select max(id) from jobs where shop=? and target=? and kind=? and state='已核实'",(r['shop'],r['target'],r['kind'])).fetchone()[0]==job,'已有更新的操作',409)
        return self.submit(actor,r['shop'],[dict(kind=r['kind'],target=r['target'],before=json.loads(r['after']),after=json.loads(r['before']),revision=job)])

_instance=None
_start=threading.Lock()
def start(path):
    global _instance
    with _start:
        if _instance:return _instance
        if callable(path):
            from .pg_queue import PGQueue
            box=PGQueue(path)
        else:box=Sandbox(path)
        box.recover()
        reads.paused=box.stopped
        def worker():
            while True:
                try:box.tick()
                except Exception as e:print('ML sandbox',type(e).__name__,flush=True)
                time.sleep(.25)
        threading.Thread(target=worker,daemon=True,name='ml-simulation').start()
        _instance=box
        return box

def dispatch(box,actor,shops,p):
    command=p.get('command')
    try:
        ids=[]
        if command=='submit':
            require(p['shop'] in shops)
            require(all(isinstance(r,dict) and 'revision' not in r for r in p['rows']))
            ids=box.submit(actor,p['shop'],p['rows'])
        elif command=='flag':
            box.flag(actor,p['scope'],p['on'])
        elif command in ('批准','取消'):
            box.control(actor,p['batch'],command)
        elif command=='resolve':box.resolve(actor,int(p['job']))
        elif command=='rollback':ids=box.rollback(actor,int(p['job']))
        else:require(command=='report')
        with reads.lock:
            stats=dict(reads.counts)
            stats['cooling']=sum(v>reads.clock() for v in reads.breaks.values())
        submitted=[]
        if len(ids)==1:
            with box.tx() as db:submitted=[dict(db.execute('select id,state,reason from jobs where id=?',(ids[0],)).fetchone())]
        offset=p.get('offset',0)
        require(type(offset)==int and 0<=offset<=100000000)
        return dict(box.report(offset),stats=stats,ids=ids,shops=shops,submitted=submitted)
    except (KeyError,ValueError,TypeError):raise Problem('模拟任务参数不正确') from None
