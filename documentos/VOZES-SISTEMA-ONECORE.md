# ORFEU · Vozes do Windows PT-BR (candidata OneCore)

Esta opção separada em **Estúdio de Vozes → Vozes do Windows PT-BR** usa
as vozes sintéticas registradas no próprio Windows (Microsoft Daniel e
Microsoft Maria), via OneCore, a rota local do HEM 0.1.1. Os três presets
do HEM mapeiam a duas vozes; seus ajustes especiais, sessões, roteiros e
áudios não são importados. O menu de vozes clonadas não foi alterado.

O catálogo verifica o runtime local; se a voz não estiver presente,
abstém-se. O painel pede confirmação a cada fala, usa o processamento
nativo do ORFEU e devolve WAV mono PCM16/22,05 kHz para prévia e download
opcional. A geração não faz telemetria, não trabalha com referência de
voz, não grava no grafo e não copia nem distribui pesos ou voz do Windows.
Use apenas texto que possa sintetizar. As vozes do Windows seguem os
termos do sistema; os WAVs de QA não foram distribuídos.

## Rodar localmente, sem substituir o instalado

Use Python 3.12 no ambiente já preparado para o ORFEU. Em uma cópia
do próprio checkout experimental (não na pasta da instalação):

```powershell
& "<python do ambiente ORFEU>" .\programa\bancada_voz_sistema.py
```

Visite `http://127.0.0.1:7862/web/voz_sistema.html`. A porta é
diferente da versão instalada. Para voltar à versão estável, encerre
essa bancada e abra o ORFEU instalado; não há migração nem configuração
a desfazer. Esta entrega é fonte candidata, não um novo instalador.

## Evidência (Windows, ORFEU de fonte isolada)
- Worker OneCore de origem HEM gera duas amostras neutras não silenciosas.
- No backend Flask real, Daniel 3,577 s e Maria 3,777 s; PCM16
  mono, 22050 Hz; diferentes hashes; a bancada isolada mediu zero clipping.
- Três rejeições de dados e três de escopo local (header, origem e
  endereço), além de arquivos/página servidos e link em estúdio.
- Reproduzir: `python programa/test_voz_sistema.py` em cópia isolada.
- Piper/XTTS não testados: caminhos configurados examinados sem pesos
  disponíveis. Não houve avaliação de pronúncia ou naturalidade.
