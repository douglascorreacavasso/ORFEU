# R52 — extração sequencial, revisão facultativa e chrome nativo

A extração produz estimativas e recibos técnicos. Revisão, validação, arquivamento, clonagem, aprovação e treino de pesos não são sinônimos. A conclusão principal da fila mede extração técnica de fontes, com barra secundária e contagem de revisão facultativa. Status de treinamento só é positivo com prova de pesos treinados; o banco técnico declara not_requested e review_state optional_review. Nenhuma identidade, instrumento, voz ou qualidade aprovada automaticamente.

## Supervisor interno

A ação explícita Iniciar fila automática autoriza um snapshot dos originais locais registrados no escopo visual escolhido (grupo ou todas). Não importa por rede, não clona e não cria música. O worker server-side persiste em dados_aprendizado/mining_batch_r52.json; navegar pela interface não encerra a fila. Cada fonte tem URL local, grupo, SHA se publicado, assinatura tamanho/mtime e estado. SHA desconhecido é calculado apenas na hora de processar a fonte individual autorizada, não em lote. O motor real R15 recebe SHA e grupo, recusa alterações. A conclusão exige recibo canônico presente, identidade de fonte/produtos, ausência de geração/treino e arquivos existentes; resultados aguardando revisão continuam válidos tecnicamente e a próxima fonte inicia sem aprovação. Duplicados SHA não são reprocessados. Falha técnica isolada fica bloqueada com motivo, demais fontes continuam. Recursos insuficientes aguardam automaticamente com piso de 9 GiB e CPU abaixo 55%; checkpoint compatível em espera pode retomar. Pausar após a faixa mantém a atual até terminar; pausa explícita de fonte exige retomar a fila. Ao fechar/reabrir aplicativo, a fila autorizada fica preservada e exige retomar explicitamente, sem execução silenciosa de sessão encerrada.

Importação lazy preserva os arquivos e segue sequencialmente após recibo técnico concluído, mesmo com revisão pendente; recursos em espera no modo mineração são aguardados e o próprio worker pode retomar checkpoint compatível. Pausa explícita ou checkpoint inconclusivo não são ignorados.

GET /api/r52/mining-batch/status; POST /api/r52/mining-batch/command (localhost, Origin, CSRF, confirmação explícita, start/scope, pause, resume). Sem API de treino/approve no supervisor. Registro aditivo, sem apagar dados do R50/R51.

## Interface

Arraste pelo cabeçalho seguro e títulos de Biblioteca/mineração, exclui controles de janela, navegação, botões, links, inputs, seletores, diálogos, controles de mídia e regiões interativas. Movimento coalescido via ponte nativa e limiar de 4 px; preserva minimizar/maximizar/fechar, resize existente e bordas nativas. Hover transiciona suavemente sem mudar layout; controles desabilitados mantêm cursor not-allowed e não recebem efeito hover. Respeita prefers-reduced-motion.

QA: supervisor API/recibo fictício (não música/voz de usuário), regressão lazy e smoke da entrada real. Headless fixture usa index real e ponte nativa simulada para validar regiões/ações; movimento físico da nova versão depende de homologação no desktop após implantação controlada.
