# ORFEU — candidato Hub/Biblioteca, gráficos e pulsos (25/12/2026)

## Escopo de interface

- Identidade visual do titular: lira azul, marinho/ciano com brilho moderado. Cabeçalho integrado, controles Windows; 1024×720 mínimo na janela candidata e validação em 1280×850.
- Hub: pesquisa e filtros por metadados, quatro atalhos, vozes em 2×2, lista de músicas criadas separada, instrumentos/efeitos abaixo, projetos expansíveis e player fixo. Restante das bancadas mantido; não houve homologação integral.
- O catálogo usa consultas existentes e estados vazios honestos. Músicas criadas usam origem gerada registrada; importação, treino, covers e edições sem origem confirmada não são contados como autorais.
- Análises locais: acesso explícito a descritores numéricos autorizados, separado de faixas autorais ou vozes aprendidas. O formato visual_observacoes.json, em dados_aprendizado da raiz de dados autorizada do ORFEU, deve vir de revisão autorizada com SHA de fonte, prova e consentimento. A rota somente lê campos definidos em hub_visual.py. Não acessa mídia nem a base original por padrão. Sem arquivo, não inventa dados. O envelope agregado pico/RMS e as cinco bandas de potência são resumos não invertíveis, não PCM nem forma de onda reconstruída. Valores de nível são registrados, não medidores ao vivo.
- desktop.py contém ponte de controles da janela em pywebview; execução nativa isolada testada via WebView2. O empacotamento oficial pywebview/instalador exige homologação adicional; Linux/macOS não verificados.

## Pulsos acústicos: revisão consultiva

Subpainel na bancada de aprendizado. Grafo especializado de 15 nós, 20 conexões e 3 guardas fixos. Roteia métricas acústicas existentes e hipóteses, revisa e registra recibos idempotentes e feedback reversível. Não redefine GEP/córtex anterior, não aprende pesos automaticamente, não gera áudio e não promove resultados.

Rotas locais: GET /api/acoustic-pulses/status, POST /api/acoustic-pulses/plan, POST /api/acoustic-pulses/review. O modo de observações já medidas só recebe um manifesto numérico local explicitamente aprovado, com SHA configurado em ORFEU_ACOUSTIC_REVIEW_MANIFEST_SHA e caminho fornecido por ORFEU_ACOUSTIC_REVIEW_MANIFEST; omitir mantém indisponível. ORFEU_FACTORY_REPOS_ROOT aponta para fábricas locais compatíveis verificadas por hash. Ausência/incompatibilidade resulta em abstenção. O plano é consultivo, sem executar motores de mídia.

## QA sanitizado

- Hub e janela candidata WebView2: 1280×850 e 1024×720, um cabeçalho, três controles; maximizar/restaurar/minimizar aprovados. Central de projetos consultou SQLite real de QA, criação e exclusão testadas (0→1→0). Screenshot de QA mantido local por conter observações privadas.
- Visualização: dois envelopes agregados reais autorizados e cinco registros anônimos inspecionados sem reproduzir, copiar ou gerar mídia. Não foram publicados arrays, nomes, hashes de arquivo, mídia ou manifesto.
- Pulsos: 100/100 correspondências à política numérica independente e quatro fábricas em QA com 100 observações preexistentes; 24/24 limites sintéticos. Idempotência, retomada e feedback reversível aprovados. O botão real de consulta de observação aprovada retornou HTTP 200, 13 pulsos e quatro fábricas em estado consultivo. Não é prova de qualidade musical, melhoria neural, generalização ou treinamento.
- O checkpoint de mineração e seus dados anteriores permaneceram preservados. Nenhuma importação de pesos, corpus ou banco privado no GitHub.

## Changelog

R3: estrutura visual e biblioteca classificadas por origem; envelopes/níveis/espectro somente com evidência; novo visor local de dados aprovados; camada consultiva acústica e quatro fábricas. Sem alteração do núcleo de áudio/modelos. Branch principal intacta.
