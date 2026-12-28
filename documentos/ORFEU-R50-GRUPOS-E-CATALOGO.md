# ORFEU R50 — catálogo por créditos, bandas e referências vocais

**Candidato 1.0.39**. Acrescenta organização no catálogo, sem transformar original, estimativa ou sugestão em resultado aprovado.

## Funcionamento

- Catálogo Todos/Faixas: fontes com SHA técnico verificável são agrupadas por SHA, preservando todos os URLs legítimos do mesmo conteúdo. Originais ainda sem índice técnico permanecem visíveis separadamente. Página de até 50 entradas, busca, filtros Todas, Mesmo artista, Validação pendente e Mesma voz (referência manual).
- Cada fonte exibe estado real da fila de mineração e suas pistas produzidas; estado de revisão deriva exclusivamente dos resultados de fluxo do catálogo, não da associação R50. Uma faixa extraída mas ainda não revisada continua pendente. Não há criação, clonagem, promoção automática ou alteração dos pesos.
- Sugestão de crédito: metadados explícitos de artista/banda ou padrão textual `Artista - Título` no nome original. O grupo informado na importação permanece entidade genérica, não artista. Normalização Unicode e comparação sem distinção de caixa geram chave de entidade estável, sem pressupor identidade humana.
- A base mantém artista, banda, participação, grupo genérico e referência vocal separadamente. Relação N:M por fonte e papel informado. Referência vocal manual exige SHA local autorizado; "outra banda contém a mesma voz" associa explicitamente o mesmo perfil em outra fonte e em crédito de banda distinto, sem transferir artistas ou confirmar identificação biométrica.
- Múltiplos vínculos vocais confirmados manualmente são exibidos como tais, não como sobreposição acústica comprovada. Sem modelo de identificação vocal habilitado, o estado é **abstenção**, sem probabilidade inventada, sem inferência de gênero/sotaque, sem afirmar identidade.
- Associação, confirmação individual ou lote de até 20 IDs, negação, exclusão de vínculo e reabertura. A exclusão mantém o original disponível em Todas. Modais internos de confirmação, motivo registrado. Nenhum comando de criação, clonagem, revisão de produto ou treinamento é chamado.

## Dados e segurança

Novo banco independente `dados_aprendizado/artist_grouping_r50.sqlite3` com versão R50. Tabela append-only `grouping_event`: link_id, source SHA, entity id, estado, prev_event, JSON de proveniência, timestamp, ator local explícito. ID SHA-256 de link e evento canônico, transações SQLite e índice por fonte/link. Repetir confirmação vigente é idempotente. Reabertura preserva histórico anterior. Não há UPDATE/DELETE de dados do catálogo legado. GET calcula sugestões por metadata e inicializa apenas a nova base; nenhuma leitura de PCM. POST exige localhost, origem, CSRF, `confirmed: true`, fonte registrada e verificação SHA do arquivo local autorizado. Lote é atômico. Um link de outra fonte é recusado. Identidade sempre não certificada, pesos treinados falso, ranking automático falso.

- GET `/api/r50/artist-groups/status`: fontes, grupos, vínculos, referências autorizadas, estado da mineração, pistas/estado, originais não indexados.
- POST `/api/r50/artist-groups/command`: ações review, manual_credit, manual_voice, same_voice_other_band. Nenhum caminho externo arbitrário.
- Capa R51: interface consulta capa já existente/validada de fonte; botão explícito de procurar capa embutida usa endpoint R51 e token do catálogo. A capa não indica identidade. Não presume existir nem inventa miniatura. A integração de motor e modais legados R51 tem gate separado.

## Migração e reversão

Abertura cria somente nova estrutura aditiva independente. Backup da instalação e do acervo deve ser verificado antes de instalar .39; teste migração preservando todos os registros SQLite anteriores, SHA de fontes, resultados e recibos. Reversão não restaura automaticamente dados sobre versões novas: manter banco R50 e preservar evento, usar versão anterior somente após backup. Nenhuma associação preliminar interfere no aprendizado; eventual avaliação final é outra operação, não implementada como treino neste candidato.

## Ícone

B5 aprovado pelo usuário, master PNG exato, frames aprovados 16/32/48/256 incorporados byte a byte no ICO e verificados pixel a pixel; 24/64/128 redimensionados deterministicamente do master. Não aplicado na versão .38 em execução.

## Validação

Backend e API testados em conteúdo fictício (sem música/voz reproduzida), nomes iguais não automaticamente confirmados, duplicidade SHA, rejeição cross-source, atomicidade, idempotência, negação/exclusão/reabertura, persistência ao recarregar, duas bandas e dois perfis de voz, papéis, abstenção, pesos inalterados; UI headless com backend real, sem abrir aplicativo físico. QA após integração R51 é obrigatória. Não declarar modelo de identidade treinado, capa recuperada ou execução .39 antes de provas.


### Créditos embutidos reais
Leitura local limitada por ffprobe disponível no ambiente, sem rede, PCM ou varredura em lote. Uma única fonte minerada ou ação explícita individual; limite 500 MiB, 1 MiB de probe, 1 s de análise, timeout 6 s, saída até 64 KiB. SHA atual conferido, recibos em metadata_receipt, assinatura de tamanho/mtime e método, tags artist, album_artist (grupo), performer (participação) e band se presentes. A hipótese de metadado embutido continua pendente até confirmação humana. Modelo ausente permanece abstenção. A falta de ffprobe ou recursos não cria tag. Cache por SHA e assinatura local, sem pesos.

### Capas embutidas e modais R51
Extração limitada de imagem presente dentro do arquivo: ID3 APIC/PIC, MP4 covr, FLAC picture, comentários Vorbis/Opus, fallback ffprobe apenas em stream attached_pic. Imagens vinculadas externamente nunca são baixadas; frame comum de vídeo não é capa. MIME, dimensões, tamanho, SHA e binding de fonte conferidos; cache por SHA, arte manual tem precedência. Listagem não abre mídia. Uma fonte atual ou ação explícita individual somente. Modal interno substitui confirmações/prompt nativos com cancelamento, foco, trava por ação e avisos de sucesso/erro; não aprova sem ação explícita.
