# ORFEU cognitivo R1.1 — candidato Windows/Flask (25/12/2026)

## Escopo
Adaptação do contrato PLAYER R4.6.1 ao domínio de revisão numérica acústica. Não produz, reconstrói ou exporta música/voz; não acessa mídia nem treina identidade. Instalação 1.0.16, dados e GEP históricos intactos. Lançador WebView2 candidato compilado, cinco rotas HTTP 200 em modo health; GUI interativa e promoção estável futuras. O lançador usa o Python/local dependencies do ORFEU candidato existente; não é instalador autônomo.

## Seis componentes e quatro fábricas
- Pulso SQLite persistente, fila explícita, restart retoma trabalho, eventos guardados.
- Rede técnica vocal R1 com pesos efetivamente carregados, 43 descritores, previsão consultiva, fora do suporte abstém, sem novo treino nesta rodada. R1 treino anterior: F1 macro 56,05→65,59%, ECE pior 0,059→0,078; estilos/NSynth negativos não promovidos.
- Grafo operacional 8 evidências verificadas, 14 relações, 15 tarefas; 8 preflights e finais, 7 atalhos, 0 duplicação. Negativas sem novos nós.
- XYZ nível, centroide, cobertura; peso de cobertura influencia ranking consultivo de mesma máscara/objetivo, busca local indexada. Não é embedding neural 3D ou evidência de ganho de ranking.
- Atalho exato key = revisão das fábricas/fontes/modelo + fonte/métricas/objetivo; uma transação de recibo durável. Regras de permissão e hashes revalidados. Alteração de fonte/medida/objetivo miss; fonte/código/peso/fábrica adulterado recusado; readback após restart.
- Composição declarativa de tarefas finitas (verificação, fatos, pulsos, revisão loudness/cobertura/espectro conforme métricas); receita inédita verificada no R1. Não é geração livre ou aprendizagem de rótulo.

Fábricas canônicas: receitas V31 conformidade/V32 grafo (d25484713caf4b005b4d3e4d54b9ff20ecefd679), fórmulas compile_expr (7d87b83fe8417f2082770b63c8e1db1666167169), regras MRE (b9b7306b2802f5c8760441afac84e99c59fd7222), metacognição evolucao (48261bcbd8f00ad4f500304e235e4c2bb2090989). Preflight metacognição→regras→fórmulas aplicáveis (skip explícito se nenhuma)→DAG receita. Execução real das rotinas nativas de fatos e pulsos; conformidade/validação final antecede grafo. Revisão combinada cb92224c35e9826e7e1dcfdd786a24fbf6295ef5f63b4c767818cc0446bcca75.

## Provas
R1: 93 verificações HTTP, 12 casos inéditos exatos em fatos/pulsos/traces, 28 jobs 15 nós 26 arestas. R1.1: 79 verificações, seis casos novos e alternância de braços; mesmos fatos/pulsos/trace. Preflight/final schema mais forte e diferença de escopo, não comparar como identidade de produto todo. Medidas p50/p95 ms mesma sessão HTTP, n6:

| braço | mediana | p95 |
|---|---:|---:|
| Native R5 review new | 872.22 | 1456.78 |
| R1.1 new (enqueue+pulse) | 124.31 | 156.29 |
| Native R5 repeat new ID | 1238.44 | 1655.69 |
| R1.1 exact repeat new ID | 56.09 | 73.81 |
| Native R5 repeat same ID | 3.16 | 16.53 |
| R1.1 repeat same ID | 16.99 | 32.53 |

Redução mediana 85,75% primeira tarefa e 95,47% repetição com novo ID; ID idêntico antigo ainda mais rápido. R1 inicial HTTP novo 99,55ms/repeat 99,94ms não ganhou; resultados negativos preservados. R1 baseline persistido sem HTTP n12 antigo novo 857,47 ms, R1 80,07 ms, antigo ID novo repetido 862,37, R1 77,57; antigo mesmo ID 1,21ms. Não extrapolar para processamento de áudio.

## Histórico
Índice privado de referências imutáveis: 2171 metadados admitidos, 505 recibos STEM de 30s x seis medidas (3030), 2155 fontes da fila integral incluindo 1650 joins históricos por SHA. Sem reprocessamento, novo treino ou ingestão indevida de rótulos. GEP original não foi modificado, não se atribui equivalência a reprodução/fidelidade. Um recibo de metadado admitido foi processado em R1.1. Dados privados, pesos, bancos e conteúdo individual não publicados.

## Uso e próxima etapa
No Windows, candidato separado e atalho de avaliação. UI abre Cognição QA, enfileira JSON tipado, roda pulso, reutiliza recibo preexistente, vê status. Teste pela aplicação nativa Flask, health do EXE; validação visual humana pendente. Antes de produção: backup/restauração e adaptação do runtime instalado, autorização. Não substituir módulos de áudio ou ativar modelos experimentais negativos. 
