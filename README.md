# ORFEU

Aplicativo local do projeto ORFEU: estudo, geração e organização de conteúdo com apoio de modelos de voz e motores locais.

## Como usar

1. Baixe o [ZIP completo da revisão atual](https://github.com/douglascorreacavasso/ORFEU/archive/refs/heads/main.zip), extraia a pasta inteira e execute `INSTALAR_ORFEU.bat` no Windows. O instalador verifica o núcleo, tenta preparar os motores e registra erros em `programa/setup_log.txt`. `--base --no-launch --no-shortcut` instala apenas o núcleo para testes. Código de saída 0: núcleo validado e passos solicitados OK; 1: falha; 2: instalação parcial.
2. `INICIAR_ORFEU.bat` — abre o programa.
3. `DIAGNOSTICO_ORFEU.bat` — confere motores e ambiente quando algo não abre.

Na pasta de trabalho (`E:\PROJETOS\ORFEU`) a estrutura é a mesma: os três `.bat` na raiz, o programa em `programa\`, os manuais em `documentos\`.

## Estrutura deste repositório

- `programa/` — código-fonte (Python, web, motores de integração, runners)
- `documentos/` — manuais, documentação técnica, roadmap, relatórios
- `index.html`, `integracao/` — páginas e integrações publicadas
- `INICIAR_ORFEU.bat`, `INSTALAR_ORFEU.bat`, `DIAGNOSTICO_ORFEU.bat` — executáveis

## O que NÃO está aqui

Ambiente virtual (`venv/`), motores binários (`motores/`, `motores_env/`), vozes clonadas, dados de aprendizado, arquivos gerados e mídia. São reconstruídos pelo `INSTALAR_ORFEU.bat` a partir do ambiente local.

## Identidade e paridade funcional

Símbolo atualizado nesta branch candidata: lira sonora azul fornecida pelo titular (programa/web/orfeu-lira.png), com ICO correspondente. A antiga arte SVG permanece no histórico. Veja [auditoria Suno/Udio de 15/12/2026](documentos/AUDITORIA_PARIDADE_SUNO_UDIO_20261215.md). A marca do executável nativo e a barra de tarefas ainda precisam de empacotamento e homologação Windows.

### Linux e macOS

Execute `bash INSTALAR_ORFEU.sh` e `bash INICIAR_ORFEU.sh` com Python 3.10–3.12. Instalação do núcleo, não dos modelos neurais; dependências gráficas do sistema podem ser necessárias. O workflow de instalação limpa testa os três sistemas e gera ZIP com SHA-256 somente se os testes passarem. Não é instalador offline nem EXE assinado. Pesos e ACE-Step dependem do ambiente; não se apagam dados pessoais ou venv antigo automaticamente.

### Estúdio MIDI

Piano roll, edição de notas, quantização, importação/exportação SMF com tempo e compasso constantes, síntese de três osciladores, WAV para o Arranjador. MIDI ao vivo, CC, mapas variáveis e instrumentos GM ainda pendentes.

Síntese avançada por canal: quatro osciladores, segundo oscilador com detune, ADSR, filtro passa-baixa, ganho e balanço, quatro presets sintéticos e WAV estéreo. Requer o núcleo atualizado; não é banco de instrumentos amostrados.

### Samples e loops

Bateria sintética de seis pads com sequenciador de 16 passos, samples do acervo, BPM, swing, exportação WAV/MIDI e envio ao Arranjador. Consulte [etapa 11](documentos/PARIDADE_ETAPA_11_20261215.md).

### Triagem de clonagem

A matriz de treinamento inclui critérios experimentais por candidata, diagnóstico e histórico local de avaliações. Não certifica identidade vocal nem treina pesos. Consulte [etapa 12A](documentos/PARIDADE_ETAPA_12A_20261216.md).

A matriz permite retentativas controladas (0–2 por célula), preserva candidatas e indica preferência técnica provisória. Auditoria profunda é opcional. Consulte [etapa 12B](documentos/PARIDADE_ETAPA_12B_20261216.md).


## Mesa SMR / ASMR (V2)
Bancada de design sonoro local: batidas binaurais, monaurais e isocrônicas, frequências configuráveis, texturas de ruído, dois recortes do acervo, mix, fades, WAV float32 estéreo 48 kHz, sessão em disco, exportação JSON e envio ao Arranjador. SMR é faixa de ritmo EEG; o áudio não mede nem garante indução desse ritmo. ASMR é produção de texturas. Sem finalidade clínica. Consulte [planejamento e critérios](documentos/MESA_SMR_ASMR_20261217.md). V2 com timeline e automação passou na CI gráfica e na instalação limpa multiplataforma.

### Proteção dos dados — rodada 13A

Limpar cache não apaga áudio. Retirar item da Biblioteca conserva a mídia e permite restaurar o cadastro pela lixeira em Configurações. Backup local com SHA-256 inclui os diretórios de dados, fontes e projetos, inclusive `.arranjos`, e pode ser verificado e recuperado para pasta nova. Consulte [proteção e recuperação](documentos/PROTECAO_DADOS_20261217.md). Não substitua a instalação automaticamente.

### Recuperação e migração — 13B
Configurações permite restaurar backup em duas cópias separadas: original verificado e migrado. Config, SMR e arranjos recebem apenas defaults ausentes. Instalação ativa não é substituída. Na 13B, ZIP sem manifesto não era aceito; desde a 15A, existe resgate histórico explícito, sem prova de autenticidade anterior.

### Rodada 15A — sessões em disco e resgate histórico
MIDI, Samples/Loops e preferências visual/tutorial passam a gravar no diretório
de dados da instalação, independentemente da porta da janela. Aguarde a confirmação
"Salvo em disco". A recuperação histórica sem manifesto exige opção explícita e
registra hashes atuais sem alegar autenticidade histórica. Veja
[critérios e limitações](documentos/RODADA_15_PERSISTENCIA_20261218.md).

Validação da 15A: 138 testes locais, CI visual e instalação limpa em Windows, Linux e macOS aprovados (65 testes por plataforma). [ZIP e SHA-256](https://github.com/douglascorreacavasso/ORFEU/actions/runs/50287124861); [capturas reais](https://github.com/douglascorreacavasso/ORFEU/actions/runs/50287124873).

## Rodada 15B — Central de Projetos SQLite e dados externos
A Central de Projetos da tela Início cria/renomeia projetos, agrupa mídias
e encaminha ao Arranjador. O JSON anterior é importado em transação, preservado
sem sobrescrita, e a exportação JSON suporta retorno à versão anterior em cópia
separada. A variável ORFEU_DATA_DIR ativa uma raiz de dados previamente
inicializada, sem modificar a instalação portátil. Consulte
[instalação e migração](documentos/RODADA_15B_PROJETOS_E_DADOS_20261218.md).


## Candidato visual e pulsos acústicos

A branch candidata integra Hub/Biblioteca, janela única, visualização de descritores locais de áudio e revisão acústica por pulsos. Veja [registro técnico e limites](documentos/ORFEU_HUB_GRAFICOS_PULSOS_20261225.md). O candidato não é instalador homologado, não substitui dados existentes e não inclui mídias, corpus, bancos privados, pesos neurais ou manifestos de teste.
