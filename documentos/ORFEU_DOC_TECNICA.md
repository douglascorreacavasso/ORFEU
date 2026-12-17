# ORFEU — Documentação Técnica Completa
**Versão 8.0** · Estúdio local de Música e Voz · Plataforma de orquestração multi-motor
> **v8 (camada de inteligência):** DNA Sonoro Universal, Banco Vetorial local,
> Fila de tarefas assíncrona, Cache por hash, Audio Brain (planejador por regras)
> e os motores **AFINA** (afinação/harmonia) e **LIMPA** (restauração) agora
> construídos. Ver a seção 13 e o arquivo `ORFEU_DOC_TECNICA_V8.md`.

> Documento de referência para consulta técnica (inclusive em outras IAs).
> Contém: arquitetura, stack, estrutura de arquivos, todos os endpoints,
> modelo de dados, design system, funcionalidades por tela e limitações.

---

## 1. VISÃO GERAL

O ORFEU **não é um único modelo de IA**. É uma **plataforma de orquestração**:
um núcleo ("Mestre") que coordena motores especialistas. O Mestre nunca gera
áudio sozinho — ele decide qual motor usar, com quais parâmetros, e junta os
resultados.

**Princípios de projeto:**
1. **100% local** — sem nuvem, sem créditos, sem limite de uso.
2. **Modular** — cada capacidade é um módulo Python isolado.
3. **Plugável** — motores entram/saem sem reescrever o app.
4. **Honesto** — nada é simulado; o que não funciona é declarado.
5. **Auto-reparável** — diagnostica e conserta o próprio ambiente.

**Máquina alvo de referência:** NVIDIA RTX 3060 12 GB · Ryzen 7 5700X · 32 GB RAM · Windows.

---

## 2. STACK TÉCNICA

| Camada | Tecnologia | Papel |
|---|---|---|
| Interface | HTML + CSS + JS puro (sem framework) | UI single-file, tema TRON |
| Janela | **pywebview** | Janela nativa do Windows (não é navegador) |
| Servidor | **Flask** (localhost, porta livre automática) | API REST local |
| Áudio (DSP) | **FFmpeg** via `imageio-ffmpeg` | Efeitos, EQ, mix, conversão, medição |
| Pitch/Formante | filtro **rubberband** do FFmpeg | Transformação de voz |
| Análise | **librosa** + **numpy** | BPM, tom, escala, acordes, cromatograma |
| TTS | **Piper** (ONNX) | Locução texto→fala |
| Clonagem | **XTTS v2 (coqui-tts)** + PyTorch | Clonagem de voz |
| Stems | **Demucs** (htdemucs_6s) + PyTorch | Separação em 6 camadas |
| Música | **ACE-Step 1.5** (servidor externo, API HTTP) | Geração de música cantada |
| Ambiente | **uv** (Astral) | Gerencia Python 3.12 e dependências |
| Persistência | Arquivos **JSON** locais | Biblioteca, presets, config, projetos |

### Requisito crítico de versão
**PyTorch não existe para Python 3.13/3.14.** O instalador usa `uv` para baixar
um **Python 3.12** e cria o venv com ele (`uv venv --seed`, o `--seed` garante pip
dentro do venv). Todo comando de instalação usa o caminho absoluto
`venv\Scripts\python.exe -m pip` — nunca `pip` do PATH.

---

## 3. ESTRUTURA DE ARQUIVOS

```
ORFEU/
├── ORFEU.bat              # botão de abrir (janela nativa)
├── INSTALAR.bat           # instalador completo + auto-teste (197 linhas)
├── desktop.py     (173)   # sobe servidor, abre janela, PÁGINA DE ERRO
├── backend.py     (767)   # servidor Flask, 42 endpoints
├── motor_voz.py   (430)   # Piper, efeitos, masterização, envelope, clonagem
├── voz_morph.py    (95)   # transformação de voz (tom/timbre/brilho)
├── analise.py     (127)   # BPM, tom, escala, acordes, níveis, cromatograma
├── biblioteca.py  (115)   # acervo, etiquetas, favoritos, DNA
├── motores.py     (160)   # registro multi-motor + instalação sob demanda
├── projetos.py     (72)   # central de projetos
├── aprendizado.py (113)   # presets, pronúncia, clones
├── vozes.py        (41)   # vozes criadas
├── config.py       (39)   # preferências persistentes
├── reparo.py      (112)   # auto-diagnóstico e auto-reparo
├── web/index.html (1799)  # interface completa (tema TRON)
├── gerados/               # saída de áudio (criada em uso)
├── uploads/               # arquivos enviados
├── vozes/                 # modelos .onnx do Piper
├── dados_aprendizado/     # JSONs de persistência
└── motores/               # ACE-Step-1.5/ e YuE/ (clones do GitHub)
```

---

## 4. API REST — 42 ENDPOINTS

### Páginas
| Método | Rota | Função |
|---|---|---|
| GET | `/` | Interface principal |
| GET | `/gerados/<f>` | Serve arquivos de áudio gerados |
| GET | `/web/<f>` | Assets estáticos |

### Status e sistema
| Método | Rota | Retorno |
|---|---|---|
| GET | `/api/status` | dispositivo, gpu, clonagem, vozes, ambiências, acabamentos |
| GET | `/api/sistema` | gpu, ram, python, ffmpeg, versão, contagens do acervo |
| GET | `/api/hardware` | gpu + ram (para a barra superior, polling 5 s) |
| GET/POST | `/api/config` | lê/grava preferências |
| GET | `/api/logs` | últimas 40 linhas do `orfeu_log.txt` |
| POST | `/api/limpar_cache` | apaga áudios gerados |
| POST | `/api/backup` | gera `.zip` de `dados_aprendizado/` |
| GET | `/api/diagnostico` | 16+ verificações de saúde |
| POST | `/api/reparar` | conserta pastas e JSONs corrompidos |

### Música
| Método | Rota | Corpo / Função |
|---|---|---|
| POST | `/api/musica` | `{estilo, letra, bpm, tom, duracao, instrumental, criatividade, seed, persona, negativo, versoes}` |
| GET | `/api/musica_status` | `{online, baixado, url}` do ACE-Step |
| POST | `/api/ligar_musica` | sobe `uv run acestep-api` (porta 8001) |
| GET | `/api/oraculo` | sorteia estilo/BPM/tom |

### Voz
| Método | Rota | Função |
|---|---|---|
| POST | `/api/locucao` | TTS + ambiência + voz criada + envelope de intensidade |
| POST | `/api/clonar_voz` | multipart: `nome, texto, idioma, inicio, fim, referencia` |
| GET | `/api/clones` | lista clones salvos |
| GET | `/api/voz_presets` | 8 presets de transformação |
| POST | `/api/morph` | `{url, tom, timbre, brilho, salvar}` |
| POST | `/api/salvar_voz` | salva cadeia de efeitos como voz nomeada |
| GET | `/api/vozes_criadas` | lista vozes criadas |
| POST | `/api/pronuncia` | ensina pronúncia (escrito → falado) |

### Áudio / Mixagem
| Método | Rota | Função |
|---|---|---|
| POST | `/api/subir` | importa qualquer formato (extrai áudio de vídeo) |
| POST | `/api/mixar` | mixdown com volume/pan/EQ6/solo/mudo/fade → mp3\|wav\|flac\|ogg |
| POST | `/api/editar` | prévia da cadeia de efeitos manual |
| POST | `/api/melhorar` | masterização (6 acabamentos) |
| POST | `/api/medir` | LUFS, pico, RMS |
| POST | `/api/stems` | separa faixas de arquivo enviado |
| POST | `/api/extrair_url` | separa faixas de item da biblioteca |
| POST | `/api/analisar` | análise completa (engenharia reversa) |

### Biblioteca / Projetos / Motores
| Método | Rota | Função |
|---|---|---|
| GET | `/api/biblioteca` | sons, favoritos, tags |
| POST | `/api/etiquetar` `/api/favoritar` `/api/apagar` | gestão de itens |
| POST | `/api/dna` | calcula e persiste DNA musical |
| GET | `/api/aprendizado` | resumo do que o sistema aprendeu |
| GET | `/api/motores` | lista motores + status + instalável |
| POST | `/api/motor_instalar` | instala motor sob demanda |
| GET | `/api/projetos` `/api/projeto` | lista / detalhe |
| POST | `/api/projeto_criar` `_add` `_remove` `_apagar` | CRUD de projetos |

---

## 5. MODELO DE DADOS (JSON em `dados_aprendizado/`)

```jsonc
// biblioteca.json
{"sons":[{
  "id": 1234567, "nome": "Camada vocals", "url": "/gerados/x.mp3",
  "tipo": "camada",              // som|camada|voz|mix|master|musica|locucao
  "tags": ["vocals","camada"],
  "favorito": false,
  "dna": {"bpm":128,"tom":"G","escala":"Maior","duracao":"03:12",
          "energia":72,"dinamica":48,"complexidade":33,
          "emocao":"Alegre/energético","lufs":-11.2,"acordes":["G","Em","C","D"]}
}]}

// vozes_criadas.json  → nome → cadeia de efeitos
{"Locutor Grave": {"tom":-3,"corpo":6,"brilho":2,"eco":10}}

// clones.json → nome → lista de wavs de referência
{"Minha Voz": ["uploads/ref_Minha_Voz_123.wav"]}

// projetos.json
{"projetos":[{"id":8494,"nome":"Álbum 2026","criado":"17/07/2026","itens":["/gerados/a.mp3"]}]}

// config.json
{"voz_padrao":0,"ambiencia_padrao":"Nenhum","formato_padrao":"mp3",
 "previa_ao_vivo":true,"qualidade":"alta","motores_off":[]}

// pronuncia.json   {"Cavasso":"Cavassu"}
// presets.json     {"Nome":{"voz_idx":0,"energia":70,"tom":2,"nota":3,"usos":5}}
```

---

## 6. DESIGN SYSTEM (tema TRON)

```css
--bg:#0A0F1E        /* fundo geral        */  --panel:#111A2E   /* painéis     */
--panel2:#152238    /* painel interno     */  --raise:#1B2B45   /* elevado     */
--ink:#E6F0FF       /* texto principal    */  --muted:#8A93A3   /* secundário  */
--faint:#4b586b     /* terciário          */
--gold:#2FA9FF      /* AZUL NEON (acento) */  --gold-dim:#1c6bb0
--amethyst:#5CE1E6  /* CIANO (acento 2)   */  --amethyst-dim:#2f8f96
--ok:#4fd07a  --warn:#f0c04a  --err:#ff5c6c
--line:rgba(120,180,255,.10)  --line2:rgba(120,180,255,.20)
```

**Tipografia:** `Cormorant Garamond` (títulos/itálicos decorativos) + `Inter` (UI).
**Layout:** grid `230px | 1fr | 292px` (rail · centro · inspector), topbar 60 px, footbar 28 px.
**Identidade:** logo = onda sonora de 5 barras animadas (equalizer CSS); favicon SVG embutido.
**Componentes-chave:** `.chip`, `.tag`, `.btn`, `.mini`, `.tgl` (toggle), `.motcard`,
`.bibcard`, `.mcard`, `.ch` (canal de mixer), `.knob` (SVG rotativo), `.vu` (VU meter).

---

## 7. FUNCIONALIDADES POR TELA

### 7.1 MÚSICA (estilo Suno — 2 colunas)
**Coluna esquerda (composição):**
- Alternância **Simples** ↔ **Personalizado**
- Toggle **Instrumental** (sem vocais)
- *Simples:* campo de descrição livre + Oráculo + gerar estrutura de letra
- *Personalizado:*
  - Editor de **letra** com botões de marcação `[verso] [refrão] [ponte] [solo] [final]`, contador de caracteres/palavras
  - **Estilo** + 16 etiquetas clicáveis
  - **Excluir estilos** (prompt negativo)
  - **BPM** (60–180), **Tom** (9 opções)
  - **Criatividade** (0–100 → `guidance_scale` 3.0–15.0)
  - **Semente** (reproduz geração idêntica)
  - **Voz que canta** (persona: voz criada ou clonada)
- **Duração livre** — padrão vazio = *a IA decide* (+ atalhos 2:30/3:30/4:12/10:00)
- Status do motor + botão **Ligar motor**
- Toggle **2 versões** (gera candidatos para comparar)
- Botão **✦ Criar música** + linha de status com erro detalhado

**Coluna direita (suas músicas):** busca, cards com capa em gradiente
determinístico (hash do nome), tom/escala/BPM/emoção do DNA, e ações rápidas
(+ mesa · ✦ DNA · ↧ baixar). Card ativo fica destacado.

### 7.2 MIXER PROFISSIONAL (abaixo, na aba Música)
Três sub-abas:
- **Mixer** — canais verticais: knob de PAN em SVG (arraste vertical, duplo-clique centraliza), botões S/M, **VU meter animado por Web Audio API**, fader −40…+6 dB, leitura em dB, botão editar. Canal **MASTER** com LUFS/RMS/Peak. Presets: Pop, Rock, Eletrônica, Acústico, Cinemático, Podcast, Zerar.
- **EQ Paramétrico** — 6 bandas (80 Hz, 220 Hz, 1.2 kHz, 3.5 kHz, 6 kHz, 12 kHz), −12…+12 dB, curva desenhada em canvas em tempo real, aplicada de verdade na exportação.
- **Master / Análise** — LUFS integrado, True Peak, RMS, faixa dinâmica.

**Exportação:** MP3 · WAV · FLAC · OGG.

### 7.3 VOZ (locução)
TTS Piper, ambiências (Rádio, Podcast, Cinemático, Sussurro, Telefone, Estádio),
voz criada aplicada por cima, controles de energia/tom/velocidade/volume, e a
**linha de intensidade**: canvas com pontos arrastáveis em 2 eixos, botões
`+ ponto` / `− ponto` / `Resetar` — vira envelope de volume no tempo (ffmpeg
`volume=eval=frame` com expressão linear por partes).

**Clonagem de voz:** nome do clone, upload de referência, **recorte por
início/fim em segundos**, texto, idioma (pt/en/es).

### 7.4 LABORATÓRIO
- Prévia ao vivo (debounce ~450 ms)
- Básicos: tom, velocidade, corpo, presença, brilho, eco, coro, distorção, volume
- Pro: reverb, delay, compressor, saturação, noise gate, phaser, flanger
- **Transformar voz (3 pilares):** TOM (pitch) · TIMBRE (formante) · BRILHO
  + 8 presets (Homem→Mulher, Mulher→Homem, Criança, Idoso, Gigante, Robô, Locutor)
- Masterização: 6 acabamentos
- Salvar como nova voz

### 7.5 ANÁLISE · 7.6 BIBLIOTECA · 7.7 MOTORES IA · 7.8 PROJETOS · 7.9 CONFIGURAÇÕES
Ver seções 4 e 5 para endpoints e dados. Resumo:
- **Análise:** BPM, tom+escala (confiança %), acordes, LUFS/pico/RMS, cromatograma.
- **Biblioteca:** busca, 8 categorias, cards, DNA musical, etiquetas, favoritos.
- **Motores IA:** 12 motores em 4 categorias, status verde/plugin, **botão INSTALAR** sob demanda.
- **Projetos:** CRUD, grafo por tipo, estatísticas.
- **Configurações:** sistema real, preferências aplicadas, liga/desliga motores, backup, cache, logs, **auto-reparo**.

---

## 8. ALGORITMOS PRÓPRIOS

**Detecção de tom (Krumhansl-Schmuckler):** correlaciona o cromatograma médio
com os 12 perfis maiores e menores; retorna tom, escala e confiança.

**Detecção de acordes:** templates de tríade (maior/menor) × 12 rotações,
produto escalar por janela temporal, deduplicação de repetições consecutivas.

**Transformação de voz (formante isolado):**
```
TIMBRE: asetrate(sr·F) → aresample(sr) → atempo(1/F) → rubberband(pitch=1/F)
        (desloca formantes SEM alterar o pitch final)
TOM:    rubberband(pitch=2^(semitons/12), formant=preserved)
```

**Envelope de intensidade:** pontos (x,y) → expressão `if(lt(t,t1), interp, …)`
aplicada em `volume=eval=frame`.

**DNA musical:** energia = f(RMS), dinâmica = f(pico−RMS), complexidade = nº de
notas ativas no cromatograma, emoção = heurística (escala × BPM).

---

## 9. TRATAMENTO DE ERROS (v7)

1. **Página de erro em vez de tela preta** — se o servidor não subir, abre HTML
   explicando o motivo técnico + passo a passo da correção.
2. **Interceptador global de `fetch`** — timeout (120 s normal / 900 s geração),
   captura de HTTP 5xx, mensagens amigáveis, painel flutuante de erro.
3. **`window.onerror` + `unhandledrejection`** — nada falha em silêncio.
4. **Validação antes de enviar** — duração, semente, campos obrigatórios.
5. **Erros do backend com contexto** — HTTP code + trecho da resposta do motor.
6. **Verificação crítica no instalador** — se o venv ficar sem Flask, o
   instalador **para** e avisa em destaque.
7. **Auto-reparo** — reparo silencioso no startup; JSON corrompido vira backup e é resetado.
8. **Logs** — `setup_log.txt` (instalação) e `orfeu_log.txt` (execução).

---

## 10. O QUE O SISTEMA APRENDE

Não há re-treino de rede neural (inviável localmente e degradaria a qualidade).
O aprendizado real e acumulativo é: **favoritos**, **presets**, **vozes criadas
e clonadas**, **etiquetas**, **dicionário de pronúncia**, **DNA musical** e
**preferências de uso**. Tudo em `dados_aprendizado/` e incluído no backup.

---

## 11. LIMITAÇÕES CONHECIDAS (declaradas)

| Item | Situação |
|---|---|
| Geração de música cantada | Exige ACE-Step ligado (motor externo, GBs de modelo) |
| Qualidade vs. Suno | ACE-Step base/turbo local ≠ data center |
| ASIO / buffer / taxa de amostragem | Impossível: janela web não acessa driver nativo |
| Export MIDI / partitura | Não implementado |
| Colaboração em tempo real / nuvem | Fora de escopo (produto local) |
| "Emoção" do DNA | Heurística (escala + BPM), não análise de sentimento |
| Motores AFINA e LIMPA | ✅ Construídos na v8 (AFINA: harmonia + auto-tune por f0; LIMPA: denoise/de-hum/de-click/dereverb via FFmpeg, com DeepFilterNet opcional) |
| Inpainting (regerar trecho) | Planejado; depende do ACE-Step |
| Python 3.13/3.14 | Sem PyTorch — instalador força Python 3.12 no venv |

---

## 12. ROADMAP

- **Fase A** ✅ Mixer profissional (pan, EQ6, solo, fades, export multi-formato)
- **Fase B** ⏳ ACE-Step cabeado ponta a ponta (mapear resposta real da API)
- **Fase C** ⏳ Inpainting / regerar trecho / extend / cover
- **Fase D** ✅ Motor **AFINA** (auto-tune por f0 + harmonia em 3 vozes) — v8
- **Fase E** ✅ Motor **LIMPA** (denoise/de-hum/de-click/dereverb; DeepFilterNet opcional) — v8
- **Fase I** ✅ Camada de inteligência v8: DNA Sonoro, Banco Vetorial, Fila, Cache, Audio Brain
- **Fase F** ⏳ Automação por linha do tempo, sends/buses
- **Fase G** ⏳ Whisper: transcrição e sincronização letra↔áudio
- **Fase H** ⏳ Piano-roll de melodia, undo/redo global, atalhos

---

## 13. CAMADA DE INTELIGÊNCIA (v8)

A v8 adiciona 7 módulos Python novos, todos **100% offline** e cabeados no
`backend.py` com import tolerante (se um módulo faltar, o app sobe do mesmo
jeito e só aquele endpoint responde erro claro). Nenhum quebra o que já existia.

### 13.1 Módulos novos

| Arquivo | Papel | Depende de |
|---|---|---|
| `dna_sonoro.py` | DNA SONORO universal (50+ atributos p/ qualquer som) | librosa, numpy |
| `memoria_vetorial.py` | Banco vetorial local + busca por similaridade | FAISS (opcional) / numpy |
| `fila.py` | Fila de tarefas assíncrona (jobs em background) | stdlib (ThreadPoolExecutor) |
| `cache.py` | Cache por hash de parâmetros (não reprocessa) | stdlib (hashlib) |
| `audio_brain.py` | Planejador por regras (interpreta pedido → plano) | config, aprendizado |
| `motor_limpa.py` | Restauração: denoise/de-hum/de-click/dereverb | FFmpeg + DeepFilterNet opcional |
| `motor_afina.py` | Afinação (auto-tune por f0) + harmonia 3 vozes | FFmpeg/rubberband + librosa |

### 13.2 Endpoints novos (18)

```
GET  /api/v8/status          estado de cada módulo da camada de inteligência
POST /api/dna_sonoro         calcula DNA sonoro + indexa no banco vetorial
POST /api/similares          acha sons parecidos por vetor de DNA
POST /api/misturar_sons      item mais próximo da média de 2 DNAs
GET  /api/vetorial_status    total indexado + backend (FAISS/numpy)
POST /api/brain              interpreta pedido em linguagem natural → plano
GET  /api/fila               lista de jobs
GET  /api/fila/status?id=    progresso/estado de um job
POST /api/fila/cancelar      cancela um job (cooperativo)
POST /api/fila/limpar        remove jobs concluídos
GET  /api/limpa/opcoes       tipos de limpeza + qual motor será usado
POST /api/limpa              enfileira limpeza → devolve id do job
GET  /api/afina/opcoes       tipos de harmonia
POST /api/afina/harmonia     enfileira geração de harmonia → id do job
POST /api/afina/afinar       enfileira auto-tune → id do job
GET  /api/cache/stats        entradas e reaproveitamentos
POST /api/cache/limpar       zera o índice de cache
```

### 13.3 DNA Sonoro — o que é medido de verdade

Todos os atributos são **medidos** com librosa+numpy, não inventados. Categorias:
energia/dinâmica (RMS, pico, LUFS, crest factor), espectro/cor (centroide,
rolloff, largura de banda, planicidade, graves/médios/agudos), textura/ataque
(ataque, transientes, aspereza, harmonicidade, percussividade, zero-crossing),
espaço (largura estéreo por correlação L/R, ambiência), ruído/naturalidade
(ruído de fundo, % silêncio), musical (tom/escala Krumhansl), e dois campos
**heurísticos declarados**: `emocao` (escala × BPM × energia) e `tipo_provavel`
(música / fala / ruído-ambiente / percussivo / tom-puro).

O `_vetor` de 17 dimensões extraído do DNA alimenta o banco vetorial.

### 13.4 Limitações honestas da v8

- **`tipo_provavel`** é heurística, não um classificador neural. Acerta os
  casos típicos; uma senóide pura pode ser rotulada "música" (é 100% harmônica).
- **Banco vetorial** usa o DNA acústico como vetor, não um embedding neural.
  Ótimo para "acusticamente parecido" (chuva ~ cachoeira). Um encoder neural
  local pode ser plugado depois trocando só a origem do vetor.
- **`misturar_sons`** NÃO gera áudio novo — encontra o item existente mais
  próximo da média de dois DNAs. Geração real dependeria de motor generativo.
- **Auto-tune (AFINA)** corrige por análise de f0; funciona em vocal solo limpo
  e avisa quando o áudio é polifônico/ruidoso demais, em vez de estragar.
- **`dereverb` (LIMPA)** por FFmpeg é aproximado (atenua cauda). Remoção
  perfeita de reverb exige modelo neural dedicado.
- **Fila** expõe CANCELAR (cooperativo), não "pausar no meio da GPU" — isso
  não seria confiável e não é prometido.
- **Audio Brain** é um planejador por regras (palavras-chave + heurísticas),
  não uma LLM. Instantâneo e offline; declara o que assumiu quando o pedido
  é ambíguo (campo `em_aberto`).


## Mesa SMR / ASMR (V1)
Bancada de design sonoro local: batidas binaurais, monaurais e isocrônicas, frequências configuráveis, texturas de ruído, dois recortes do acervo, mix, fades, WAV float32 estéreo 48 kHz, sessão em disco, exportação JSON e envio ao Arranjador. SMR é faixa de ritmo EEG; o áudio não mede nem garante indução desse ritmo. ASMR é produção de texturas. Sem finalidade clínica. Consulte [planejamento e critérios](MESA_SMR_ASMR_20261217.md). V1 candidata, CI e homologação pendentes.
