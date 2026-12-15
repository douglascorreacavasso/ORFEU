# ORFEU

Aplicativo local do projeto ORFEU: estudo, geração e organização de conteúdo com apoio de modelos de voz e motores locais.

## Como usar

1. `INSTALAR_ORFEU.bat` — monta o ambiente (Python + dependências). Rodar uma vez, ou quando algo falhar.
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

Símbolo documentado: onda sonora de cinco barras azuis (`programa/web/orfeu.svg`), com ICO correspondente para o atalho Windows. Veja [auditoria Suno/Udio de 15/12/2026](documentos/AUDITORIA_PARIDADE_SUNO_UDIO_20261215.md). A marca do executável nativo e a barra de tarefas ainda precisam de empacotamento e homologação Windows.
