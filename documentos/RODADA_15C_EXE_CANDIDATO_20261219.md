# ORFEU — rodada 15C: candidato a instalador EXE

Data: 19/12/2026. Projeto de Douglas Corrêa Cavasso, repositório ORFEU.

Base: rodada 15B, commit `f6e3a1c62cc233e85593297a220275daac2f5ecd`.
Esta etapa prepara uma distribuição Windows x64 com executável nativo e preservação
dos dados. O candidato não substitui a instalação portátil homologada.

## Implementação

- `instalador.json`: configuração 1.0.16 para o construtor já existente
  em `ferramentas_instalador`. PyInstaller onedir, ícone ORFEU, HTML/JS/CSS,
  núcleo Python e dependências de áudio, FFmpeg.
- `programa/desktop_entry.py`: inicializa dados antes de carregar o backend,
  com raiz padrão `%LOCALAPPDATA%\ORFEU\Dados`. Raízes explicitamente
  configuradas precisam de marcador válido. O lançador registra erros e
  recusa argumentos de intérprete Python, impedindo lançamento recursivo
  por dependências opcionais legadas.
- Para migrar uma instalação portátil existente, feche o aplicativo, faça
  backup e utilize a ferramenta da rodada 15B (`data_root.py --migrar`);
  não copie uma base por cima de outra. Os dados antigos não são apagados.
- Instalador Inno Setup: ícone próprio, atalho de verificação de atualizações,
  agendamento opcional e bloqueio de downgrade. Atualizador existente espera
  uma Release oficial com EXE e SHA256.txt; não promove código ainda não
  homologado. As rotas de git pull não são usadas na distribuição EXE.
- O workflow `orfeu-exe.yml` compila a versão candidata, instala uma versão
  anterior SINTÉTICA (mesmo binário, versão 1.0.15), executa o smoke integrado,
  cria um projeto SQLite real, atualiza para 1.0.16, verifica SHA-256 do banco,
  tenta downgrade, desinstala e confere novamente a integridade. Só publica
  EXE e checksum se todos os passos passarem. Logs separados mesmo em falha.

## Validação e limites

Configuração e execução do lançador Python com `--smoke` verificadas no Linux:
backend real, FFmpeg, MIDI, sintetizador, efeitos e loops. A recusa de
`-m demucs` retornou código 2 sem abrir a interface novamente. Testes do
lançador foram acrescentados à regressão. A compilação Windows, o teste de
instalação Windows e a atualização por Release dependem de execução real do
GitHub Actions; não foram substituídos por resultados simulados.

O upgrade proposto é sintético, não prova migração de um EXE histórico.
Os motores neurais pesados e pesos não integram este núcleo; continuam
dependentes da distribuição Python/ambientes externos. Não são declarados
funcionais no executável. A janela nativa exige validação Windows independente.
Não há promoção automática de candidatos; manter o ZIP estável disponível.

### Correção de portabilidade

O segundo workflow 15B (50378504586) instalou o núcleo corretamente nos
três sistemas. Windows e macOS tiveram 79/81 testes aprovados: os dois
restantes comparavam diretamente caminhos abreviados/simbólicos do diretório
temporário com o caminho canônico de `root_for`. Normalização explícita
dos caminhos nos testes, sem alterar a política de confinamento da raiz
de dados; teste adicional de alias comprova que não é possível contornar
a restrição por diretório simbólico. A confirmação depende da nova CI.
