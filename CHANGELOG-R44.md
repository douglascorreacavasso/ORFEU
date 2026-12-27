# ORFEU 1.0.35 — R44
- Correção do congelamento: seletor nativo registra somente vínculo com origem e metadados; sem cópia ou abertura de N arquivos.
- Fila persistente com paginação, processamento serial, deduplicação SHA tardia, origem ausente/alterada, pausa no limite da fonte e cancelamento de pendentes.
- Preserva importador multipart legado para compatibilidade; fluxo principal desktop não o utiliza.
- Não gera, clona, certifica identidade ou treina automaticamente; separação e descritores são estimativas que aguardam validação.
- R40 preservado como base exata de fonte. Rollback: restaurar pacote 1.0.33 de backup app fechado; banco novo lazy_import_r44.sqlite3 independente, não apagar fontes nem reverter dados gerados depois.
