# ORFEU — diagnóstico temporal, histórico e continuidade do lote

Base: b7983f689d5fa2ba3fe141d275b00ee57f576e2a. Prioridade: verificar e comparar o tratamento antes de adicionar reconstrução espectral. Implementações:
- Curvas EBU R128 medidas pelo FFmpeg; gráfico momentâneo de 400 ms, marcação de alvo, comparação antes/depois, amostragem de extremos para arquivos longos, sem números inventados.
- Histórico atômico por resultado, inclui parâmetros, métricas e identidade tamanho/data dos dois arquivos. Não é hash criptográfico. Resultados excluídos ou fontes alteradas não voltam como válidos.
- Escuta A/B com posição temporal reaproveitada e atenuação da versão mais alta de acordo com LUFS integrado. Não é troca sample-accurate; não amplifica.
- Preferências e pendências em localStorage; botão para retomar as faixas não concluídas ou com falha. Parada entre faixas; se fechar durante requisição, a faixa atual pode já ter terminado no servidor e ser repetida, sem sobrescrever os resultados.
- Estúdio: medidores de pico de amostra por faixa, após ganho e pan; parada ao sair da tela; limpeza dos nós antigos; evita início fora da duração de uma faixa curta. Não é medição true peak.
- Resolução de arquivos de qualidade exige correspondência exata da origem dentro de gerados; rejeita aliases e segmentos de caminho inválidos.

Validação local isolada: 3/3 testes de diagnóstico passaram no FFmpeg imageio 7.0.2 (curva de 12 s com silêncio e diferença de 20 dB, histórico recuperado e invalidação, áudio inválido). Não confundir com teste do aplicativo completo, API Flask, mixer ou escuta A/B no Windows. Testes adicionados ao CI. Próximos: retomada idempotente no servidor, teste visual integrado, medição por canal estéreo/true peak, restauração espectral experimental com referência e teste perceptivo, modelo físico de reprodução analógica.
