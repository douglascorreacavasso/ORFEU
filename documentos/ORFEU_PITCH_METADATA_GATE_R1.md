# ORFEU — Validação de evidências vocais R1 (candidata)
Base reproduzível: b4b318ec52a18100f9b18bd5f0183e683a490ee9; ramo histórico `rip/orfeu-r6` aponta `e7d0c603ed9f9431f060fba689c3f13317c96043`, o mesmo hash de main. O pacote R6 histórico de 80 testes não foi identificado nessa revisão ou no inventário dos trabalhos anteriores no servidor. Não é uma homologação R6 integral.

## Lacuna comprovada
Em `programa/medir_vozes_e_faixas.py`, `pitch_compare` considerava todo f0 finito (inclusive zero, negativo e valores fora da faixa declarada do medidor YIN 65–1000 Hz), produzindo cobertura falsa e logaritmos/cálculos inválidos. `pitch_timeline` tinha outro filtro, tornando os dois relatórios inconsistentes. Janelas zero/negativas eram convertidas silenciosamente a um frame; infinita causava OverflowError; matrizes eram aceitas por broadcasting. A comparação deve abster-se de evidência inválida, não inventá-la.

## Candidata e prova
A função comum `_validated_pitch_metadata` aplica a faixa declarada pelo estimador existente e uniformiza compare/timeline. Entradas não unidimensionais e janelas não positivas/não finitas são explicitamente rejeitadas. Frames inválidos não contam como voz nem como quadro comparável, sem preenchimento/realinhamento. Comprimentos diferentes mantêm lacunas e cobertura tem denominador calculado sobre as válidas em cada sequência, incluindo caudas. Faixa de medição não é limitação de pesquisa: pode-se desenvolver outro estimador com faixa explícita e validar em candidato separado. Nenhum ajuste de dados ou bloqueio de exploração. A assinatura e contrato retornado permanecem inalterados; só muda a decisão de evidência. O módulo de separação, áudio, motor, interfaces, biblioteca e grafo não foram acionados ou alterados.

Python/NumPy 2.3.5, execução no servidor isolado, exclusivamente vetores numéricos abstratos sem decodificação, música, geração, play, treino ou mídia:
- Baseline: 4/8 métodos aprovados, quatro métodos falham (3 failures, 3 errors em subtestes).
- Candidata: 8/8 aprovados; casos de zero, negativos, infinito, extremo, lacunas, caudas, janelas inválidas, matriz, poucas observações e limites finitos.
- Independente: os quatro testes de calibração descritiva da mesma base b4b318ec foram reexecutados 4/4 (não alterados).
- SHA256 arquivo código: `b65bc0311bdc7c17a35d14c3857f94c3471c1d06546e1af68870f6ea018da4b5`; teste `afca95cb5c53dd4dfb99cbb2d321094db0d0e720c219aa5bd324a1e147e082dd`.
Reprodução: `cd programa && python -B -m unittest -v test_pitch_metadata_gate`. Teste não chama separador, estimador de áudio, interface nem motor de voz. Não certifica classificação, isolamento vocal em misturas, transcrição, identidade ou qualidade de voz real.
