# ORFEU — Rodada 15A: persistência e resgate histórico

Autor do projeto: Douglas Corrêa Cavasso. Revisão aprovada em CI e promovida à main, sobre o commit
794f5e8ebe5c64993f932af7ac69b67fd90ae47e (Mesa SMR V2). Nenhuma versão apagada.

## Rascunhos
- MIDI: notas, tempo, compasso, patches por canal, oscilador e modo avançado.
- Samples/loops: passos, BPM, compassos, swing, seed, mute, ganho, balanço,
  recortes e referências de samples. Arquivo ausente não impede preservar a
  configuração; render continua validando a fonte e informa se for necessário reimportar.
- Visual: tema, tamanho de texto, tutorial desativado e telas já vistas.
- Cada bancada tem sua sessão em dados_aprendizado/sessao_*.json que entra
  no backup do patrimônio. A porta da webview não altera mais o identificador.
- Salva a cada alteração confirmada, com gravação atômica e revisão otimista.
  A interface mostra gravação pendente, confirmação ou erro; outra janela não
  é sobrescrita automaticamente. Feche somente após "Salvo em disco".
  Não é um gerenciador de vários rascunhos: um por bancada. Undo/redo e
  áudios de prévia não são persistidos por este mecanismo.
- Na primeira abertura, dados acessíveis do armazenamento do navegador são
  migrados somente quando não existir sessão de disco. Origens/portas antigas
  inacessíveis não são pesquisadas e não há recuperação automática de edição
  que ainda não recebeu confirmação do servidor.

## Resgate de ZIP histórico
Configurações > Proteção do patrimônio musical > seleção do ZIP. Por padrão,
mantém a exigência de manifesto. Para ZIP sem manifesto, marcar explicitamente
"Aceitar ZIP histórico sem manifesto". Aceita exclusivamente os cinco diretórios
de dados reconhecidos (na raiz, sob programa/ ou ORFEU/programa/). Limites:
100 mil arquivos e 16 GiB descompactados, upload até 2 GiB; sem links, nomes
perigosos ou colisões de caminho. Cópia restaurada, cópia migrada e inventário
novos; ZIP original e instalação ativa não são modificados. O SHA-256 atual
não prova autenticidade anterior e timestamps/referências podem exigir revisão.
ZIP com manifesto inválido não usa o modo histórico como fallback.

## Validação
A revisão anterior teve CI visual aprovado (50123769671) e instalação limpa
Windows, Linux, macOS e ZIP aprovados (50123769650).
Esta rodada inclui testes de processos interrompidos após confirmação, colisão
de revisão, falha simulada de escrita, recuperação de ZIP, segurança de caminhos
e interface integrada com nova origem HTTP + contexto Chromium vazio.
Resultados: 138/138 testes locais; 138 execuções de testes na CI gráfica, mais a interface integrada aprovada (50287124873); 65/65 em cada Windows, Ubuntu e macOS, mais pacote ZIP com SHA-256 (50287124861). A captura local não rodou por falta do executável Chromium, mas o teste gráfico real no runner Ubuntu foi aprovado. Código homologado: 3d3aa9260c9d2c24686f343519e2d3ae37512c86. Os PNGs e logs estão nos artefatos da CI, inclusive a sessão recuperada em nova origem HTTP.
Não é instalador EXE homologado, nem separação completa entre app/dados, nem
migração SQLite da Central de Projetos. Esses itens permanecem no plano.
