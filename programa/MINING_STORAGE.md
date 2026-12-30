# Storage separado da mineração (candidato, opt-in)

O diretório de dados atual continua sendo a autoridade para SQLite, catálogo, aprendizado e checkpoints. Sem configuração o comportamento continua legado. Ao habilitar um destino dedicado, novos originais materializados pela fila, workdirs R15 e jobs do separador são gravados no destino; trabalhos antigos são encontrados na raiz anterior, sem copiar nem mover seus bytes. Os artefatos finais de um trabalho retomado ficam no mesmo volume do workdir, para manter a publicação atômica por hardlink. Se os dois volumes contiverem o mesmo nome lógico, falha fechada, não escolhe silenciosamente.

Preparação apenas após a fila estar pausada e o ORFEU totalmente fechado. Use a ferramenta do candidato (Python, não o EXE congelado):
```
python mining_storage.py --root "<raiz existente>" --prepare "<nova pasta dedicada em outro volume>"
```
Não use `ORFEU_DATA_DIR` para este caso. A ferramenta cria duas subpastas vazias, um marcador vinculado à raiz de dados e a configuração persistente `dados_aprendizado/mining_storage.json`. Não migra, não duplica, não deleta nenhum original e recusa instalar enquanto o proprietário nativo da fila estiver vivo.

A configuração aparece em `GET /api/r5/settings` como `mining_storage`. Confirme os dois novos caminhos, os roots legados e a fila antes de retomar. Verifique dados sintéticos e o status do worker. Não use uma pasta de outro programa. Se o destino estiver ausente, ambíguo, com links/junções, ou com marcador divergente, não há fallback silencioso. A reserva conservadora da operação opt-in é 10 GiB, além da reserva por duração já existente.

A tarefa interrompida deve continuar pelo workdir e recibos existentes (se houver falta de margem, fica aguardando recursos). Um novo job de separação usa o novo destino; recibos anteriores são reusados por SHA, sem reprocessamento. Não desligar a configuração enquanto houver resultados na nova pasta: o rollback exige manter os caminhos de leitura disponíveis ou manter a fila pausada; não apagar configuração, dados ou recibos às cegas.

Este roteamento cobre a mineração explícita de arquivos locais e leitura dos resultados, não altera as demais ferramentas de composição/edição. Não autoriza geração, clonagem, treino, busca externa, exclusão ou publicação. A homologação de instalação e retomada real é posterior à CI.
