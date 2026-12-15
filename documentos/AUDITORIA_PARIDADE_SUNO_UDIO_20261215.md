# ORFEU — paridade competitiva e critérios de aceitação
Data: 15/12/2026. Base do código: 4e87aa257d885e143ea380f68a6443d9ef9366cb. Referências oficiais abaixo, não uma homologação dos serviços pagos. Suno v6.1/v6.1-wild (documentação de 14/12/2026), Studio 2.0, Udio Sessions e Voices. O roadmap de julho já não representa todo o mercado.

## Identidade
ORFEU_DOC_TECNICA.md §6: onda de cinco barras animadas. O SVG existente programa/web/orfeu.svg tem fundo #07121e e barras #45b6ff; não é possível provar que corresponde byte a byte a um ícone aprovado antes de sua inclusão. O index da vitrine tinha favicon e imagem vazios; o instalador usava shell32.dll,165. Corrigidos para o mesmo símbolo; ICO derivado das seis formas do SVG, 16/24/32/48/64/128/256 pixels, com alpha. A janela Windows ainda é um processo Python/pywebview, não um executável ORFEU com recurso de ícone incorporado. Exige empacotamento e teste do título/Alt+Tab/barra de tarefas. Não substituir o desenho por outro sem aprovação.

## Matriz funcional
Legenda: C = código e fluxo encontrados (não equivale a qualidade comprovada); P = parcial; F = não localizado na forma requerida; V = validação real necessária. Não atribuir pontos a botões sem efeito.

| Capacidade | Evidência local / lacuna | Estado |
|---|---|---|
| Texto para música, instrumental, letra automática ou própria | /api/musica, /api/sugerir_letra, Criar, ACE-Step | C/V |
| BPM, tom, idioma, estilos múltiplos, exclusões, ousadia | backend.py, Criar; validar parâmetros efetivos por modelo | C/V |
| Seed, variações, duração | backend recebe seed; formulário não envia seed; duração precisa validar limite do motor | P |
| Compasso escolhido pelo músico | backend usa compasso da regra do grafo; falta controle explícito e prioridade da escolha | P |
| Hum-to-song e múltiplas referências | editor de recortes melódicos/rítmicos, guias MIDI; falta fluxo direto e fidelidade demonstrada | P |
| Referências de voz/estilo com pesos independentes | referências dirigidas; não equivale a mistura de timbre cantado e estilo global com sliders | P |
| Referência multimodal imagem/vídeo/texto/áudio | áudio e texto; falta condicionamento visual verificado | P |
| Cover, remix, repaint, mashup | /api/musica_cover, /api/musica_trecho, editor e edicao_musica; mashup local não equivale à geração condicionada | P/V |
| Extend generativo para início/fim, transições | não localizado fluxo completo comparável a Udio/Suno | F |
| Remaster generativo | DSP e normalização presentes; falta candidato neural com fidelidade comparada | P |
| Takes, histórico, undo/redo | patches aprovados, versões e referências persistentes; falta take lanes e undo global | P |
| Split/crop/fade e substituição local | editor com região, 15 operações e preservação fora da região testada sinteticamente | C/V |
| Separação instrumental | Demucs até 6 pistas; modos avançados, remoção de vazamento e qualidade comparada pendentes | P |
| Mixagem e exportação | volume/pan/mudo/solo, MIDI por pista, picos reais; /api/mixar gera apenas MP3 | P |
| WAV/FLAC lossless | Qualidade sonora possui 24 bits; geração, mix e edição legada ainda MP3 | P |
| Multitrack e intervalo WAV 32-bit | WAV float de editor em fluxos específicos; pacote alinhado de todas as pistas e exportação selecionável falta | P |
| Timeline multipista persistente | editor por fonte com marcas e deltas, não DAW completa de clips independentes | P |
| Warp, transientes, stretch sem mudar pitch | guias podem adaptar duração; falta warp interativo por marcador | P |
| Automação de parâmetros | controles e linha vocal, sem automação geral com curvas e render consistente | P |
| Efeitos por canal, buses, sends, sidechain | efeitos locais por região; falta cadeia persistente em tempo real por pista | P |
| MIDI importação, gravação, controle externo | MIDI export e piano roll de guia; falta MIDI clip nativo, entrada, MIDI Learn, pitch bend | P |
| Sintetizador wavetable, envelopes/LFO, presets | guias sintetizadas e pads/código; não é sintetizador completo | P |
| Gerar instrumentos, loops, FX por prompt | MusicGen e bancadas locais; falta fluxo dedicado de sample, BPM e integração DAW | P |
| Plugins criados por linguagem natural | Orquestrador planeja ações; sem host seguro de DSP programável e presets homologados | F |
| Chat de edição com execução auditada | audio_brain + fluxo de nós; não equivale a comando contextual de qualquer clip | P |
| Voz cantada personalizada | XTTS fala, alternativas/cover experimentais; sem validação independente de identidade em canto | P/V |
| Treinar modelos personalizados | corpus, grafo e gostos não alteram pesos; LoRA/adaptadores não homologados | F |
| Letra, pronúncia e sincronização | Whisper, tags, tradução/locução; métricas de canto e idiomas pendentes | P |
| Vídeo com letra | MP4 por áudio, capa, espectro, letra; falta imagem/vídeo generativo, storyboard, lip sync | P |
| Biblioteca, projetos, playlists, pesquisa, lixeira | acervo e tags, favoritos; tela atual não expõe tudo que backend oferece; falta paridade organizacional | P |
| DAW externa / API | Flask local; sem integração DAW externa testada, MIDI ou padrão de plugin homologado | P |
| Locução, dublagem, mistura de vozes | Piper/XTTS e rotas próprias; diferenciar fala de canto | C/V |
| DJ, Beatbox, programação musical | bancadas independentes; validar gravação, exportação, sincronismo | C/V |
| Normalização de acervo e régua interna | Qualidade sonora, LUFS e dBTP, histórico, curva, testes sintéticos | C/V |
| Reconstrução analógica avançada | DSP Hi-Fi/Vintage; não recupera espectro perdido; pesquisa de modelo e testes perceptivos pendentes | P |
| Bateria de análise e seis colunas | Treinamento, matriz, checkpoints; não homologar todos os motores pela interface | C/V |
| Grafo interno / aprendizado de gosto | GEP, estilos_grafo, corpus; aprendizado de pesos não demonstrado | P |
| Segurança e privacidade | local, consentimento de voz; revisar dependências, endpoints, permissões e downloads | P |
| Distribuição | BAT Windows, vitrine, CI Linux; instalador compilado multiplataforma e execução offline verificada pendentes | P |

## Critérios de desenvolvimento e validação
P0: bateria real de 3/10/50 faixas com autorização; medir geração, identidade cantada vs falada, letra, melodia, ritmo, vazamento, duração, estabilidade e VRAM. Exportar mix lossless desde a geração, interface de formatos e prova PCM; corrigir diferenças entre prévia e render de pan/limiter; validar cada botão e integração com fontes reais. Não sobrescrever fontes.
P1: timeline de clips com undo/redo, extensão início/fim, takes, arranjo por compasso, automação, cadeias de efeitos, multitrack alinhado, importação MIDI, gravação e MIDI Learn. Perfis por voz/estilo/seed, controle explícito de compasso.
P2: síntese wavetable, samples generativos, ferramentas de áudio programáveis em sandbox, integração DAW, modelos pessoais por adaptadores com consentimento, multimodal e vídeo. Restauração espectral experimental com evidência separada da fonte.
P3: medição comparativa. Conjunto de prompts e fontes próprios/licenciados, mesmos recortes, 3+ seeds quando suportadas, comparar versão e configuração, testes cegos com volume igualado, registrar falhas, custo e latência. Métricas: CER/WER de letras, F0/ritmo por alinhamento, SI-SDR em stems com referência, pico verdadeiro/LUFS, duração, sucesso de render e qualidade percebida. Udio informa downloads desativados; não contornar restrições; registrar impossibilidade de teste direto. Nenhuma alegação de superioridade sem dados.

## Fontes oficiais
- Suno v6.1 FAQ: https://help.suno.com/en/articles/15140993
- Família v6: https://help.suno.com/en/articles/15305601
- Studio 2.0: https://help.suno.com/en/articles/13670529
- Custom Models: https://help.suno.com/en/articles/11362497
- Suno Sounds: https://help.suno.com/en/articles/10625537
- Visuals: https://help.suno.com/en/articles/14661121-0
- Bridge beta: https://help.suno.com/en/articles/14695169
- MCP: https://help.suno.com/en/articles/14551361
- Udio Sessions: https://help.udio.com/en/articles/11649525-sessions-udio-s-timeline-editing-view
- Udio Voices: https://help.udio.com/en/articles/12055317-voices
- Udio Styles: https://help.udio.com/en/articles/11003046-styles
- Udio Extend: https://help.udio.com/en/articles/10732568-extend-your-song
- Udio downloads: https://help.udio.com/en/articles/12683565-changes-associated-with-the-universal-music-group-umg-partnership
- pywebview icon on Windows: https://pywebview.flowrl.com/guide/faq
