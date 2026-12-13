# -*- coding: utf-8 -*-
"""
capa.py - CAPA da musica feita pelo proprio Orfeu (16/11/2026), sem modelo de
imagem baixado (regra do Douglas): a arte nasce do DNA da musica.

- cores: da emocao e do tom (maior = quente/claro, menor = frio/escuro),
- ondas concentricas: o ritmo (BPM) define a distancia entre os aneis,
- raios e particulas: a energia e os agudos,
- textura: a "aspereza"/ataque,
- titulo e estilo escritos embaixo.
Cada musica gera uma arte diferente (semente = hash do arquivo) e repetivel.
"""
import os
import math
import hashlib

PALETAS = {
    "alegre":    [(255, 196, 61), (255, 107, 107), (255, 159, 243), (72, 219, 251)],
    "energetico": [(255, 71, 87), (255, 165, 2), (46, 213, 115), (30, 144, 255)],
    "agressivo": [(220, 20, 60), (40, 40, 40), (255, 99, 72), (120, 0, 0)],
    "triste":    [(52, 73, 94), (116, 185, 255), (162, 155, 254), (45, 52, 54)],
    "sombrio":   [(20, 20, 35), (108, 92, 231), (75, 0, 130), (0, 206, 201)],
    "calmo":     [(129, 236, 236), (85, 239, 196), (223, 230, 233), (116, 185, 255)],
    "romantico": [(253, 121, 168), (232, 67, 147), (255, 234, 167), (108, 52, 131)],
    "neutro":    [(99, 110, 114), (0, 206, 201), (253, 203, 110), (45, 52, 54)],
}


def _paleta(emocao, escala):
    e = (emocao or "").lower().split("/")[0]    # "Agressivo/energetico" -> a 1a palavra manda
    chave = "neutro"
    for k in PALETAS:
        if k[:5] in e:
            chave = k
            break
    if "energ" in e and chave == "neutro":
        chave = "energetico"
    pal = list(PALETAS[chave])
    if (escala or "").lower().startswith(("men", "min")):   # tom menor: mais escuro e frio
        pal = [(int(r * 0.7), int(g * 0.75), min(255, int(b * 1.05))) for r, g, b in pal]
    return chave, pal


def gerar(dna, destino, titulo="", estilo="", tamanho=768, semente=None):
    """dna: dict do dna_sonoro (bpm, energia, brilho, agudos, aspereza, emocao, escala...)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    sem = int(hashlib.sha1(str(semente or titulo or dna).encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(sem)
    W = H = int(tamanho)
    chave, pal = _paleta(dna.get("emocao"), dna.get("escala"))
    bpm = float(dna.get("bpm") or 100)
    energia = float(dna.get("energia") or 50) / 100.0
    agudos = float(dna.get("agudos") or dna.get("brilho") or 50) / 100.0
    aspereza = float(dna.get("aspereza") or 30) / 100.0

    # fundo: degrade radial entre duas cores da paleta
    y, x = np.mgrid[0:H, 0:W]
    cx, cy = W * (0.35 + 0.3 * rng.random()), H * (0.35 + 0.3 * rng.random())
    r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (W * 0.9)
    c0, c1 = np.array(pal[0], float), np.array(pal[3], float)
    fundo = (c0[None, None] * (1 - np.clip(r, 0, 1)[..., None]) + c1[None, None] * np.clip(r, 0, 1)[..., None])
    # ondas concentricas: distancia entre aneis vem do BPM
    passo = max(6.0, 900.0 / max(40.0, bpm))
    onda = 0.5 + 0.5 * np.sin(r * W / passo + rng.random() * 6.28)
    cor_onda = np.array(pal[1], float)
    fundo = fundo * (1 - 0.35 * energia * onda[..., None]) + cor_onda[None, None] * (0.35 * energia * onda[..., None])
    # textura (aspereza)
    fundo += rng.normal(0, 18 * aspereza + 3, (H, W, 1))
    img = Image.fromarray(np.clip(fundo, 0, 255).astype("uint8"), "RGB")

    d = ImageDraw.Draw(img, "RGBA")
    # raios (energia) a partir do centro
    for k in range(int(8 + 40 * energia)):
        ang = rng.random() * 2 * math.pi
        comp = W * (0.2 + 0.6 * rng.random())
        cor = pal[2] + (int(60 + 120 * energia),)
        d.line([(cx, cy), (cx + comp * math.cos(ang), cy + comp * math.sin(ang))], fill=cor, width=int(1 + 3 * rng.random()))
    # particulas (agudos)
    for k in range(int(30 + 250 * agudos)):
        px, py = rng.random() * W, rng.random() * H
        rr = 1 + 6 * rng.random() * (1 - agudos * 0.5)
        cor = pal[int(rng.integers(0, 4))] + (int(90 + 140 * rng.random()),)
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=cor)
    # circulo central (o "disco")
    raio = W * (0.12 + 0.12 * energia)
    d.ellipse([cx - raio, cy - raio, cx + raio, cy + raio], outline=pal[1] + (220,), width=int(3 + 6 * energia))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))

    # titulo e estilo
    if titulo or estilo:
        d = ImageDraw.Draw(img, "RGBA")
        fonte_path = next((p for p in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf") if os.path.exists(p)), None)
        def fonte(t):
            try:
                return ImageFont.truetype(fonte_path, t) if fonte_path else ImageFont.load_default()
            except Exception:
                return ImageFont.load_default()
        d.rectangle([0, H * 0.78, W, H], fill=(0, 0, 0, 120))
        tt = (titulo or "")[:34]
        tam = int(W * 0.065)
        f1 = fonte(tam)
        while tt and d.textlength(tt, font=f1) > W * 0.9 and tam > 14:
            tam -= 2
            f1 = fonte(tam)
        d.text((W * 0.05, H * 0.81), tt, font=f1, fill=(255, 255, 255, 240))
        d.text((W * 0.05, H * 0.81 + tam * 1.25), (estilo or "")[:60], font=fonte(int(W * 0.032)), fill=(230, 230, 230, 200))
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    img.save(destino, quality=92)
    return destino, chave
