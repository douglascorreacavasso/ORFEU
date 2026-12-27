# ORFEU 1.0.26 — Mineração e importação multiformato
- A barra superior mede as cinco etapas reais por fonte (SHA-256); não é ETA nem percentual da análise RMS. Aliases não duplicam a contagem. Fontes sem SHA publicado são indicadas.
- O painel da entrada exibe seu estágio e segmentos verificados. A fila distingue pendências, processamento, validação, bloqueios e arquivamentos; 100% de processamento não significa aprovação.
- Medidas RMS, histórico técnico anterior e falhas de importação têm detalhes expansíveis. A fila mantém identidade DOM durante o polling, com rolagem independente e rodapé reservado.
- Importação autorizada de áudio e vídeo local; FFmpeg valida trilha de áudio, preservando bytes originais e SHA. Arquivos sem trilha ou inválidos são recusados. Nome/grupo manual é anotação do usuário, não identidade vocal inferida.
- O lote sequencial exige ação explícita e opera enquanto a bancada está aberta. Pausar interrompe o agendamento das próximas fontes; a fonte em curso conclui normalmente. Não há replay automático ao reabrir.
- Motor local estima pistas, sem geração, clonagem ou treinamento. Limite de 180 s por fonte. Resultados só entram na biblioteca aprovada depois de validação explícita.
- QA isolado: WebView nativo, MP3 e MP4 de teste próprios, 2/2 fontes sequenciais, 4 segmentos com recibos, 12 estimativas pendentes; 24 verificações e nenhum erro de página. Revisão de UI em 1300×775, 1024×700, 1672×941 com clique e rolagem.
- Candidato local; publicação do release oficial e atualização de main não são automáticas.

