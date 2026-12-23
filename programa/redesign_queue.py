"""Single bounded worker; only queued work can be cancelled."""
from concurrent.futures import ThreadPoolExecutor
from threading import RLock
from collections import OrderedDict
from secrets import token_hex

class LocalQueue:
    def __init__(self,dispatch,withdraw,restore=lambda _:False):
        self.dispatch=dispatch
        self.withdraw=withdraw
        self.restore=restore
        self.lock=RLock()
        self.rows=OrderedDict()
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='orfeu-local')
    def close(self):
        self.pool.shutdown(wait=True,cancel_futures=True)
    def submit(self,kind,payload):
        with self.lock:
            if len(self.rows)>=36:raise ValueError('Fila cheia.')
            jid=token_hex(8)
            public={'id':jid,'bancada':kind,'estado':'queued'}
            self.rows[jid]=(public,self.pool.submit(self._run,jid,kind,payload))
            return public.copy()
    def _run(self,jid,kind,payload):
        with self.lock:
            row,_=self.rows[jid]
            row['estado']='running'
        try:
            data,code=self.dispatch(kind,payload)
        except Exception:
            data,code={'erro':'Erro interno da operação isolada.'},503
        with self.lock:
            row['estado']='completed' if code==200 else 'failed'
            row.update(resultado=data,codigo=code)
    def list(self):
        with self.lock:return [dict(row) for row,_ in self.rows.values()]
    def get(self,jid):
        with self.lock:return dict(self.rows[jid][0])
    def change(self,jid,verb):
        with self.lock:
            row,future=self.rows[jid]
            if verb=='cancelar' and row['estado']=='queued' and future.cancel():
                row['estado']='cancelled'
            elif verb=='retirar' and row['estado']=='completed' and self.withdraw(row['resultado']):
                row['estado']='withdrawn'
            elif verb=='restaurar' and row['estado']=='withdrawn' and self.restore(row['resultado']):
                row['estado']='completed'
            else:raise ValueError('Ação incompatível com o estado; tarefas em execução não são interrompidas.')
            return dict(row)
