"""Importação opt-in de ZIPs históricos sem manifesto. Nunca atesta autenticidade."""
import json
import re
import shutil
import stat
import zipfile
from pathlib import Path

from backup_local import ROOTS, MANIFEST, _safe_name, _copy_hash

MAX_BYTES = 16 * 1024**3
MAX_FILES = 100000
WINDOWS_DEVICE = re.compile(r"^(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])(?:\.|$)", re.I)


def inventory(z):
    records = []
    prefix = None
    seen = set()
    directories = {}
    total = 0
    for info in z.infolist():
        raw = info.filename
        name = raw.rstrip("/") if info.is_dir() else raw
        if not name or raw.startswith("/") or "\\" in raw or ":" in raw or any(c in raw for c in '\x00<>|"*?'):
            raise ValueError("Caminho inseguro no ZIP histórico.")
        parts = name.split("/")
        if any(not p or p in (".", "..") or p.endswith((" ", ".")) or WINDOWS_DEVICE.match(p) for p in parts):
            raise ValueError("Caminho inseguro no ZIP histórico.")
        mode = stat.S_IFMT(info.external_attr >> 16)
        if info.flag_bits & 1 or mode not in (0, stat.S_IFREG, stat.S_IFDIR) or (mode == stat.S_IFDIR and not info.is_dir()):
            raise ValueError("Entrada especial ou criptografada no ZIP histórico.")
        # Diretórios vazios não são restaurados. Apenas prefixos conhecidos.
        if info.is_dir():
            if not any(tuple(parts)==x[:len(parts)] for x in (("ORFEU","programa"),("programa",))) and not any(p in ROOTS for p in parts):
                raise ValueError("Diretório fora do patrimônio reconhecido.")
            continue
        for candidate in ((), ("programa",), ("ORFEU", "programa")):
            if tuple(parts[:len(candidate)]) == candidate and len(parts)>len(candidate) and parts[len(candidate)] in ROOTS:
                current = candidate
                break
        else:
            raise ValueError("ZIP histórico contém arquivos fora dos diretórios de dados.")
        if prefix is not None and prefix != current:
            raise ValueError("Prefixos de diretórios misturados.")
        prefix = current
        rel = "/".join(parts[len(prefix):])
        _safe_name(rel)
        key = rel.casefold()
        if key in seen:
            raise ValueError("Entradas duplicadas no ZIP histórico.")
        seen.add(key)
        for i in range(1,len(rel.split("/"))):
            directory="/".join(rel.split("/")[:i])
            if directories.setdefault(directory.casefold(),directory)!=directory:
                raise ValueError("Diretórios com capitalização divergente.")
        total += info.file_size
        if total > MAX_BYTES or len(records) >= MAX_FILES:
            raise ValueError("ZIP histórico excede os limites de extração.")
        records.append((info,rel))
    if not records:
        raise ValueError("Nenhum arquivo de dados reconhecido.")
    for key in seen:
        if any("/".join(key.split("/")[:i]) in seen for i in range(1,len(key.split("/")))):
            raise ValueError("Conflito entre arquivo e diretório.")
    return records, total


def extract(archive, dest):
    """Extrai exclusivamente para um diretório novo e devolve hashes atuais."""
    dest = Path(dest)
    with zipfile.ZipFile(archive) as z:
        if MANIFEST in z.namelist():
            raise ValueError("Manifesto presente: use a restauração verificável.")
        rows,total = inventory(z)
        if shutil.disk_usage(dest.parent).free < 2*total:
            raise OSError("Espaço insuficiente para duas cópias.")
        with Path(archive).open("rb") as src:
            archive_hash = _copy_hash(src,None)[1]
        result = {}
        dest.mkdir(exist_ok=False)
        try:
            for info,rel in rows:
                target = dest / rel
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(info) as src,target.open("xb") as dst:
                    n,h = _copy_hash(src,dst)
                if n != info.file_size:
                    raise ValueError("Comprimento divergente.")
                with target.open("rb") as src:
                    if _copy_hash(src,None)!=(n,h):
                        raise ValueError("Erro de leitura após extração.")
                result[rel] = {"bytes":n,"sha256_atual":h}
            report = {"schema":1,"zip_sha256_atual":archive_hash,"arquivos":result,
                      "proveniencia_historica_verificada":False,"aviso":"Hashes criados durante o resgate; não há referência histórica. Timestamps e identidades de samples podem exigir revisão."}
            (dest/"inventario_resgate_historico.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            return report
        except BaseException:
            shutil.rmtree(dest)
            raise
