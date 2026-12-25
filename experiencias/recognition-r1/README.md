# ORFEU — reconhecimento R1 (candidato, não instalado)

## Escopo

Aprendizado supervisionado de 43 descritores acústicos agregados: técnicas vocais (não identidade pessoal), estilos gerais, famílias instrumentais e articulações. Não é um gerador nem um clonador: nenhum áudio, transcrição, série de notas ou stem foi exportado. Pesos de produção, grafo histórico e instalação preservados.

## Resultados

| Tarefa | Exemplos únicos | Grupos treino/dev/teste | F1 macro protótipo → MLP | Acurácia protótipo → MLP | Critérios |
|---|---:|---|---|---|---|
| Técnica vocal | 1.739 | 12/4/4 cantores | 56,05% → 65,59% | 55,40% → 65,34% | 4/4, candidato |
| Estilo geral | 1.872 | 338/107/107 artistas | 22,65% → 23,91% | 28,90% → 30,69% | 3/4, reprovado |
| Família instrumental | 274 | 28/9/9 instrumentos | 42,43% → 34,73% | 40,74% → 37,04% | 0/4, reprovado |
| Articulação | 280 | 7/4/4 instrumentos | 61,87% → 68,73% | 61,54% → 69,23% | 3/4, reprovado |

Critérios fixados antes da avaliação: ganho F1 macro ≥3 pontos percentuais, acurácia balanceada não inferior, NLL não inferior e queda de recall por classe ≤15 pontos. A técnica vocal melhorou NLL 1,377→1,097, mas ECE 0,059→0,078 piorou: exige revisão. Articulação teve NLL 0,830→0,887 e ECE 0,095→0,131: não promover apesar da melhora de F1.

## Método e limites

Baseline de protótipos K-means nativo, MLPs pequenas, divisão disjunta por grupo e deduplicação exata. Normalização somente no treino; escolha e temperatura somente em dev; holdout congelado; pesos JSON lidos de volta para inferência. VocalSet e Jamendo usam caches de descritores preexistentes. NSynth e VSCO usam 556 observações numéricas novas de notas isoladas licenciadas, sem persistir áudio. A divisão nominal NSynth apresentava grupos de instrumento sobrepostos: a avaliação nova separa grupos reais. Classes com poucos grupos ficam fora da avaliação principal, sem apagar o material. Os registros de seis RMS por música são outro contrato e não fornecem rótulos de identidade, timbre ou gênero.

## Integração e condição

Backend ORFEU nativo em cópia isolada; endpoint de 43 medidas permite seleção explícita de MLP candidata ou protótipo nativo, revisão obrigatória, abstenção fora do suporte. Dois reinícios reais, 12 inferências, 10 negativas e dois status com respostas consistentes. Negativas de inicialização (colisão de nome e bind loopback) preservadas. Rotas de geração e locução bloqueadas nessa bancada.

Apenas a técnica vocal é candidata a avaliação posterior. Antes de promoção: confirmar contrato/biblioteca GEP original, backup e restauração, formato versionado, repetir avaliação e validar interface, obter aval; manter fallback ao modelo anterior. Não há ativação de produção. Pesos, vetores, arquivos fonte e recibos privados não estão publicados. O índice R3 é outro experimento e não foi aplicado.
