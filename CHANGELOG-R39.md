# ORFEU 1.0.34 — rodada R39

## Alteracoes verificadas
- 12/13: composicao e estilos; marcacao da selecao no campo nativo, desfazer/refazer, persistencia do estilo, escolha/preview de perfis reais, sem simular dueto.
- 14: importacao de referencia local e recorte na propria pagina; forma de onda real, selecao, pre-escuta e plano persistido.
- 15: comparacao A/B de arquivos locais, cursor compartilhado, nivelamento temporario apenas por atenuacao LUFS; volume restaurado.
- 16/17: letra reconhecida quando existente, marcacao e anotacao manual de intervalo, ganho, ajuste local de tom e duracao, nova versao sem modificar a fonte. Nao ha certificacao de alinhamento fonema a fonema.

## Testes
- 12/13: 21/21, qa-functional-final-r39/proof.json.
- 14: 12/12, qa-reference-final-r39/proof.json.
- 15: 11/11, qa-versions-r39-r2/proof.json.
- 16/17: 11/11, qa-focus-r39-r4/proof.json.
- Motor de intervalo: quatro tons diagnosticos independentes, erro maximo 1,465 cents, PCM externo ao intervalo intacto; 2,0s para 2,4s (arquivo 5,0s para 5,4s). qa-local-interval-motors-r2/proof.json.
- Executavel PyInstaller 1.0.34: smoke exit 0, metadados da copia isolada preservados, BUILD-STATUS.json.

## Escopo
16 das 50 referencias historicas passaram QA de candidato, mais tela de importacao 02 aprovada separadamente. 34 ainda pendentes. Nao significa correspondencia pixel-a-pixel nem homologacao de instalacao. Os resultados de fala local ficam em armazenamento privado; prosodia exige avaliacao perceptiva, sem promocao automatica.
A atualizacao exige fechamento normal do programa, backup SHA verificado, verificacao da versao anterior e dos arquivos pre-abertura. Rollback: manter backup e instalador anterior, sem apagar dados. Nao reinicia o Windows e nao fecha o processo automaticamente.