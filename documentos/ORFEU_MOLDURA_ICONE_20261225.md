# ORFEU 1.0.16 — correção local de ícone e moldura (25/12/2026)

Atualização **visual**, sem troca de versão/corpus/motores. A instalação 1.0.16 e o atalho original são distintos do candidato R4 em execução; R4 não foi interrompido nem alterado.

## Ícone

- Reutiliza a lira oficial já registrada no candidato R3 `a768d7f38863508531eaf64e4ada9bb91b287910`, recurso ICO SHA-256 `166b63305c12883cbff9102184f9cd363d4811f4a7e4840ee0556a02555e357d`.
- Recurso PE extraído e comparado pixel a pixel em 16, 32, 48, 64, 128 e 256 px. Todos iguais ao ICO oficial. Primeiro patch manteve o CArchive PyInstaller integralmente idêntico, TOC igual, demais seções e recursos iguais.
- Atalho original preserva alvo, argumentos e diretório. Ícone explícito versionado para impedir reaproveitamento do cache legado.
- Smoke real em cópia com dados sintéticos: exit 0, núcleo/backend/FFmpeg/MIDI/sintetizador/FX/loops.

## Moldura sem faixa superior do Windows

- Reutiliza a abordagem frameless do R3: barra existente recebe minimizar, maximizar/restaurar e fechar. Canto arredondado quatro lados via Region do próprio HWND; maximizada remove o recorte; não altera tema global.
- Mantém dimensão inicial/mínima e conteúdo original 1.0.16. Controles JS são injetados somente na janela nativa Windows; modo navegador não é alterado. A função shell corresponde ao único módulo alterado; 2.510 demais módulos comprimidos PYZ e 11 outras entradas CArchive permanecem exatamente iguais. Prefixo PE preservado com ícone lira.
- Execução nativa isolada 1304 × 821 capturada, WS_CAPTION ausente, região complexa tipo 3, ponto de canto excluído e interior incluído. UI Automation encontrou os três botões e invocou maximizar, restaurar, minimizar e fechar. Exit 0. Redimensionamento/arrastar implementados no mesmo padrão, mas ações específicas não foram verificadas por UIA nesta rodada.
- Instalado somente após essa prova, com backup integral, leitura pós-instalação e sem janela da instalação anterior aberta. Nenhum banco, peso, áudio, mídia ou modelo alterado/copied. O HTML do produto permaneceu byte a byte o mesmo. Capturas isoladas preservadas na área de QA privada.

## Verificação e rollback

Versão permanece 1.0.16. SHA-256 original `243c4bf389a42e9b34abc4d27158f9d000d2880c50da702e14a8eff7ad9762c9`; apenas ícone `4f90511ee6b59f579bcc44c383cc7c31c67b0313a138471a7bcda360ff05819a`; final `d4df3e8eb9af4ddc2d65bd2b8abfc6dc96663709a4c0ce65848ad1e2eeda07c9`. Backups original e intermediário têm hashes originais verificados e atalho original foi salvo separadamente. Não se deve substituir com processo alvo aberto; rollback por cópia do backup, com leitura dos hashes. Esta atualização não equivale a instalação ou promoção do R4, nem a alteração de seu estado.

A branch candidata registra o mesmo fonte do launcher e o recurso ICO oficial para builds futuros. Main intacta.
