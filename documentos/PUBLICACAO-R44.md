# ORFEU 1.0.35 — publicação somente fonte
Base remota verificada: branch candidata R33, sem alteração de histórico remoto.
O delta contém as telas R40 e fila R44, mais neutralização de descrições privadas e configuração local da comparação de voz.

A variável ORFEU_TRI_EVIDENCE_DIR pode apontar para a pasta local de recibos autorizados.
O arquivo LOCAL-CASE-CONTRACT.json, mantido somente no acervo local, declara:
- schema: orfeu-tri-voice-local-case/1
- conditioning_reference_sha: SHA-256 da referência autorizada
- conditioning_label e target_label: rótulos do protocolo local
- engine_dirs: nomes relativos de subpastas para Qwen3-TTS e VoxCPM2
- independent_target_flag: nome do campo booleano do recibo que confirma alvo independente
Sem esse contrato, a API não declara comparações. Não há gravação, voz, dataset, peso ou grafo neste delta.
Os exemplos PCM necessários aos cinco motores MOTRIZ são apenas seno diagnóstico de 200 Hz e silêncio sintetizados, verificados byte a byte; os demais exemplos são contratos sintéticos.
Os dados/recebimentos anteriores ficam no perfil de dados local. Não se substitui nem limpa banco existente.
