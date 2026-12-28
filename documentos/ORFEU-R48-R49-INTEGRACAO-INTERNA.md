# ORFEU R48/R49 — integração interna no candidato 1.0.38

## R48: referências ampliadas
Sete TXT únicos e as vinte vistas de DSP recebidas foram tratados como referências/hipóteses. A bibliografia técnica auditada e as fórmulas estão em README-R48-ANALYTICS.md e DOCUMENTACAO-ESPECTRAL-R48.md. Não se considera demonstração de software real pelos nomes dos mockups. O código executado é o candidato SciPy/NumPy e os motores já existentes.

| Técnica | Implementação comprovada / limite |
|---|---|
| CWT Morlet/Mexican Hat/Paul, 48 vozes | análise complexa/real, COI teórico e máscara de borda conservadora, limite de trabalho. Rotina reduzida Morlet 150–4800 Hz, 4 vozes/oct para os chunks. |
| Microfase/amostras e clipping | DC, cruzamentos zero, PSD próxima Nyquist, plateau, oversample proxy, não dBTP certificado nem prova de alias. DAG source→micro/alias→bundle mede efetivamente. |
| Infrassom/subgrave | 5–120 Hz zoom com decimação anti-alias e Welch, exigência de ciclos, sem inventar resolução ou SPL. |
| Ultrassom | apenas PCM original nativo e banda abaixo de Nyquist; teste diagnóstico 384 kHz/150 kHz realizado. R46 converte a 44,1 kHz, portanto NÃO medir ultrassom original destes chunks. |
| Modulação | passa-banda/Hilbert/envelope/FFT; 2–40 Hz nos chunks 4,5s, abstenção insuficiência. 0,05 Hz não detectável nessa janela. |
| GCC-PHAT/coerência/transferência | apenas duas variantes declaradas sincronizadas e referência calibrada quando pertinente. Sem autoexecução sobre fontes não comparáveis. |
| Fase/zero-crossing/polar | vista da PSD original e fase Hilbert só em edição explicitamente autorizada, não ângulo físico nem recuperação de informação. |
| Estéreo/azimute | perfil mid/side, coerência, lag e diferença de nível; sem azimute absoluto sem geometria conhecida. Panning/máscara é edição separada. |
| Cepstrum/eco | atraso relativo candidato corroborado, abstenção em ambiguidade/não-evidência; não afirma sala/destino. |
| Partials | apenas resumo de picos persistentes sem trajetórias temporais, sem síntese nem reconstrução musical. |
| FIR16/HPSS/transiente/tonal | SciPy filtros simétricos e partições do sinal existente, resíduos, latência de filtro e limites. Edição expressamente solicitada; sem geração automática. |
| Máscaras/denoise/dehum/reverb | seleção e parâmetros explícitos, IR conhecida, sem equalar dB SPL sem calibração, sem blind dereverb/WPE proclamado. |
| Timbre/clusters | vetores MFCC agregados, KMeans/DBSCAN em cohort explícita, sem classificação automática de instrumento ou pessoas. |
| Vozes sobrepostas | sem modelo neural adicional verificado, abstenção; não inferir número de pessoas por gráfico. |
| Freeze/morph | somente edição autorizada de arquivos locais existentes e resultado separado; não é reconstrução de material ausente. |
| DAG/receita | ordem topológica Kahn, limites de aridade/tipo, ciclo recusado, dependência/recibo; latência declarada não executa PDC realtime. |

### Fluxo real da extensão
Cada chunk aprovado no checkpoint técnico R46 revalida fonte, PCM, VAD, Demucs, seis arquivos estimados. Observações R47 e R48 independentes, nunca mudam recibo/estimativas R46. R48 executa sete observações por chunk: micro/alias DAG (4 nós efetivamente executados), subgrave, modulação, estéreo, cepstrum, parciais agregadas e CWT limitada. Status por operação measured / abstention / pending; repetição usa recibo existente. Guard CPU <55%, RAM ≥9GiB; worker serial sem GPU, sidecar opcional ORFEU_R48_ANALYTICS=0. Falhas auxiliares não marcam a mineração antiga como falha. Resumo técnico não é um modelo treinado. Nenhuma identidade é certificada.

### Prova real
58/58 testes isolados do analytics R48 e 11/11 spectral R48, além de 24/24 analítica R47 e 13/13 extração R47. Integração R47 3/3, R46 4/4, R44 22/22; também 3 chunks de teste de retomada real R46, 6 recibos nativos de VAD/Demucs genuínos reutilizados sem rerodá-los: 9 medidas R47, 21 observações R48 (16 medidas + 5 abstenções metodológicas), 73 arquivos QA originais preservados. Reexecução idempotente: 9/9 e 21/21. Provas locais PROOF-R47-NATIVE-REUSED.json e PROOF-R48-NATIVE-GRAPH.json. R48 grafo técnico real no mesmo SQLite de conhecimento R35: 56 nós, 87 arestas, 30 pulsos (25 medições e 5 abstenções), tabelas conceitos/relações/evidência/feedback anteriores preservadas. Pulsos são observações, não treino de rede neural. Código candidato não instalado ainda.

## R49 — feedback por pista e audição real, sem outra bancada
Cada pista tem ordem canônica 01 vocal, 02 percussão, 03 baixo, 04 guitarra, 05 teclas, 06 demais sons. Números não são contagem de fontes identificadas. Pista quase silenciosa RMS <−60 dBFS é resíduo, mantém áudio diagnóstico original sem elevar ganho. Positivo é feedback da estimativa, não aprovação de instrumento/voz. Negativo não apaga nada; registra revisão e motivo. As opções são silêncio/ruído, vazamento, voz/instrumento errado, timbre/energia, trecho ausente, ritmo/tempo e outro; nota opcional. SHA da fonte, SHA estimado, label (distingue bytes iguais) e versão/pin de estimador fazem a chave. Evento de decisão/comando preserva timestamp/antecessor e recibo; clique duplicado é idempotente. Feedback entra no grafo por evento explicitamente humano; revisões têm estado separado. Não há treino neural ou alteração de banco aprovado.

### Forma de onda verdadeira
WaveAccumulator lê WAV estimado integral por segundo em streaming. Mantém min/max em até 480 bins de frames contíguos, RMS realmente calculado nas amostras, faixa digital e duração igual ao original decodificado, sem inventar desenho ou truncar. Marca o primeiro bloco de 1s com RMS >−45 dBFS e contagem/duração de blocos acima; é limiar heurístico digital e não audição humana absoluta. O operador pode iniciar playback da faixa ou clicar/arrastar para posicionar no mesmo tempo do eixo; não saltar automaticamente nem renormalizar por volume. Para fontes novas a medição roda após recibo principal sob guarda; anteriores permitem solicitar preparação. Playback usa eventos reais do elemento media; erro de decodificação/carregamento não é sucesso. Não deduz audibilidade pelo relógio.

### Reverificar e refazer
Reverificar: somente produtos de uma fonte cuja autorização, recibo e SHA correspondam. Mede por streaming SHA, formato, frames, taxa, níveis, pico e clipping; intervalo sinal/forma de onda, correlação de outras estimativas como proxy, residual de mistura somente se seis saídas publicadas e decodificado realmente alinhados/verificados, senão abstém. Nenhuma métrica promete identidade.
Refazer: fila persistente por fonte/pista/receita/feedback. O motor Demucs estima seis arquivos conjuntamente por modelo pinado; não reexecutar mesmo recibo para fingir mudança. Para label drums, receita real alternativa HPSS r49_hpss_percussive_proxy_v1 separa componente percussiva existente dos chunks validados, mantém sobreposição e duração; escreve candidato separado com SHA e recibos por segmento, sem substituir ou aprovar faixa anterior, sem afirmar bateria. Para outros labels, estado aguardando motor alternativo validado (não fachada de execução). A fila serial despacha pedido compatível quando recurso disponível; recurso insuficiente mantém checkpoint/pedido para retomada. O candidato pode ser ouvido somente quando a versão está comprovadamente disponível. Não propaga feedback como treino.

### Janela
O release anterior usa pywebview padrão shadow=True, que aciona margem DWM 1px apesar de frameless. Candidato explicitamente shadow=False, zera margem DWM e aplica supressão de borda não-cliente quando suportada; região superior arredondada permanece. Sem mudança de paleta/layout. Prova física normal após build/instalação coordenada, não se alega solução visual antes disso.


### Gates R49 / consolidação
- Backend integrado: 2/2 casos compostos passaram, incluindo 480 bins em PCM com silêncio inicial e tom de diagnóstico após 2 s, seis pistas de duração original, dois motivos negativos distintos + positivo, idempotência, reload, SHA/label rejeitado, reverificação real, alternativa HPSS percussiva versionada distinta, outras pistas em fila aguardando motor. Fixture de pesos SHA-256 preservado e conceitos/relações/evidência/vocal_feedback anteriores inalterados. O sinal é sintético de teste; não há afirmação de precisão em faixas reais.
- UI Edge headless: 26/26, seis WAV diagnósticos realmente reproduzidos, 14 HTTP206 e 50 eventos reais HTMLMediaElement, seek/drag testados, volume preservado e erro HTTP404 visível; fixture do backend em UI, API real validada separadamente.
- Regressão consolidada: R47 3/3, R46 4/4, R44 22/22. Smoke de fonte .38 limpo: 24 rotas legadas/visuais e contratos opcionais pinados R47–R49, recusa de POST sem token e fonte inexistente, sem áudio. Canto branco requer verificação física após build/install coordenado.
- O feedback por pista é **apenas qualidade de pré-processamento**, não altera ranking/identidade/pesos. Refazer explícito permitido, com versão separada da estimativa. Avaliação final de criação/voz clonada poderá orientar experimentos posteriores com validação e proveniência, nunca promover automaticamente.
