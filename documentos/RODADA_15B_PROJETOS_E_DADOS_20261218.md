# ORFEU — Rodada 15B: Central SQLite e raiz de dados opt-in

Autor: Douglas Corrêa Cavasso.

## Base instalada e vinculada ao GitHub

O ZIP homologado da 15A foi baixado do artefato
[ORFEU-instalador](https://github.com/douglascorreacavasso/ORFEU/actions/runs/50287124861/artifacts/17221099375).
Seu SHA-256 é `502874c01adbcccb8595b7ad673e7dbd0494196233235adcc5f1415d64b3e7b4`.
O comentário do git archive identifica o commit
`3d3aa9260c9d2c24686f343519e2d3ae37512c86`. Todos os 197 blobs foram
comparados com esse commit: 197 correspondências, zero arquivos ausentes.
Instalação limpa em Linux realizada a partir do ZIP, pip check e smoke
aprovados, regressão local 138/138 e integração adicional 6/6. Não houve
acesso ao computador Windows pessoal do autor.

## Central de Projetos

O app mantém a localização `dados_aprendizado/projetos.json` como fonte
legada; ao abrir a Central pela primeira vez, cria `projetos.sqlite3` em
transação SQLite. IDs, ordem, referências, nomes, datas e campos adicionais
são preservados. JSON original intacto; não é sincronizado com as futuras
alterações do banco. Se houver corrupção ou IDs duplicados, a migração falha
sem apagar ou substituir dados. O reparo automático não reseta o JSON de projetos.

Tela Início → Central de Projetos: criar, selecionar, renomear, adicionar
áudio da Biblioteca, retirar referência, excluir projeto sem apagar mídias,
exportar JSON compatível e enviar áudios marcados ao Arranjador existente.
Status do banco e quantidade de projetos visíveis. Teste concorrente:
48 projetos e 40 inclusões em um projeto, sem perda de itens, 8 threads.
Falha simulada no commit e processo morto antes do commit preservam o estado.

Para rollback: exportar o JSON atual pelo botão ou pelo comando
`python projetos.py --exportar /caminho/novo/projetos-exportacao.json`.
Guardar o banco e JSON antigo; usar a exportação em uma **cópia separada**
da instalação anterior, nunca substituir automaticamente a instalação ativa.

## Separação de dados — núcleo

Por padrão, o modo portátil mantém os caminhos anteriores. Para ativar uma
raiz externa, fechar ORFEU e copiar o patrimônio para uma **pasta que ainda
não existe**, com pasta pai já criada. No PowerShell (ajuste os caminhos):

```powershell
cd C:\ORFEU\programa
.\venv\Scripts\python.exe data_root.py --migrar "C:\ORFEU-Dados"
$env:ORFEU_DATA_DIR = "C:\ORFEU-Dados"
.\venv\Scripts\python.exe desktop.py
```

Linux/macOS:

```bash
cd ORFEU/programa
venv/bin/python data_root.py --migrar "$HOME/ORFEU-Dados"
ORFEU_DATA_DIR="$HOME/ORFEU-Dados" venv/bin/python desktop.py
```

Caso seja instalação nova e vazia, usar `--novo`. O marcador
`orfeu_dados.json` é criado somente depois da cópia verificada; um caminho
não inicializado é recusado. A política não sobrescreve diretório existente.
As cinco raízes de patrimônio, mais aprendidos/gostos da raiz anterior,
recebem cópias com SHA-256 e timestamps preservados. Inventário no destino.
Backups antigos ZIP permanecem na origem; motores, modelos e referências
externas não são migrados. GEP explícito por ORFEU_GEP continua externo.
Logs correntes do desktop/backend passam à raiz escolhida. Utilitários
legados externos, bancos de modelos e caminhos de motores não foram
convertidos integralmente nesta rodada; a separação é do núcleo.

Verificação real em processo com novo ORFEU_DATA_DIR: backend, SQLite,
configuração, geração WAV MIDI, Biblioteca, resolução de fonte, sessão MIDI
e backup gravaram na raiz externa. A instalação anterior não foi alterada.

## Validação

154/154 testes locais, incluindo todos os 138 anteriores e 16 novos.
Uma versão candidata foi preparada para CI multiplataforma e capturas reais
da Central e da integração com o Arranjador; não confundir testes de software
com homologação de modelos neurais. O EXE Windows completo, atualização
automática e rollback do instalador ainda são etapas distintas.
