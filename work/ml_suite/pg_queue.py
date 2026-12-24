"""Postgres adapter for the isolated simulation tables. No access to store data."""
import re
from contextlib import contextmanager
from types import SimpleNamespace
from .safety import Sandbox

class Session:
    def __init__(self,db):
        self.db=db
    def execute(self,sql,args=()):
        sql=re.sub(r'\b(flags|jobs|ledger|audit|throttle|pending)\b',r'ml_sim_\1',sql)
        sql=sql.replace('INTEGER PRIMARY KEY','BIGSERIAL PRIMARY KEY').replace(' REAL',' DOUBLE PRECISION')
        sql=sql.replace('sum(state in (\'待审批\',\'待确认\')) ml_sim_pending',"count(*) filter(where state in ('待审批','待确认')) pending")
        if sql.startswith('insert or ignore'):
            sql=sql.replace('insert or ignore','insert')+' on conflict do nothing'
        if sql.startswith('insert or replace'):
            sql=sql.replace('insert or replace','insert')+' on conflict(id) do update set until=excluded.until'
        if sql.startswith('insert into ml_sim_jobs'):
            return SimpleNamespace(lastrowid=self.db.execute(sql+' returning id',args).fetchone()[0])
        return self.db.execute(sql,args)
    def executescript(self,sql):
        for stmt in sql.split(';'):
            if stmt.strip():self.execute(stmt.strip())

class PGQueue(Sandbox):
    def __init__(self,dbopen):
        self.dbopen=dbopen
        super().__init__('simulation')
    @contextmanager
    def tx(self):
        with self.dbopen() as db:
            db.execute('select pg_advisory_xact_lock(681230019)')
            yield Session(db)
