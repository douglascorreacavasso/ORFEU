# ORFEU R47 analítica: motores internos (candidato)

## Escopo
Imagens fornecidas são referências visuais de conceito: os nomes Sonic Spectra Forensics, Harmonix, Acoustix, DiffInspect e valores dos mockups não foram confirmados como produtos ou medições reais. A correspondência abaixo indica software/biblioteca real que executa o método. Nenhuma nova bancada pública, instalação, treino, alteração de peso ou reconstrução de música. A única mídia criada é tom diagnóstico, não música. Arquivos locais autorizados verificados por SHA-256 e mantidos intactos. Não se estima partes ausentes de obras.

## Auditoria dos motores existentes
| Capacidade | Existente | Lacuna implementada |
|---|---|---|
| Microespectro | spectrum_layers_r36.py: mono 16 kHz, 10–80 ms, bandas, autocorrelação F0, LPC, fluxo, modulação. MOTRIZ micro_core.py faz descritores similares e comparações temporais de energia. | PSD de banda inteira da entrada (8–96 kHz), canais separados, FFT multirresolução e waterfall sem reduzir taxa. |
| Dinâmica/loudness | qualidade_sonora.py medir/processar usa FFmpeg loudnorm, LUFS integrados, LRA, true peak; RMS incremental existe. | Série temporal por canal, crest, alerta de amostras em limite, variação p95–p05 ativa e correlação estéreo. Não recalcula LUFS. |
| Harmônicos | R36 e MOTRIZ usam F0 estimado e proxy harmônico-ruído, não provam THD. | THD e THD+N restritos a tom de calibração estacionário declarado. |
| Comparação | channel_residual_r38.py usa DTW de energia por bandas de fala, não sample-exact; MOTRIZ comparador-audio, voice_quality_core.py e micro_core.py comparam timbre/prosódia. | A/B da mesma fonte com atraso inteiro, polaridade, ganho explícito, null e PSD/spectrograma residual sem produzir áudio. |
| Acústica | Busca RT60, C80, D50, decay não identificou implementação dedicada nos Python R46. | Curva de Schroeder broadband, EDT, T20, T30, D50, C80 apenas resposta ao impulso adequada. |

## Cinco motores e implementação real
### 1. R47.NATIVE_PSD_WATERFALL
Entrada PCM autorizada ≤30 s, 1–2 canais, 8–96 kHz. SciPy fft.rfft, Hann periódica, N=512, 2048, 8192 padrão; 256–16384 permitidos. H=N/4. Para canal c e deslocamento j, X[k,j,c] = Σ x[j+n,c] w[n] exp(-i2πkn/N). PSD unilateral P=|X|²/(Fs Σw²), vezes dois nas frequências interiores; DC e Nyquist não dobrados. Unidades fs²/Hz, Δf=Fs/N, janela=N/Fs; ΣP Δf estima potência ponderada pela janela. Waterfall é matriz temporal/frequencial sem síntese. Limita quantidade de quadros amostrando, com stride e contagem original registrados. Não é interpolação nem recuperação de informação.
- [SciPy ShortTimeFFT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.ShortTimeFFT.html), [SciPy Signal Processing/STFT](https://docs.scipy.org/doc/scipy/tutorial/signal.html). Código NumPy/SciPy real.
- Teste 12,5 kHz a 48 kHz: pico e fechamento de potência em 3 resoluções. Comparativo executado no módulo R36 real: taxa 16 kHz/Nyquist 8 kHz; componente fora do escopo de voz, não defeito do R36.

### 2. R47.TEMPORAL_DYNAMICS_STEREO
RMS=sqrt(Σx²/N), peak=max|x|, RMS_dBFS=20log10(RMS), sample_peak_dBFS=20log10(peak), crest=20log10(peak/RMS). p95–p05 de RMS_dBFS em quadros ativos (>−80 dBFS) é descritor local, não LRA. Fração |x|≥1 é alerta de escala digital, não prova clipping analógico. Correlação estéreo é covariância normalizada após remover médias; silêncio/variância nula devolvem nulo.
- Reutilizar qualidade_sonora.medir para LUFS, true peak, LRA: [FFmpeg loudnorm e ebur128](https://ffmpeg.org/ffmpeg-filters.html), [EBU R128](https://tech.ebu.ch/publications/r128/), [ITU-R BS.1770 revisões](https://www.itu.int/rec/R-REC-BS.1770/en).
- EBU R128 usa −23 LUFS para difusão; o programa tem perfil −16 para outro uso. Não alegar conformidade R128 com −16 nem equivalência RMS/LUFS. Certificar medidor conforme revisão ITU exige sinais oficiais; não realizado.

### 3. R47.CALIBRATED_HARMONICS
Somente mono identificado como tom de calibração estacionário, 0,3–3 s, f0 esperado (40–3000 Hz). Recusa silêncio, clipping, harmônicos acima de Nyquist, instabilidade ou dominância insuficiente. FFT localiza pico e busca escalar refina f0 em ±3% do esperado. Mínimos quadrados simultâneos seno/cosseno por harmônico, amplitude Ak=sqrt(ak²+bk²). THD=100 sqrt(Σ_{k=2..H} Ak²)/A1. THD+N na convenção empregada =100 RMS(y−fundamental ajustada)/(A1/sqrt(2)). Declara H, banda digital total, referência fundamental, residual, limites. Não certifica instrumento e não confunde harmônicos musicais com distorção.
- [Analog Devices, ADC/DAC THD](https://www.analog.com/en/resources/technical-articles/types-of-adcs-and-dacs.html), [Analog Devices, amplifier distortion/THD+N](https://www.analog.com/en/resources/analog-dialogue/articles/confused-about-amplifier-distortion-specs.html). Código SciPy/NumPy, nenhum equipamento físico.
- Tom 440 Hz, segundo harmônico 5%, terceiro 3%, THD conhecida 5,83095%; prova avalia erro. Ruído, música/fala declarada e faixa impossível abstêm.

### 4. R47.ALIGNED_NULL_RESIDUAL
Dois arquivos autorizados explicitamente da mesma fonte, mesma taxa/canais. Sem reamostragem implícita. Rxy[l]=Σ y[n+l]x[n] (FFT); atraso inteiro ±100 ms (máx.250), sobreposição ≥80%, |correlação|≥0,85, recusa picos ambíguos. r_raw=x_alinhado−y_alinhado; RMS residual/RMS referência em dB. Ganho diagnóstico g=Σxy/Σy², r_gain=x−gy. Mantém polaridade e nível originais, ganho só em métrica separada; corte/atraso/amostras descartadas registrados. Welch residual e waterfall residual PSD. Não revela causa única, codec, identidade ou voz idêntica. Não produz áudio residual. Sem suporte fracionário/drift.
- [SciPy correlate](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlate.html), [correlation_lags](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlation_lags.html), [SciPy signal](https://docs.scipy.org/doc/scipy/reference/signal.html).
- Igualdade digital (dB nulo + flag), atraso 37 amostras e ganho −0,8, recusa ruído alheio/sinal periódico ambíguo.

### 5. R47.ROOM_IR_BROADBAND
Só resposta ao impulso medida/deconvoluída rotulada com chegada direta conhecida (ou diagnóstico). E(t)=Σ_{n≥t}h[n]²; Schroeder dB=10log10(E(t)/E(0)). EDT regressão 0..−10 dB, T20 −5..−25, T30 −5..−35; tempo extrapolado −60/slope dB/s. R²≥0,97, intervalo suficiente e longe do fim; cauda <−45 dB potência média da região inicial e contribuição caudal ≤0,001. Se T20 inválido, abstém; EDT/T30 podem ser nulos. C80=10log10(E_0..80ms/E_80ms..end); D50=100 E_0..50ms/E_total. Broadband, sem bandas de oitava ou calibração SPL, não certificada ISO, sem identificar sala de música.
- Software real referência: [Room EQ Wizard RT60 Graph](https://www.roomeqwizard.com/help/help/html/graph_rt60.html), algoritmo implementado localmente em SciPy/NumPy; REW não instalado.
- Fixture exponencial com RT60=0,55 s analítico, não sala física; ruído/clipping/arquivo comum recusados.

## Integração técnica interna (contrato pronto; ainda não implantada)
1. Preservar R46 e pipeline R16/R46: chunks decodificados/verificados antes de inferência. Não impedir fila se extensão abstiver, nem repetir chunk recebido. Não tratar derivado como fonte nova para treino.
2. Depois de validação, copiar somente dsp_analytics_r47.py para programa/ e chamar segment_receipt(path, chunk_sha, parent_sha256=source_sha, segment_index=i, start_sample=declared_frame, authorized=True) após prova do chunk/vínculo pai pelo backend. O método verifica hash do chunk e formato do vínculo; o minerador garante o pai. Se decodificação converter taxa, taxa registrada refere-se ao chunk decodificado, não arquivo original; para espectro da taxa de origem usar decodificação nativa em chunks. Não atribuir frequências descartadas.
3. Recibo SHA-256 de JSON canônico ordenado, hash/shape PSD, bandas, RMS/crest, correlação, taxa, parent_sha, índice/offset. Guardar em observações técnicas, idempotência por versão+parent_sha+chunk_sha+parâmetros, verificar leitura. Não criar automaticamente entidade de voz/instrumento. Flags training_performed=False, promotion_allowed=False.
4. Etapa auxiliar uma por vez; verificar ≥9 GiB livres e CPU <55% antes de cada chunk, progresso no monitor existente; aguardando recurso ≠ falha. Pausar/retomar via R46 e recibos independentes. Evitar execução pesada simultânea de Demucs. 30 s e teto de células PSD; falha do auxiliar não invalida Demucs/VAD prévios. Gráficos locais sob demanda, sem exportar mídia privada. Não substituir autorização/controles anteriores.
5. A/B somente variantes explícitas da mesma origem, compare_files rejeita sem same_source; THD somente calibração_file (função calibration_file); IR somente impulse_file. Não rodar THD/IR como rotina em todo áudio. Voz segue R36/R38 e MOTRIZ. Loudness usa motor integrado.
6. Catálogo MOTRIZ: registrar código genérico e hashes de provas antes de alterar banco real, sem mídia privada. Observações não são aprendizado neural; promoção exige teste A/B e controle independente.

## Execução e evidência
Executar no pacote fonte, com outputs de diagnóstico isolados. Um núcleo; BLAS/OMP limitados; guarda CPU/RAM. Comando python -B scripts/qa_r47_analytics.py. PROOF-R47-ANALYTICS.json contém testes, SHA código/teste/fixture, versões. FIRST/SECOND preservam resultados anteriores. Teste final usa módulo R36 real; demais independentes. Sem arquivos do usuário. Não equivale a homologação da versão instalada ou precisão universal.
