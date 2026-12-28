/* Grafo de aprendizado padrão (versão JS, sem dependências) — mesmo modelo do grafo_aprendizado.py.
 * Nós: estados e ações. Arestas: estado --ação--> estado com pesos de acerto e erro.
 * Persistência: localStorage no navegador (chave por projeto) ou qualquer objeto {getItem,setItem}.
 * Exporta eventos no formato do MNEMOS (project, task, schema_id, x, y, event_id, source).
 */
(function (raiz, fabrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabrica();
  else raiz.GrafoAprendizado = fabrica();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var VERSAO = 1, SCHEMA = 'grafo-transicao-v1';
  function agora() { return new Date().toISOString(); }
  function novoId() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 10); }
  function wilson(acertos, total, z) {
    z = z || 1.96;
    if (total <= 0) return 0;
    var p = acertos / total, den = 1 + z * z / total, centro = p + z * z / (2 * total);
    var margem = z * Math.sqrt(p * (1 - p) / total + z * z / (4 * total * total));
    return Math.max(0, (centro - margem) / den);
  }
  function texto(v, nome) { if (typeof v !== 'string' || !v.trim()) throw new Error(nome + ' precisa ser texto não vazio'); }

  function Grafo(projeto, opcoes) {
    if (!(this instanceof Grafo)) return new Grafo(projeto, opcoes);
    texto(projeto, 'projeto');
    opcoes = opcoes || {};
    this.projeto = projeto; this.tarefa = opcoes.tarefa || 'uso';
    this.armazenamento = opcoes.armazenamento !== undefined ? opcoes.armazenamento
      : (typeof localStorage !== 'undefined' ? localStorage : null);
    this.chave = 'grafo-aprendizado:' + projeto;
    this.maxEventos = opcoes.maxEventos || 5000; // o histórico tem teto; os pesos das arestas nunca se perdem
    this.dados = { formato: 'grafo-aprendizado', versao: VERSAO, projeto: projeto, tarefa: this.tarefa, arestas: {}, eventos: [], ids: {} };
    this._carregar();
  }
  Grafo.wilson = wilson; Grafo.SCHEMA_MNEMOS = SCHEMA;

  Grafo.prototype._carregar = function () {
    if (!this.armazenamento) return;
    var bruto = null;
    try { bruto = this.armazenamento.getItem(this.chave); } catch (e) { bruto = null; }
    if (!bruto) return;
    try {
      var d = JSON.parse(bruto);
      if (d && d.formato === 'grafo-aprendizado' && d.versao <= VERSAO) this.dados = d;
    } catch (e) { /* dado corrompido: começa vazio sem quebrar o programa */ }
  };
  Grafo.prototype._salvar = function () {
    if (!this.armazenamento) return;
    try { this.armazenamento.setItem(this.chave, JSON.stringify(this.dados)); } catch (e) { /* cota cheia: segue em memória */ }
  };
  Grafo.prototype.registrar = function (origem, acao, destino, sucesso, peso, contexto, eventoId, quando) {
    texto(origem, 'origem'); texto(acao, 'acao'); texto(destino, 'destino');
    peso = peso === undefined || peso === null ? 1 : Number(peso);
    if (!isFinite(peso) || peso <= 0) throw new Error('peso precisa ser positivo');
    eventoId = eventoId || novoId();
    if (this.dados.ids[eventoId]) return eventoId;
    var q = quando || agora(), k = JSON.stringify([origem, acao, destino]);
    var a = this.dados.arestas[k] || (this.dados.arestas[k] = { origem: origem, acao: acao, destino: destino, acertos: 0, erros: 0, ultimo: q });
    if (sucesso) a.acertos += peso; else a.erros += peso;
    if (q > a.ultimo) a.ultimo = q;
    var ev = { id: eventoId, origem: origem, acao: acao, destino: destino, sucesso: !!sucesso, peso: peso, criado: q };
    if (contexto !== undefined && contexto !== null) ev.contexto = contexto;
    this.dados.eventos.push(ev); this.dados.ids[eventoId] = 1;
    while (this.dados.eventos.length > this.maxEventos) delete this.dados.ids[this.dados.eventos.shift().id];
    this._salvar();
    return eventoId;
  };
  Grafo.prototype.arestas = function (origem) {
    var lista = [], d = this.dados.arestas;
    Object.keys(d).forEach(function (k) { if (origem === undefined || d[k].origem === origem) lista.push(Object.assign({}, d[k])); });
    lista.sort(function (x, y) { return (x.origem + '\u0000' + x.acao + '\u0000' + x.destino) < (y.origem + '\u0000' + y.acao + '\u0000' + y.destino) ? -1 : 1; });
    return lista;
  };
  Grafo.prototype.probabilidade = function (origem, acao) {
    var s = 0, e = 0;
    this.arestas(origem).forEach(function (a) { if (a.acao === acao) { s += a.acertos; e += a.erros; } });
    return (s + 1) / (s + e + 2);
  };
  Grafo.prototype.sugerir = function (origem, limite, minimo) {
    limite = limite || 3; minimo = minimo || 0;
    var por = {};
    this.arestas(origem).forEach(function (a) {
      var it = por[a.acao] || (por[a.acao] = { acao: a.acao, acertos: 0, erros: 0, destinos: {} });
      it.acertos += a.acertos; it.erros += a.erros;
      it.destinos[a.destino] = (it.destinos[a.destino] || 0) + a.acertos;
    });
    var saida = [];
    Object.keys(por).forEach(function (k) {
      var it = por[k], nota = wilson(it.acertos, it.acertos + it.erros);
      if (nota < minimo) return;
      var melhor = Object.keys(it.destinos).sort(function (x, y) { return it.destinos[y] - it.destinos[x] || (x < y ? 1 : -1); })[0];
      saida.push({ acao: it.acao, destino: melhor, nota: Math.round(nota * 1e6) / 1e6, acertos: it.acertos, erros: it.erros });
    });
    saida.sort(function (x, y) { return y.nota - x.nota || y.acertos - x.acertos || (x.acao < y.acao ? -1 : 1); });
    return saida.slice(0, limite);
  };
  Grafo.prototype.estatisticas = function () {
    var est = {}, ac = {};
    this.arestas().forEach(function (a) { est[a.origem] = 1; est[a.destino] = 1; ac[a.acao] = 1; });
    return { estados: Object.keys(est).length, acoes: Object.keys(ac).length, arestas: Object.keys(this.dados.arestas).length, eventos: this.dados.eventos.length };
  };
  Grafo.prototype.exportarMnemos = function (desde) {
    var self = this;
    return this.dados.eventos.filter(function (e) { return !desde || e.criado > desde; }).map(function (e) {
      var x = { origem: e.origem, acao: e.acao, destino: e.destino, peso: e.peso };
      if (e.contexto !== undefined) x.contexto = e.contexto;
      return { project: self.projeto, task: self.tarefa, schema_id: SCHEMA, x: x, y: e.sucesso, event_id: e.id, source: 'grafo-aprendizado', created: e.criado };
    });
  };
  Grafo.prototype.exportarJson = function () {
    return { formato: 'grafo-aprendizado', versao: VERSAO, projeto: this.projeto, tarefa: this.tarefa, arestas: this.arestas(), eventos: this.exportarMnemos() };
  };
  Grafo.prototype.importarJson = function (d) {
    if (!d || d.formato !== 'grafo-aprendizado') throw new Error('formato desconhecido');
    var n = 0, self = this;
    (d.eventos || []).forEach(function (ev) {
      var antes = self.dados.eventos.length, x = ev.x;
      self.registrar(x.origem, x.acao, x.destino, !!ev.y, x.peso, x.contexto, ev.event_id, ev.created);
      n += self.dados.eventos.length - antes;
    });
    return n;
  };
  return Grafo;
});
