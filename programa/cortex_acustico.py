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
CREATE TABLE IF NOT EXISTS acoustic_paths(evento INTEGER PRIMARY KEY REFERENCES nodes(id), unidades BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS motor_paths(motor INTEGER NOT NULL REFERENCES nodes(id), evento INTEGER NOT NULL REFERENCES nodes(id), palavras TEXT NOT NULL, PRIMARY KEY(motor,evento));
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

def compact_path(ids):
    """Preserve order while ignoring repetitions of the same adjacent unit."""
    out=[]
    for i in ids:
        i=int(i)
        if not out or out[-1]!=i:out.append(i)
    return out

def path_blob(ids):
    import numpy as np
    return np.asarray(compact_path(ids),dtype="<i4").tobytes()

def path_read(data):
    import numpy as np
    return np.frombuffer(data,dtype="<i4").tolist()

def path_similarity(a,b):
    """Ordered edit distance, normalized by the longer sequence."""
    a,b=compact_path(a),compact_path(b)
    if not a or not b:return 0.
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+int(x!=y)))
        prev=row
    return max(0.,1.-prev[-1]/max(len(a),len(b)))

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
    def unit_model(self,c):
        import numpy as np
        rows=c.execute("SELECT id,vector FROM nodes WHERE camada='unidade' AND vector IS NOT NULL ORDER BY id").fetchall()
        if not rows:return [],None
        return [r[0] for r in rows],np.stack([vector(r[1]) for r in rows])
    def quantize(self,seq,model):
        import numpy as np
        ids,vecs=model
        if not ids:return [],0.
        frames=np.asarray(seq,dtype=np.float32)
        if frames.ndim!=2 or not len(frames):return [],0.
        ds=np.sqrt(np.mean((frames[:,None,:]-vecs[None,:,:])**2,axis=2))
        nearest=np.argmin(ds,axis=1)
        quality=float(np.mean(np.exp(-4*ds[np.arange(len(frames)),nearest])))
        return compact_path(ids[i] for i in nearest),quality
    def remember_motor(self,c,motor,event,phrase):
        # Label supplied during confirmed training, not a transcript of a query.
        words=["palavra:"+code(w) for w in phrase.split() if w]
        if words:
            c.execute("INSERT OR IGNORE INTO motor_paths VALUES(?,?,?)",
                      (motor,event,json.dumps(words,separators=(",",":"))))
    def remember_path(self,c,event,ids):
        c.execute("INSERT OR REPLACE INTO acoustic_paths VALUES(?,?)",(event,path_blob(ids)))
    def backfill_paths(self,c):
        # Legacy NGB: rebuild only missing paths from existing receptors.
        # Do not repeat training or strengthen historical edges during migration.
        rows=c.execute("""SELECT e.destino,n.vector FROM nodes n JOIN edges e ON e.origem=n.id
            WHERE n.camada='sensorial' AND (n.key LIKE 'som:%' OR n.key LIKE 'palavra_som:%')
            AND e.tipo='sensorial' AND NOT EXISTS(SELECT 1 FROM acoustic_paths p WHERE p.evento=e.destino)""").fetchall()
        if not rows:return
        model=self.unit_model(c)
        for event,raw in rows:
            seq=vector(raw).reshape(-1,13)
            ids,_=self.quantize(seq,model)
            self.remember_path(c,event,ids)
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
        self.remember_path(c,phrase_event,ids)
        for a,b in zip(ids,ids[1:]):self.edge(c,a,b,"temporal_seq",turn,.2)
        for unit in set(ids):self.edge(c,unit,phrase_event,"unidade_evento",turn,.25)
        if s.get("frase"):
            lex=self.node(c,"frase:"+code(s["frase"]),"cortex_lexical",turn)
            self.edge(c,phrase_event,lex,"significado",turn);self.reinforce(c,lex)
        if s.get("comando"):
            motor=self.node(c,"comando:"+s["voz"]+":"+code(s["comando"]),"motora",turn)
            self.edge(c,phrase_event,motor,"intencao",turn);self.reinforce(c,motor)
            self.remember_motor(c,motor,phrase_event,s["frase"])
        for item in words:
            lex=self.node(c,"palavra:"+code(item["texto"]),"cortex_lexical",turn)
            sensor=self.node(c,"palavra_som:"+item["id"],"sensorial",turn,item["sequencia"])
            episode=self.node(c,"palavra_evento:"+item["id"],"hipocampo",turn)
            self.edge(c,sensor,episode,"sensorial",turn)
            self.edge(c,episode,lex,"significado",turn);self.reinforce(c,lex)
            word_units=self.units(c,item["sequencia"],turn)
            self.remember_path(c,episode,word_units)
            for u,v in zip(word_units,word_units[1:]):self.edge(c,u,v,"temporal_seq",turn,.2)
            for u in set(word_units):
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
    def backfill_motors(self,c,g):
        # Migrate existing explicit phrase->command bindings without retraining.
        for finger,s in g["amostras"].items():
            if not s.get("comando") or not s.get("frase"):continue
            row=c.execute("""SELECT m.id,e.id FROM nodes m JOIN edges a ON a.destino=m.id
                JOIN nodes e ON e.id=a.origem WHERE m.key=? AND e.key=? AND a.tipo='intencao'""",
                ("comando:"+s["voz"]+":"+code(s["comando"]),"sequencia:"+finger)).fetchone()
            if row:self.remember_motor(c,*row,s["frase"])
    def save(self,g):
        with self.connection() as c:
            with c:
                c.execute("BEGIN IMMEDIATE")
                self.update(c,g)
                self.backfill_paths(c)
                self.backfill_motors(c,g)
                c.execute("INSERT OR REPLACE INTO meta VALUES('perfis',?)",(json.dumps(g,ensure_ascii=False,separators=(",",":")),))
    def load(self,legacy):
        # Migrate without deleting the legacy file; thereafter use only NGB.
        with self.connection() as c:
            row=c.execute("SELECT value FROM meta WHERE key='perfis'").fetchone()
            if row:
                g=json.loads(row[0])
                with c:
                    self.backfill_paths(c)
                    if not c.execute("SELECT 1 FROM meta WHERE key='motor_paths_v1'").fetchone():
                        self.backfill_motors(c,g)
                        c.execute("INSERT INTO meta VALUES('motor_paths_v1','1')")
        if row:return g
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
    def acoustic_events(self,c,seq):
        """Sensory unit firing -> episodic candidates -> ordered path match.
        Only events reached through learned unit synapses are eligible.
        """
        path,quality=self.quantize(seq,self.unit_model(c))
        if not path:return {}
        seeds={i:quality for i in set(path)}
        reached=self.propagate(c,seeds,{"unidade_evento"},steps=1)
        results={}
        for event,energy in reached.items():
            row=c.execute("SELECT unidades FROM acoustic_paths WHERE evento=?",(event,)).fetchone()
            if row:
                score=path_similarity(path,path_read(row[0]))
                if score>=.35:results[event]=energy*score
        return results
    def lexical_candidates(self,seq):
        """Private isolated-word/phrase retrieval; not free-form ASR."""
        with self.connection() as c:
            events=self.acoustic_events(c,seq)
            scores=self.propagate(c,events,{"significado"},steps=1)
            return {c.execute("SELECT key FROM nodes WHERE id=?",(k,)).fetchone()[0]:v
                    for k,v in scores.items()}
    def decode_words(self,c,seq):
        """Bounded compositional lexical decoder on the learned unit graph.
        Returns internal node keys, never a general-purpose transcript.
        Unknown units remain explicit gaps; they cannot authorize a command.
        """
        import numpy as np
        path,quality=self.quantize(seq,self.unit_model(c))
        if not path or quality<.45 or len(path)>180:return []
        # Candidate dictionary comes only from active unit->episode->lexical routes.
        reached=self.propagate(c,{u:quality for u in set(path)},{"unidade_evento"},steps=1)
        by_first={}
        for event,energy in reached.items():
            rows=c.execute("""SELECT n.key,p.unidades FROM acoustic_paths p
                JOIN edges e ON e.origem=p.evento AND e.tipo='significado'
                JOIN nodes n ON n.id=e.destino
                WHERE p.evento=? AND n.key LIKE 'palavra:%' AND n.threshold<=?""",(event,energy)).fetchall()
            for key,raw in rows:
                template=path_read(raw)
                if not 2<=len(template)<=180:continue
                by_first.setdefault(template[0],[]).append((key,template,energy))
        if not by_first:return []
        # Minimum-cost segmentation with an explicit unknown option. A lexical
        # match must cover at least two units, agree in order, and clear .75.
        n=len(path);cost=[float("inf")]*(n+1);cost[0]=0.;back=[None]*(n+1)
        for i in range(n):
            if not math.isfinite(cost[i]):continue
            if cost[i]+1.<cost[i+1]:
                cost[i+1]=cost[i]+1.;back[i+1]=(i,None,0.)
            for key,template,energy in by_first.get(path[i],[]):
                length=len(template)
                for size in range(max(2,length-2),min(n-i,length+2)+1):
                    score=path_similarity(path[i:i+size],template)
                    if score<.75:continue
                    confidence=score*energy
                    # Reject weak activations, including disabled synapses.
                    if confidence<.35:continue
                    value=cost[i]+.22+(1-confidence)*size
                    if value<cost[i+size]:
                        cost[i+size]=value;back[i+size]=(i,key,confidence)
        out=[];i=n
        while i>0 and back[i] is not None:
            start,key,score=back[i];out.append((key,score));i=start
        return list(reversed(out)) if i==0 else []
    def composed_commands(self,c,seq,voice):
        words=self.decode_words(c,seq)
        if not words or any(key is None for key,_ in words):return {}
        keys=[key for key,_ in words];score=min(v for _,v in words)
        results={}
        # Only explicitly taught motor paths may fire. No free-form text parsing
        # and no new arbitrary command is inferred from recognized vocabulary.
        for key,raw,weight,threshold in c.execute("""SELECT n.key,p.palavras,e.peso,n.threshold
                FROM motor_paths p JOIN nodes n ON n.id=p.motor
                JOIN edges e ON e.origem=p.evento AND e.destino=p.motor AND e.tipo='intencao'
                WHERE n.key LIKE ?""",("comando:"+voice+":%",)):
            if json.loads(raw)==keys and score>=threshold:
                results[key]=max(results.get(key,0.),score*min(.99,.8+.1*weight))
        return results
    def activate(self,g,f,voice,tipo,dtw):
        with self.connection() as c:
            samples=g["amostras"];voice_seeds={};command_seeds={};labels={}
            events=self.acoustic_events(c,f["sequencia"]) if voice else {}
            for ident,key,v in c.execute("SELECT id,key,vector FROM nodes WHERE camada='sensorial' AND vector IS NOT NULL"):
                if key.startswith("timbre:"):
                    s=samples.get(key[7:])
                    if s and s["tipo"]==tipo:voice_seeds[ident]=similarity(f["timbre"],vector(v))
                elif key.startswith("som:"):
                    s=samples.get(key[4:])
                    if s and s["tipo"]==tipo and s["voz"]==voice and s.get("comando"):
                        event=c.execute("SELECT id FROM nodes WHERE key=?",("sequencia:"+key[4:],)).fetchone()
                        unit_score=events.get(event[0],0.) if event else 0.
                        # Require both the learned ordered-unit route and continuous acoustic similarity.
                        if unit_score>0:
                            command_seeds[ident]=math.exp(-4*dtw(f["sequencia"],s["sequencia"]))*(.65+.35*unit_score)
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
            if voice and tipo=="fala":
                for key,energy in self.composed_commands(c,f["sequencia"],voice).items():
                    if key in labels:commands[labels[key]]=max(commands.get(labels[key],0.),energy*.8)
            return result,commands
