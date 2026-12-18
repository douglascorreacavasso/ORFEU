"""Rascunhos independentes da origem HTTP; revisão otimista e escrita atômica."""
import json
import threading
from pathlib import Path
from persistencia_galeria import salvar_json

MAX_BYTES = 1024 * 1024
NAMES = ("midi", "loops", "visual")
LOCK = threading.RLock()


class Conflict(ValueError):
    pass


class Sessions:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, name):
        if name not in NAMES:
            raise ValueError("Bancada inválida.")
        return self.directory / ("sessao_" + name + ".json")

    def read(self, name):
        with LOCK:
            path = self._path(name)
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return {"schema": 1, "revisao": 0, "dados": None}
            if (not isinstance(doc, dict) or doc.get("schema") != 1
                    or type(doc.get("revisao")) is not int or doc["revisao"] < 1
                    or not isinstance(doc.get("dados"), dict)):
                raise ValueError("Sessão corrompida. Preserve o arquivo e recupere o backup.")
            return doc

    def write(self, name, expected, data, validate=lambda x: x):
        if type(expected) is not int or expected < 0 or not isinstance(data, dict):
            raise ValueError("Revisão ou conteúdo inválido.")
        with LOCK:
            old = self.read(name)
            if old["revisao"] != expected:
                raise Conflict("Outra janela alterou a sessão. Reabra a bancada.")
            data = validate(data)
            if not isinstance(data, dict) or len(json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")) > MAX_BYTES:
                raise ValueError("Sessão excede o limite de 1 MiB.")
            if old["dados"] == data:
                return old
            doc = {"schema": 1, "revisao": expected + 1, "dados": data}
            salvar_json(self._path(name), doc)
            return doc


def validate_visual(data):
    result = {}
    for k, v in data.items():
        if k == "orfeu_tema" and v in ("neon", "suave"):
            result[k] = v
        elif k in ("orfeu_grande", "orfeu_tour_off") and v in ("0", "1"):
            result[k] = v
        elif k.startswith("orfeu_tour_visto_") and len(k) <= 80 and k[17:].replace("_", "").isalnum() and v == "1":
            result[k] = v
        else:
            raise ValueError("Preferência visual inválida.")
    if len(result) > 100:
        raise ValueError("Limite de preferências excedido.")
    return result


def registrar(app, directory, out):
    from flask import jsonify, request
    import midi_studio
    import loops_studio
    import sintetizador
    store = Sessions(directory)

    def midi(data):
        p = midi_studio.validar(data.get("projeto"))
        patches = sintetizador.validar_patches(data.get("patches", {}))
        wave = data.get("onda", "seno")
        advanced = data.get("avancado", False)
        if wave not in midi_studio.WAVES or type(advanced) is not bool:
            raise ValueError("Opções MIDI inválidas.")
        return {"projeto": p, "patches": patches, "onda": wave, "avancado": advanced}

    validators = {"midi": midi, "loops": lambda d: loops_studio.validar(out, d, verificar_fontes=False),
                  "visual": validate_visual}

    @app.route("/api/sessao/<name>", methods=["GET", "POST"])
    def sessao_local(name):
        try:
            if name not in validators:
                raise ValueError("Bancada inválida.")
            if request.method == "GET":
                return jsonify(store.read(name))
            if request.content_length is None or request.content_length > MAX_BYTES + 4096:
                return jsonify(erro="Pedido excede o limite."), 413
            d = request.get_json(silent=True)
            if not isinstance(d, dict):
                raise ValueError("Pedido inválido.")
            with LOCK:
                if name == "visual":
                    # Preferências independentes: atualizar apenas as chaves modificadas.
                    old = store.read(name)
                    partial = d.get("dados")
                    if not isinstance(partial, dict):
                        raise ValueError("Preferências inválidas.")
                    return jsonify(store.write(name, old["revisao"], {**(old["dados"] or {}), **partial}, validators[name]))
                return jsonify(store.write(name, d.get("revisao"), d.get("dados"), validators[name]))
        except Conflict as exc:
            return jsonify(erro=str(exc)), 409
        except (ValueError, OSError, TypeError, OverflowError) as exc:
            return jsonify(erro=str(exc)), 422
