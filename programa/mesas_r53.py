# -*- coding: utf-8 -*-
"""Projetos das mesas de som (Beatbox e ASMR): guardar, abrir, apagar e pôr o resultado na biblioteca."""
import json
import os
import re
import secrets
import threading


class Mesa:
    def __init__(self, bib, ffmpeg, area, tag, listas):
        self.bib, self.ffmpeg, self.area, self.tag, self.listas = bib, ffmpeg, area, tag, listas
        self.pasta = bib.dados / (area + "_r53")
        self.trava = threading.RLock()

    def _arq(self, i):
        if not re.fullmatch(r"[0-9a-f]{16}", str(i)):
            raise ValueError("Projeto inválido.")
        return self.pasta / (i + ".json")

    def listar(self):
        r = []
        for p in self.pasta.glob("*.json") if self.pasta.is_dir() else []:
            if re.fullmatch(r"[0-9a-f]{16}", p.stem):
                try:
                    r.append({"id": p.stem, "titulo": json.loads(p.read_text(encoding="utf-8"))["titulo"], "quando": p.stat().st_mtime})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
        return {"projetos": sorted(r, key=lambda x: -x["quando"])}

    def abrir(self, i):
        p = self._arq(i)
        if not p.is_file():
            raise ValueError("Este projeto não existe mais.")
        return {"id": i, "projeto": json.loads(p.read_text(encoding="utf-8"))}

    def salvar(self, d):
        s = d.get("projeto")
        if not isinstance(s, dict) or not isinstance(s.get("titulo"), str) or not 1 <= len(s["titulo"].strip()) <= 160:
            raise ValueError("Projeto inválido.")
        for k in self.listas:
            if not isinstance(s.get(k), list) or len(s[k]) > 2000:
                raise ValueError("Projeto inválido.")
        i = d.get("id") or secrets.token_hex(8)
        q = self._arq(i)
        with self.trava:
            q.parent.mkdir(parents=True, exist_ok=True)
            tmp = q.with_suffix("." + secrets.token_hex(4) + ".tmp")
            tmp.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, q)
        return {"id": i}

    def apagar(self, i):
        p = self._arq(i)
        if p.is_file():
            (self.pasta / "apagados").mkdir(exist_ok=True)
            os.replace(p, self.pasta / "apagados" / p.name)
        return {"ok": True}

    def guardar(self, origem, nome):
        """Resultado pronto, feito no Orfeu: vai para a biblioteca sem perda."""
        import biblioteca as BIB
        import formatos_r53 as FMT
        import soundfile as sf
        q = self.bib.gerados / f"{self.area}_{secrets.token_hex(8)}.flac"
        FMT.converter(self.ffmpeg(), origem, q, taxa=48000, canais=2)
        BIB.add_som(str(nome or "Sem nome")[:120], "/gerados/" + q.name, tags=[self.tag], tipo=self.tag)
        return {"url": "/gerados/" + q.name, "duracao": sf.info(str(q)).duration}

    def objetos(self, rota, request, recebido):
        """Objetos 3D da pessoa: só os pontos da malha, em números de 32 bits."""
        import shutil

        def por():
            f = request.files.get("arquivo")
            if not f:
                raise ValueError("Não chegou nenhum objeto.")
            p = recebido(f)
            try:
                d = p.read_bytes()
                if not d or len(d) % 36 or len(d) > 900000 * 12:
                    raise ValueError("Este objeto 3D não pôde ser lido.")
                nome = f"{self.area}_objeto_{secrets.token_hex(8)}.bin"
                (self.bib.gerados / nome).write_bytes(d)
                return {"url": "/gerados/" + nome}
            finally:
                shutil.rmtree(p.parent, ignore_errors=True)
        rota(self.area + "/objeto", por, ("POST",), 12 << 20)


def register(rota, corpo, bib, ffmpeg, request, recebido, grande, area, tag, listas):
    import shutil
    m = Mesa(bib, ffmpeg, area, tag, listas)
    post = ("POST",)
    rota(area, m.listar)
    rota(area + "/abrir", lambda: m.abrir(corpo()["id"]), post)
    rota(area + "/salvar", lambda: m.salvar(corpo()), post, 16 << 20)
    rota(area + "/apagar", lambda: m.apagar(corpo()["id"]), post)

    def guardar():
        f = request.files.get("arquivo")
        if not f:
            raise ValueError("Não chegou nenhum som.")
        p = recebido(f)
        try:
            return m.guardar(p, request.form.get("nome"))
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)
    rota(area + "/guardar", guardar, post, grande)
    return m
