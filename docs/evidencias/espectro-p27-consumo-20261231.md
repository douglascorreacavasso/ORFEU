# ESPECTRO P27 — evidência de consumo ORFEU agregado, somente numérico

Reutilização byte a byte de programa/hybrid_spectral.py blob 9ddd544ae25683a10cf291f5294f65b37eeca5cd com dados matemáticos sintéticos mono normalizados; função analyze(samples,sr,points,bins), PSD Welch Hann agregado e pico de referência. Não foram usados sons protegidos, fala, música, captura, dispositivos, transformação ou geração de áudio. Módulos R36/R48 não usados.

No oráculo seno matemático 440 Hz, 8000 Hz amostral, 800 pontos, ORFEU retornou pico 440 Hz e resolução 10 Hz. O consumidor usa sua própria janela parametrizada para FFT/periodograma/Welch, mantendo referência ORFEU identificada separadamente; não pressupõe igualdade quando segmentação/janela diferem.
Campanha consumidor: 30/30 unitários, 9/9 GUI oculto, 36 casos de seno pico exato, 50 seeds × dois estimadores de ruído branco; erro Parseval máximo 1,11e−15. Desvio PSD no bin 1000 Hz periodograma 0,00025586 versus Welch 0,00009133, resolução 2,5 Hz versus 10 Hz respectivamente. Redução observada de variabilidade não generaliza; zero-padding não aumenta resolução nominal.
Aprendizado: PSD é unidade²/Hz, espectro potência unidade², banda comum e normalização devem ser explícitas. Amostras não provam ausência de aliasing; parâmetros sintéticos ≥Nyquist recusados. Não há interpretação física, pessoas, monitoramento ou hardware. 

Manifesto consumidor 7788f3b4637bbb805152cf79c27984f6f8393955c733c43394db1f5fec5fe243. Somente evidência sanitizada sem publicar novo programa, ativos, perfis ou dados.
