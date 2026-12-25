# ORFEU — observação tipada de seis RMS de stems (R1 experimental)

Candidato separado, não integrado à interface ou ao banco instalado. Registra metadados escalares de um recibo de análise previamente autorizado, com proveniência de fonte/modelo/implementação e janela explícita. São seis campos nomeados (drums, bass, other, vocals, guitar, piano), **não** bandas espectrais e **não** RMS da mistura.

A classe pública nativa `AcousticPulse` continua responsável apenas pelo recibo de cobertura temporal e suas arestas originais. O adaptador adiciona uma tabela de observações consultivas em banco marcado para candidato; rejeita uma raiz sem marcador. O replay idêntico é idempotente; conflito de identidade, hash adulterado, tipos desconhecidos, valores inválidos e janela fora de limites são recusados. Não chama motores de áudio, não acessa arquivo de mídia, não gera áudio, não treina e não promove pesos.

## Provas e escopo

- Base pública exata `programa/acoustic_pulses.py`: Git blob `5e881c2be36228ad71c00220c6723ae64b303bad`, SHA-256 `decc820be643fafbb6732a8be9575842aebd7eef3041c093aaf7b4eb5924383a`. Em Windows, 20/20 verificações sintéticas aprovadas.
- Fonte local R4 separada, SHA-256 `ca64386b435338e43dd4a8b74079f055401efed932927ab4bd36a15c4dc0131e`: 20/20 sintéticas e 10/10 verificações de uma observação real isolada previamente medida; seis valores lidos de volta, um registro, um recibo de cobertura nativo, zero alteração de arestas. A observação real permanece somente no computador autorizado e não é reexecutada na base pública.
- `stem_observation.py` SHA-256 `f0c9252aae77e72609e0550be82c2ffbd470e7adece292a7517faa3197345f7c`.
- `test_stem_observation.py` SHA-256 `134277cefe4af1e2f505801fd81fa6ef4b8d25ff44ed8646ab69b190a9002495`.

Execução sintética (PowerShell, na raiz da candidata):
```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'programa')
python -B experiencias/stem-observation-r1/test_stem_observation.py
```

Não foi recuperada a biblioteca historicamente usada pelo GEP; não se afirma integração com o GEP original, aumento de inteligência, qualidade de separação ou treinamento neural. Não há mídias, caminhos locais, identificadores de arquivos privados, medidas reais, banco real ou recibos privados nesta publicação. A execução local opcional com argumentos de metadados é deliberadamente privada e não deve enviar sua saída ao repositório.
