"""Córtex acústico interno do ORFEU, inspirado no LAB Arch-Neural e Nerael.

Formato próprio ORFEU-NGB-1 (SQLite). Não importa cérebros de outros projetos.
Receptores numéricos, hipocampo episódico, unidades acústicas, córtex lexical
e vocal, região motora. A inferência usa propagação ponderada, não ASR.
"""
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from contextlib import contextmanager

SCHEMA="""
CREATE TABLE IF NOT EXISTS nodes(
 id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, camada TEXT NOT NULL,
 mass REAL NOT NULL DEFAULT 1, threshold REAL NOT NULL,
 acumulador REAL NOT NULL DEFAULT 0, disparos INTEGER NOT NULL DEFAULT 0,
 criado_turno INTEGER NOT NULL, vector BLOB, n INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS edges(
 origem INTEGER NOT NULL REFERENCES nodes(id), destino INTEGER NOT NULL REFERENCES nodes(id),
 tipo TEXT NOT NULL, peso REAL NOT NULL, hebb_count INTEGER NOT NULL,
 last_used INTEGER NOT NULL, PRIMARY KEY(origem,destino,tipo));
CREATE INDEX IF NOT EXISTS edge_dest ON edges(destino);
CREATE TABLE IF NOT EXISTS episodes(hash TEXT PRIMARY KEY, turno INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
INSERT OR IGNORE INTO meta VALUES ('formato','ORFEU-NGB-1');
"""
REGIONS={"sensorial":.025,"hipocampo":.015,"cortex_vocal":.01,"cortex_lexical":.01,"motora":.01,"unidade":.025}
EMPTY={"vozes":{},"amostras":{},"nos_palavras":{},"arestas":[]}

def blob(v):
    import numpy as np
    return np.asarray(v,dtype="<f4").tobytes()

def vector(v):
    import numpy as np
    return np.frombuffer(v,dtype="<f4").copy()

def similarity(a,b):
    import numpy as np
    return float(np.exp(-4*np.sqrt(np.mean((np.asarray(a)-np.asarray(b))**2))))

def code(s):return hashlib.sha256(s.encode()).hexdigest()

class Cortex:
    def __init__(self,path):self.path=Path(path)
    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(self.path,timeout=30)
        try:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SCHEMA)
            if c.execute("SELECT value FROM meta WHERE key='formato'").fetchone()[0]!="ORFEU-NGB-1":
                raise ValueError("Formato de cérebro incompatível.")
            yield c
        finally:c.close()
    def node(self,c,key,layer,turn,v=None):
        c.execute("INSERT OR IGNORE INTO nodes(key,camada,threshold,criado_turno,vector) VALUES(?,?,?,?,?)",
                  (key,layer,REGIONS[layer],turn,blob(v) if v is not None else None))
        return c.execute("SELECT id FROM nodes WHERE key=?",(key,)).fetchone()[0]
    def edge(self,c,a,b,kind,turn,strength=1.0):
        c.execute("""INSERT INTO edges VALUES(?,?,?,?,1,?)
                     ON CONFLICT(origem,destino,tipo) DO UPDATE SET
                     peso=min(8.,edges.peso+excluded.peso/(1.+.15*edges.hebb_count)),
                     hebb_count=edges.hebb_count+1,last_used=excluded.last_used""",
                  (a,b,kind,strength,turn))
    def reinforce(self,c,n):
        c.execute("UPDATE nodes SET mass=min(64.,mass+.25),disparos=disparos+1 WHERE id=?",(n,))
    def units(self,c,seq,turn):
        import numpy as np
        existing=c.execute("SELECT id,vector,n FROM nodes WHERE camada='unidade' ORDER BY id").fetchall()
        ids=[x[0] for x in existing];counts=[x[2] for x in existing]
        vecs=[vector(x[1]) for x in existing];result=[]
        for frame in np.asarray(seq,dtype=np.float32):
            if vecs:
                ds=np.sqrt(np.mean((np.asarray(vecs)-frame)**2,axis=1))
                idx=int(np.argmin(ds));near=float(ds[idx])
            else:idx=-1;near=float("inf")
            if near>.24 and len(ids)<512:
                idx=len(ids);ident=self.node(c,"unidade:"+str(idx),"unidade",turn,frame)
                ids.append(ident);counts.append(1);vecs.append(frame.copy())
            else:
                counts[idx]+=1;vecs[idx]+=(frame-vecs[idx])/min(counts[idx],128)
                c.execute("UPDATE nodes SET vector=?,n=?,mass=min(64.,mass+.02) WHERE id=?",
                          (blob(vecs[idx]),counts[idx],ids[idx]))
            result.append(ids[idx])
        return result
    def train(self,c,finger,s,words,turn):
        vocal=self.node(c,"voz:"+s["voz"],"cortex_vocal",turn)
        event=self.node(c,"evento:"+finger,"hipocampo",turn)
        receptor=self.node(c,"timbre:"+finger,"sensorial",turn,s["timbre"])
        phrase_event=self.node(c,"sequencia:"+finger,"hipocampo",turn)
        sequence=self.node(c,"som:"+finger,"sensorial",turn,s["sequencia"])
        self.edge(c,receptor,event,"sensorial",turn)
        self.edge(c,event,vocal,"identidade:"+s["tipo"],turn)
        self.edge(c,sequence,phrase_event,"sensorial",turn)
        self.reinforce(c,vocal)
        ids=self.units(c,s["sequencia"],turn)
        for a,b in zip(ids,ids[1:]):self.edge(c,a,b,"temporal_seq",turn,.2)
        for unit in set(ids):self.edge(c,unit,phrase_event,"unidade_evento",turn,.25)
        if s.get("frase"):
            lex=self.node(c,"frase:"+code(s["frase"]),"cortex_lexical",turn)
            self.edge(c,phrase_event,lex,"significado",turn);self.reinforce(c,lex)
        if s.get("comando"):
            motor=self.node(c,"comando:"+s["voz"]+":"+code(s["comando"]),"motora",turn)
            self.edge(c,phrase_event,motor,"intencao",turn);self.reinforce(c,motor)
        for item in words:
            lex=self.node(c,"palavra:"+code(item["texto"]),"cortex_lexical",turn)
            sensor=self.node(c,"palavra_som:"+item["id"],"sensorial",turn,item["sequencia"])
            episode=self.node(c,"palavra_evento:"+item["id"],"hipocampo",turn)
            self.edge(c,sensor,episode,"sensorial",turn)
            self.edge(c,episode,lex,"significado",turn);self.reinforce(c,lex)
            for u in set(self.units(c,item["sequencia"],turn)):
                self.edge(c,u,episode,"unidade_evento",turn,.25)
        c.execute("INSERT INTO episodes VALUES(?,?)",(finger,turn))
    def update(self,c,g):
        done={row[0] for row in c.execute("SELECT hash FROM episodes")}
        turn=c.execute("SELECT coalesce(max(turno),0) FROM episodes").fetchone()[0]
        pending=[(k,v) for k,v in g["amostras"].items() if k not in done]
        if not pending:return
        words={}
        for node in g["nos_palavras"].values():
            if node.get("tipo")!="palavra":continue
            for ex in node.get("exemplos",[]):
                if isinstance(ex,dict) and "id" in ex:
                    words.setdefault(ex["id"].split(":")[0],[]).append({**ex,"texto":node["texto"]})
        for finger,s in pending:
            turn+=1;self.train(c,finger,s,words.get(finger,[]),turn)
    def save(self,g):
        with self.connection() as c:
            with c:
                c.execute("BEGIN IMMEDIATE")
                self.update(c,g)
                c.execute("INSERT OR REPLACE INTO meta VALUES('perfis',?)",(json.dumps(g,ensure_ascii=False,separators=(",",":")),))
    def load(self,legacy):
        # Migrate without deleting the legacy file; thereafter use only NGB.
        with self.connection() as c:
            row=c.execute("SELECT value FROM meta WHERE key='perfis'").fetchone()
        if row:return json.loads(row[0])
        g=json.loads(Path(legacy).read_text(encoding="utf-8")) if Path(legacy).is_file() else json.loads(json.dumps(EMPTY))
        self.save(g)
        return g
    def propagate(self,c,seeds,kinds,steps=2):
        layer=dict(seeds)
        for _ in range(steps):
            next_layer={}
            for ident,energy in layer.items():
                threshold=c.execute("SELECT threshold FROM nodes WHERE id=?",(ident,)).fetchone()
                if not threshold or energy<threshold[0]:continue
                for dest,weight,kind in c.execute("SELECT destino,peso,tipo FROM edges WHERE origem=?",(ident,)):
                    if kind not in kinds:continue
                    gain=min(.99,.8+.1*weight)
                    value=energy*gain
                    next_layer[dest]=max(next_layer.get(dest,0.),value)
            layer=next_layer
        return layer
    def activate(self,g,f,voice,tipo,dtw):
        with self.connection() as c:
            samples=g["amostras"];voice_seeds={};command_seeds={};labels={}
            for ident,key,v in c.execute("SELECT id,key,vector FROM nodes WHERE camada='sensorial' AND vector IS NOT NULL"):
                if key.startswith("timbre:"):
                    s=samples.get(key[7:])
                    if s and s["tipo"]==tipo:voice_seeds[ident]=similarity(f["timbre"],vector(v))
                elif key.startswith("som:"):
                    s=samples.get(key[4:])
                    if s and s["tipo"]==tipo and s["voz"]==voice and s.get("comando"):
                        command_seeds[ident]=math.exp(-4*dtw(f["sequencia"],s["sequencia"]))
                        labels["comando:"+voice+":"+code(s["comando"])]=s["comando"]
            vs=self.propagate(c,voice_seeds,{"sensorial","identidade:"+tipo})
            cs=self.propagate(c,command_seeds,{"sensorial","intencao"})
            result={};commands={}
            for ident,energy in vs.items():
                key=c.execute("SELECT key FROM nodes WHERE id=?",(ident,)).fetchone()[0]
                if key.startswith("voz:"):result[key[4:]]=energy
            for ident,energy in cs.items():
                key=c.execute("SELECT key FROM nodes WHERE id=?",(ident,)).fetchone()[0]
                if key in labels:commands[labels[key]]=energy
            return result,commands
