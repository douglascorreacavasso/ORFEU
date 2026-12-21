<!-- PLANO-MELHORIAS-2026-12-21 -->
# STATUS — ORFEU

**Status oficial:** ATIVO
**Atualizado em:** 21/12/2026 (plano de melhorias consolidado)

**Prioridade no plano:** Etapa 3

## Checklist (lista fechada — sem feature nova no meio)

- [ ] Bateria curta de testes reais focada em extração/clone, anotando o que falha em cada caso
- [ ] Remover caminho fixo `E:\` → variável de ambiente/arquivo de config com fallback e erro explícito
- [ ] Só polir interface depois que a extração/clone passar nos testes

## Por quê

É a parte central que ainda precisa ser validada; sem isso o resto é chute.

<!-- EXECUCAO-2026-12-21 -->
## Execução 21/12/2026

- FEITO: caminho fixo `E:\PROJETOS\ORFEU\ORIGEM_E\ORFEU_TRABALHO` removido de 9 módulos → `portabilidade.trabalho()`, que lê `ORFEU_TRABALHO_DIR` e cai no caminho antigo (no PC do doug nada muda).
- Testes `test_portabilidade` OK; varredura estática 0 quebrados.
- PENDENTE: bateria de extração/clone com casos reais (precisa dos áudios do E:).

---
Plano mestre: `DOCUMENTA-O-BASE/PLANO-MELHORIAS-2026-12.md`
