# ORFEU – R47 extração, restauração, medição e aprendizado (candidato isolado)

## Situação
As três pranchas são especificações visuais de conceitos. “Nexus Stems”, “Synapse MIDI”, “Aura Forensics”, “Kinetic Batch” e “Sonic Spectra Forensics” não foram verificados como produtos reais; não são dependências. Os motores realmente existentes e os candidatos locais são listados abaixo. Os nomes das telas não são prova de resultado nem promessa de que a técnica recupera informação ausente.

**Sem UI adicional:** funções internas, ligadas à fila R46 por recibo por trecho. Sem treinamento neural, sem inferir identidade, sexo, emoções internas ou fontes musicais verdadeiras; sem baixar ou reconstruir obra protegida ausente. Análise e edição somente de material local fornecido/autorizado. Novas transformações são não destrutivas, mantêm o original e são candidatas até validação independente.

## Auditoria do R46
- Separação: programa/separation_worker_src/hybrid_separation.py já carrega Demucs htdemucs_6s offline, checkpoint SHA pinado, 6 estimativas, CPU, janela ≤5s, overlap interno, WAV float, RMS e erro de soma. Demucs oficial classifica o modelo de seis fontes como experimental, com ressalva especial no piano. O programa não pode transformar a estimativa em instrumento confirmado pelo nome.
- VAD: o mesmo arquivo usa modelo Silero fornecido por faster-whisper, pinado, 16 kHz mono, limiar .5 e intervalos temporais. VAD detecta fala provável, não quem fala nem canto.
- Agrupamento: diarizacao.py já usa MFCC 1..19, deltas, estimativa F0 e aglomeração; isso não equivale a diarização neural robusta nem identificação de pessoas. A escala depende de dados locais; ausência ou baixa silhueta exigem cautela.
- Microespectro: spectrum_layers_r36.py já calcula janelas de 10/20/40/80 ms e hops 2/5/10/20 ms, RMS, centróide, flatness, fluxo, F0 via autocorrelação, formantes LPC e HNR proxy. O módulo aplica transformação bounded de fala autorizada. MOTRIZ R4 contém microcontornos e recomendação. R47 não substitui o módulo por uma cópia.
- R32 audio_bank_descriptors_r32.py já mede energia, bandas, periodicidade e centróide de Welch, mas usa downmix mono. Plena antífase cancela o sinal no downmix; essa lacuna foi demonstrada.
- R38 channel_residual_r38.py compara espectro de fala alinhado por DTW, sem identificação de filtro ou promoção. A análise A/B/null de amostras fica na outra frente R47.
- MIDI: midi_orfeu.py já contém pYIN monofônico, detector espectral de picos polifônico heurístico e escrita SMF tipo 0, limitado a transcrição/edição local autorizada. Verificado com um único tom de calibração não musical; não houve exportação, música nem reprodução protegida. Não copiar algoritmo.
- Limpeza: motor_limpa.py possui filtros FFmpeg afftdn, adeclick/adeclip, notch, e suposta redução aproximada de ambiente (denoise+highpass+compressor, não uma inversão acústica). DeepFilterNet opcional depende da instalação. R47 acrescenta operação condicionada a IR medido e seleção explícita de ruído, não uma nova alegação de dereverb cego.
- MOTRIZ-AUDIO-R1: separador, comparador e clone-fala, integração Demucs e provas locais; MOTRIZ-QUALIDADE-VOZ-R3: perfil F0, timbre, DTW e gate; MOTRIZ-MICROESPECTRO-R4: microespectro e energia/contornos. Não duplicar catálogos ou promover novamente.
- R46 mining_pipeline_r15.py e mining_resume_r46.py são reais, incluem recuperação de chunks por hash e validação de recibos. mining_duration_r16.py usa PCM float 44,1 kHz estéreo; janela 198450 amostras (4,5s), overlap 11025 (0,25s), stride 187425. Não editar esses arquivos neste candidato.

## Novas funções implementadas em extraction_r47.py
Contrato comum: PCM finito de 8–96 kHz, 1–2 canais, trecho de 0,1–30 s. DSP NumPy/SciPy/soundfile, não modelo neural. Entrada de arquivo exige raiz local, confirmação explícita, SHA-256, duração e formato validado. Os motores não modificam o arquivo-fonte; as funções de edição retornam arrays e metadados, não sobrescrevem arquivos. Um worker deve chamar guard() e dedicar um núcleo; CPU <55%, RAM disponível ≥9 GiB, pausa/retry controlado. Em lote, cada item tem recibo ou abstém; espera por recurso é retriável, não resultado concluído.

### A. HPSS e residual
1. STFT janela Hann, N=1024, hop=N/4: X(k,t) = FFT{x(n)w(n−tH)}.
2. A = raiz da média entre canais de |X|². H = mediana ao longo do tempo, P = mediana ao longo da frequência. Kernel 9/17/31, margem m de 1 a 4.
3. Máscaras Wiener-like M_H=H²/(H²+m²P²+eps), M_P=P²/(P²+m²H²+eps). São idênticas nos canais, mantêm a imagem estéreo.
4. Estimativas h=ISTFT(M_H X), p=ISTFT(M_P X), r=x−h−p. r é componente não atribuído e existente no sinal, não uma pista inventada. A soma é identidade por construção, não prova de separação de fontes. HPSS separa padrões aproximadamente horizontais/verticais, não “voz”, “instrumento”, artista nem identidade.
5. Saídas somente em memória, para editar a fonte autorizada; se futuramente salvas em arquivos, usar WAV float, hashes, durações e pasta nova.

### B. Fiscalização de separação
- Alinhamento obrigatório: taxa, canais e frames exatamente iguais. Audit fornece RMS de cada estimativa, RMS de x−sum(s_i), residual relativo em dB = 20 log10(RMS(r)/RMS(x)); sinal inativo explicitado.
- Correlação entre estimativas centradas, C_ij=<s_i−mean(s_i),s_j−mean(s_j)>/(||s_i−mean(s_i)||·||s_j−mean(s_j)||): proxy de sobreposição; não prova vazamento nem qualidade, porque fontes podem correlacionar-se.
- SI-SDR só quando o operador fornece referência limpa/alinhada separada para cada saída. Alvo a=<s_hat,s>/<s,s>*s, SI-SDR=10log10(||a||²/||s_hat−a||²). Alvo/projeção nula abstém. Não computar suposta “precisão” sem ground truth.
- audit_segment_files(...) é a entrada interna proposta para R46: verifica SHA da entrada do trecho e de cada WAV estimado, confere alinhamento, extrai descritores, verifica novamente tudo, emite recibo independente. O chamador continua responsável pela assinatura do recibo R46/Demucs, origem/autorização e pelos caminhos dentro das duas raízes. Não aceita ajuste silencioso de alinhamento.

### C. Vetorização em lote e aprendizado
Para cada canal (nunca downmix sem registro), janelas @≈40ms potência de dois, hop 1/4, espectro P=|FFT(w*x)|². Ativa quando RMS≥1e−4 e energia > epsilon.
- MFCC: 40 filtros triangulares em escala HTK mel=2595log10(1+f/700); 10log10 energia dos filtros e DCT II ortonormal, 13 coeficientes. Média/desvio por canal. Implementação própria com convenção registrada, não afirma equivalência numérica à configuração default librosa.
- Energia e descritores: RMS, centróide=sum(f_i P_i)/sum(P_i); rolloff85=min frequência acumulando ≥85% energia; flatness=média geométrica(P)/média aritmética(P); ZCR=fração de mudanças de sinal; positive flux=||max(0,sqrt(p_t)−sqrt(p_(t−1)))||₂ para espectros normalizados.
- Chroma: distribuição média de energia por classe de altura frequência≥40Hz, sem sequência/timing. Não extrai melodia ou compasso para reconstruir. Não afirma identificação ou tonalidade.
- Para escala e busca no grafo: padronizar vetores usando ajuste somente no conjunto de treino autorizado; registrar média/desvio e versão do esquema; separar abstenção de vetores vazios; validação em holdout. Esta etapa não foi executada nem promove pesos. Apenas agregados; não duplicar registros R32 nem transformar parâmetros acústicos em autorização/identidade.
- batch() serial, limite 64 local; cada recibo liga SHA, duração/frames/amostragem/canais, função e hash de código. Silêncio abstém honestamente mesmo quando recibo é válido; esquema adulterado ou SHA errado não vira sucesso.
- commit_receipt() escreve JSON canônico em pasta de saída autorizada, com nome hash; usa criação exclusiva, prova conteúdo idêntico em reuso, recusa parcial/adulteração. O chamador deve manter checkpoints explícitos por segmento; em falha, não transformar em promoção.

### D. Acústica da fala
- Apenas com declaração de escopo de fala. Reamostra 16kHz e seleciona canal com maior RMS. Janela de 80ms/hop20ms; autocorrelação normalizada pela energia nas amostras sobrepostas. Busca lags 70–650 Hz e primeiro pico próximo do dominante (>=.65, >=94% do máximo); refino parabólico. F0=Fs/lag. Exige ≥3 frames periódicos e ≥35% dos ativos.
- HNR proxy=10log10(r/(1−r)) onde r é periodicidade estimada; saturação numérica 60dB. Não calibrado contra Praat e não mede doença, identidade ou gênero.
- LPC: preênfase x[n]−.97*x[n−1], Hamming, Toeplitz/Yule-Walker ordens 14 e 18; raízes internas ao círculo unitário. f=(arg raiz)*Fs/(2π), largura=−Fs/π*ln|raiz|. Só candidatos entre 180 e 4900Hz / largura 20–500Hz, concordância entre ordens max(60Hz,8% da frequência). >40% dos frames periódicos, mínimo 3, para mediana de candidatos; caso contrário abstenção. Não confundir polo LPC com ressonância confirmada de humano.
- Não há detecção de emoções internas, idade, sexo, identidade de pessoa, cluster sem prova. Usar VAD pinado do R46 como sinal de atividade, não prova de voz. Revisão humana de fala necessária antes de perfil; sem rótulos automáticos.

### E. Reparo e isolamento do ruído
Denoise: operador precisa marcar trecho somente ruído (0,25–4s). Estimar PSD por mediana de |N|²/ln2, aplicar ganho sqrt(max(g_min², 1−P_noise/P_signal)), g_min=.03–.5; mediana tempo/frequência; ISTFT. Saídas y e x−y, métrica RMS no trecho selecionado. O algoritmo não consegue garantir que o trecho fornecido seja ruído verdadeiro: selecionar errado remove conteúdo, não promover sem A/B.
Dehum: escolher explicitamente 50 ou 60Hz, 1–5 harmônicos, Q 20–80; filtros notch IIR bidirecionais. Pode atenuar componente útil na mesma frequência; não usar em todas as faixas automaticamente. Saída diferença preservada.
Declick: duas derivadas consecutivas grandes com sinal invertido, limiar robusto 1,4826·MAD da derivada; vizinhos compatíveis; interpola um único ponto. Abstenção caso >0,2% amostras marcadas, evita “restaurar” transientes densos. Não é de-clip ou repair de lacuna.
Dereverb **somente IR medido**: h fornecido com onset em amostra0 e comprimento ≤2s, canais compatíveis. Inversa regularizada W=H*/(|H|²+lambda max|H|²), cap ganho 6–24dB, y=IFFT(X·W), mesma duração; medir reconvolução y*h−x. Se IR desconhecido, mal alinhado, nulo ou inversa instável, abster; nunca inferir sala a partir de qualquer música nem recuperar informação perdida. Não é WPE, não é dereverb cego.

### F. Áudio→MIDI e alternativas
R46 já oferece pYIN e pico polifônico. Não alterar código nem gerar MIDI/música no R47. No diagnóstico, apenas o detector existente em um tom único estacionário foi executado. Spotify Basic Pitch é alternativa neural instrument-agnostic polifônica documentada, ainda não instalada/testada; não substituir detector atual sem licença, versão/model hash, benchmark autorizado e avaliação de erro de início/fim, precision/recall por evento em sinais de calibração. Transcrição somente de material local fornecido/autorizado, nunca reconstruir trabalho protegido ausente. Open-Unmix é alternativa para estimativas de fontes presentes, sem execução neste candidato. Modelos externos só após aceite/licença e recursos, nenhuma mídia ou pesos baixados.

## Fluxo interno proposto (a integrar, não ativo)
1. R46 mantém originais e fonte SHA, decode integral 44.1k/2ch. Processa chunks de 4,5s com overlap/coverage comprovados.
2. Silero VAD e Demucs pinados existentes; validação de recibo R46 (SHA, shape, source). R47 sidecar audit_segment_files por trecho verificado, produz residual e agregado por stem. Não recomeçar trabalho válido, não bloquear R46 em falha de sidecar; registrar abstenção separada e agendar retry.
3. Para evitar contagem duplicada nos overlaps, calcular contagem global somente em região exclusiva pelo start/stride da grade validada; o resto é contexto de análise. Para demonstração 4,5s outputs mesmos frames e taxa; verificação precisa em integração nativa futura.
4. Agregados por stems são hipóteses, não identidade confirmada. HPSS, filtros de ruído e IR são ferramentas separadas opcionais, não inseridas silenciosamente no acervo aprovado.
5. Validar schema, hashes, repetibilidade, cobertura, qualidade por holdout e revisão humana. Persistir evidências no grafo com nós origem/segmento/processamento/recebido, não alterar aprovação ou treinar modelo sem autorização.
6. Não interromper trabalho atual/retomada R46. Gate externo: cópia de workspace e fixture independente, integração na API/worker real e smoke; teste em fonte autorizada sem misturar com fixture, relatório dos recusados e dos resultados reais.

## Prova de execução (13/13)
Arquivo PROOF-R47-EXTRACTION.json. Primeira falha registrada FIRST-QA-9-10.json: estalo 3 não detectado. Corrigido detector de derivadas, terceira rodada adicionou LPC, IR e sidecar, última 13/13. Os sinais são estacionário de calibração 337Hz, ruído aleatório, pulsos/transientes artificiais, ressonador matemático conhecido e resposta de impulso sintética. Não são trechos de música ou fala.
- HPSS: erro relativo da componente persistente 23,58% (mistura) →3,16% (estimativa); resíduo de partição RMS≈2,2e−18. Não avaliação musical.
- SI-SDR da referência ideal positiva, correlação 1 na duplicata artificial e alinhamento recusado.
- F0 calculado 337,0005Hz no tom; silêncio e ruído abstêm. Ressonador conhecido 600/1600/2700Hz →655,13/1588,59/2720,26Hz; maior desvio 55,13Hz, F0 160,0003Hz. Preserva caráter estimado.
- Denoise +6,70dB no erro vs sinal diagnóstico limpo; dehum +41,01dB; declick +55,88dB e 3/3 cliques; inversão IR conhecida +38,22dB e alinhamento errado recusado. Ganhos de sinal de teste, não promessa em músicas.
- Antífase: R32 downmix −200dBFS; R47 RMS dos canais 0,127. Cadência de frames declarada. Centroide 337Hz, flatness tom 1,59e−11, ruído 0,562.
- Recibos SHA válidos, arquivo fonte mantido, silêncio/arquivo SHA incorreto abstêm. Sidecar mistura e 2 stems sintéticos RMS residual ≈1,21e−9; reuso existente e recibo adulterado recusado.
- 10 contratos inválidos recusados; detector MIDI legado único tom reconhecido, sem exportação.
- Nenhum dado privado, sem atualização instalada, sem publicação, sem teste em voz/música humana, sem alteração dos pesos.

## Referências primárias verificadas
- [Demucs oficial](https://github.com/facebookresearch/demucs) – implementação já presente; documentação ressalva 6 fontes experimental e manutenção.
- [Open-Unmix oficial](https://github.com/sigsep/open-unmix-pytorch) – alternativa documentada, não instalada.
- [Silero VAD oficial](https://github.com/snakers4/silero-vad) – VAD; R46 pinado via faster-whisper.
- [pyannote.audio oficial](https://github.com/pyannote/pyannote-audio) – opção de diarização neural com modelos/condições de acesso; não instalado.
- [librosa HPSS](https://librosa.org/doc/main/api/generated/librosa.decompose.hpss.html) – median-filter HPSS, margens e residual; implementação R47 própria SciPy, sem alegar equivalência.
- [librosa feature extraction](https://librosa.org/doc/latest/feature.html) – definições de MFCC, RMS, spectral centroid, rolloff, flatness, chroma e ZCR.
- [SciPy STFT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.stft.html), [ISTFT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.istft.html), [NOLA](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.check_NOLA.html) – análise/inversão com cobertura/overlap; STFT legado SciPy presente, não confundir magnitude mascarada com spectrograma fisicamente exato.
- [Praat Formant Burg](https://praat.org/manual/Sound__To_Formant__burg____.html), [Harmonicity AC](https://praat.org/manual/Sound__To_Harmonicity__ac____.html) – referência independente; R47 usa Toeplitz, autocorrelação normalizada e consenso, não Burg certificado.
- [Spotify Basic Pitch](https://github.com/spotify/basic-pitch) – alternativa AMT neural leve; nenhuma instalação, não avaliou inferência polifônica real.
- [FFmpeg filtros oficiais](https://ffmpeg.org/ffmpeg-filters.html) – referencial para afftdn/adeclick/equalizer presentes.
