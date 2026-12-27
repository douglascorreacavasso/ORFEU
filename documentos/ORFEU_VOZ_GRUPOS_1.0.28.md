# ORFEU 1.0.28 — voz por referência, sequência de fala e mineração por grupo

## Voz por referência
- Entrada pelo botão Nova voz, com fonte local e grupo manual. Recorte de 3–18 segundos; confirmação expressa de fala exclusiva/autorização antes da geração. Não é análise automática de identidade.
- XTTS externo local opt-in, com Python e pesos SHA-256 verificados. GPU somente se disponível e com memória; opção CPU previa. O motor Piper stock e rotas legadas permanecem disponíveis separadamente.
- 1–60 frases originais faladas, cada uma de até 180 caracteres e até 9500 caracteres no conjunto. Teto operacional de 360 segundos. Frases verificadas individualmente; montagem PCM na ordem exata com 250 ms de silêncio, sem truncamento ou clipping. Progresso mede recibos, não duração estimada.
- Resultado separado para escuta e aprovação expressa antes de entrar na biblioteca. Nenhuma reconstrução musical, treinamento ou certificação de identidade vocal.
- QA nativo de sequência: 3/3 frases em GPU, 9,684 s, 232416 frames, 12000 frames de intervalo, 19 verificações aprovadas. Pico 0,88986; similaridade de embedding é apenas medida interna do modelo. O teto de 360 s não constitui homologação de geração de cinco minutos.

## Mineração por grupo
- Consulta geral não autoriza lote. Escolha um grupo manual e confirme as fontes SHA únicas; a seleção fica congelada. Backend rejeita SHA ou grupo divergente. Mudança de filtro ou pausa não inicia outra entrada automaticamente; faixa em curso conclui normalmente.
- Conversão integral até EOF para fontes de até 600 s com limite de espaço, duração e frames; segmentos curtos com recibos. Não há truncamento bem-sucedido nem garantia de qualidade/identidade de pistas.
- QA analítico com 311 s, 74 segmentos. QA nativo curto de 1,5 s: 66150/66150 frames, uma separação real, seis estimativas, 13 verificações aprovadas. Outro grupo ficou parado. Mineração Demucs longa integral continua não homologada.
- 10 verificações de interface com dados simulados confirmam deduplicação, escopo de grupo, pausa e persistência dos controles. Dados simulados não são prova de processamento nativo.

Código candidato, sem arquivos de referência pessoais, dados, resultados de voz ou configuração local privada. Release oficial não promovido automaticamente.

