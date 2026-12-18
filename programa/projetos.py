# -*- coding: utf-8 -*-
"""Central de Projetos: SQLite transacional e migração não destrutiva do JSON."""
import contextlib
import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path


APP_DIR = os.path.dirname(os.path.abspath(__file__))
from data_root import data_path
DADOS = data_path(APP_DIR, "dados_aprendizado")
PROJ = os.path.join(DADOS, "projetos.json")
SCHEMA = 1
MAX_ID = 2**53 - 1  # precisão de inteiros na interface JavaScript

def _db_path():
    return Path(PROJ).with_suffix(".sqlite3")

def _json(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

def _validate_legacy(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("projetos"), list):
        raise ValueError("JSON de projetos inválido. Nenhum dado foi alterado.")
    ids = set()
    for p in doc["projetos"]:
        if (not isinstance(p, dict) or type(p.get("id")) is not int
                or not 0 <= p["id"] < MAX_ID or p["id"] in ids
                or not isinstance(p.get("nome"), str) or not isinstance(p.get("criado"), str)
                or not isinstance(p.get("itens"), list)
                or any(not isinstance(u, str) for u in p["itens"])):
            raise ValueError("Projeto antigo inválido ou ID duplicado; preserve o JSON e revise-o antes de migrar.")
        ids.add(p["id"])
    return doc

def _snapshot():
    try:
        raw = Path(PROJ).read_bytes()
    except FileNotFoundError:
        return {"projetos":[]}, None
    return _validate_legacy(json.loads(raw.decode("utf-8"))), hashlib.sha256(raw).hexdigest()

def _initialize(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA:
        return
    if version != 0 or conn.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone():
        raise ValueError("Esquema SQLite incompatível. Restaure uma cópia verificada; não foi modificado.")
    doc, digest = _snapshot()
    conn.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("CREATE TABLE projetos (id INTEGER PRIMARY KEY AUTOINCREMENT, ordem INTEGER NOT NULL UNIQUE, nome TEXT NOT NULL, criado TEXT NOT NULL, extras TEXT NOT NULL)")
    conn.execute("CREATE TABLE itens (pid INTEGER NOT NULL REFERENCES projetos(id) ON DELETE CASCADE, ordem INTEGER NOT NULL, url TEXT NOT NULL, PRIMARY KEY(pid, ordem))")
    conn.execute("CREATE INDEX itens_url ON itens(pid,url)")
    for i,p in enumerate(doc["projetos"]):
        extras={k:v for k,v in p.items() if k not in {"id","nome","criado","itens"}}
        conn.execute("INSERT INTO projetos VALUES (?,?,?,?,?)",(p["id"],i,p["nome"],p["criado"],_json(extras)))
        conn.executemany("INSERT INTO itens VALUES (?,?,?)",((p["id"],j,u) for j,u in enumerate(p["itens"])))
    metadata={"legacy_sha256":digest,"legacy_count":len(doc["projetos"]),
              "root_extras":{k:v for k,v in doc.items() if k!="projetos"}}
    conn.executemany("INSERT INTO metadata VALUES (?,?)",((k,_json(v)) for k,v in metadata.items()))
    conn.execute(f"PRAGMA user_version={SCHEMA}")

def _commit(conn):
    conn.commit()

@contextlib.contextmanager
def _transaction():
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or Path(PROJ).is_symlink():
        raise ValueError("Links em arquivos de projetos não são aceitos.")
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=FULL")
        # DELETE journal keeps the database self-contained when idle for backup.
        if conn.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Banco em modo de journal incompatível; faça backup antes de converter.")
        conn.execute("BEGIN IMMEDIATE")
        _initialize(conn)
        yield conn
        _commit(conn)
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

def _project(conn, pid):
    row = conn.execute("SELECT id,nome,criado,extras FROM projetos WHERE id=?",(pid,)).fetchone()
    if row is None:
        return None
    return {**json.loads(row[3]),"id":row[0],"nome":row[1],"criado":row[2],
            "itens":[r[0] for r in conn.execute("SELECT url FROM itens WHERE pid=? ORDER BY ordem",(pid,))]}

def _name(nome):
    if not isinstance(nome,str) or not nome.strip() or len(nome.strip())>200:
        raise ValueError("Nome de projeto deve ter de 1 a 200 caracteres.")
    return nome.strip()

def _url(url):
    if not isinstance(url,str) or not url or len(url)>4096 or "\0" in url:
        raise ValueError("Referência inválida.")
    return url

def criar(nome):
    nome = _name(nome or "Projeto")
    with _transaction() as conn:
        ordem = conn.execute("SELECT COALESCE(MIN(ordem),0)-1 FROM projetos").fetchone()[0]
        cursor = conn.execute("INSERT INTO projetos(ordem,nome,criado,extras) VALUES (?,?,?,?)",
                              (ordem,nome,time.strftime("%d/%m/%Y"),"{}"))
        if cursor.lastrowid>MAX_ID:
            raise ValueError("Limite de IDs atingido.")
        return _project(conn,cursor.lastrowid)

def listar():
    with _transaction() as conn:
        return [{"id":i,"nome":n,"criado":c,"n":q} for i,n,c,q in conn.execute(
            "SELECT p.id,p.nome,p.criado,(SELECT COUNT(*) FROM itens WHERE pid=p.id) FROM projetos p ORDER BY p.ordem")]

def obter(pid):
    with _transaction() as conn:
        return _project(conn,pid)

def add_item(pid,url):
    url = _url(url)
    with _transaction() as conn:
        if _project(conn,pid) is None:
            return None
        if not conn.execute("SELECT 1 FROM itens WHERE pid=? AND url=?",(pid,url)).fetchone():
            ordem = conn.execute("SELECT COALESCE(MAX(ordem),-1)+1 FROM itens WHERE pid=?",(pid,)).fetchone()[0]
            conn.execute("INSERT INTO itens VALUES (?,?,?)",(pid,ordem,url))
        return _project(conn,pid)

def remove_item(pid,url):
    with _transaction() as conn:
        conn.execute("DELETE FROM itens WHERE pid=? AND url=?",(pid,url))
        return _project(conn,pid)

def renomear(pid,nome):
    nome = _name(nome)
    with _transaction() as conn:
        conn.execute("UPDATE projetos SET nome=? WHERE id=?",(nome,pid))
        return _project(conn,pid)

def apagar(pid):
    # Only metadata: do not delete media files.
    with _transaction() as conn:
        return bool(conn.execute("DELETE FROM projetos WHERE id=?",(pid,)).rowcount)

def exportar():
    """Formato compatível com versões anteriores; não sobrescreve a fonte."""
    with _transaction() as conn:
        extras=json.loads(conn.execute("SELECT value FROM metadata WHERE key='root_extras'").fetchone()[0])
        return {**extras,"projetos":[_project(conn,i[0]) for i in conn.execute("SELECT id FROM projetos ORDER BY ordem")]}

def estado():
    with _transaction() as conn:
        meta={k:json.loads(v) for k,v in conn.execute("SELECT key,value FROM metadata")}
        return {"motor":"SQLite","schema":SCHEMA,"integridade":conn.execute("PRAGMA quick_check").fetchone()[0],
                "projetos":conn.execute("SELECT COUNT(*) FROM projetos").fetchone()[0],
                "migrados":meta["legacy_count"],"sha256_legado":meta["legacy_sha256"]}

def exportar_arquivo(destino):
    """Exportação manual/CLI somente para novo arquivo, para rollback seguro."""
    p=Path(destino)
    if p.resolve() in {Path(PROJ).resolve(),_db_path().resolve()} or p.exists() or p.is_symlink():
        raise FileExistsError("Escolha um novo arquivo, sem substituir os dados ativos.")
    # Serialize before creating a destination; remove only our new file on error.
    data=json.dumps(exportar(),ensure_ascii=False,indent=2)
    f=p.open("x",encoding="utf-8")
    try:
        with f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        p.unlink(missing_ok=True)
        raise
    return p

if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exportar",type=Path)
    args=parser.parse_args()
    if args.exportar: print(exportar_arquivo(args.exportar))
    else: print(json.dumps(estado(),ensure_ascii=False))
