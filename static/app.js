"use strict";
const $ = (s) => document.querySelector(s);
const form = $("#form");
const brl = (x) => x.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const num = (x, c = 1) => x.toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const OPCIONAIS = ["prazo_h"];
let padroes = {};

/* Endereço da API. Vazio = mesma origem (página servida pelo FastAPI). Se a página
   foi aberta por outro servidor (ex.: Live Server do VS Code) ou direto do disco,
   as rotas /api não existem ali (404/405); nesse caso usa o FastAPI local. */
const API_PADRAO = "http://127.0.0.1:8000";
let BASE = "";
async function descobrirBase() {
  if (location.protocol.startsWith("http")) {
    try {
      const r = await fetch("/api/saude");
      if (r.ok && (await r.json()).status === "ok") return;
    } catch { /* cai no endereço padrão */ }
  }
  BASE = API_PADRAO;
}
const rota = (url) => (url.startsWith("/api") ? BASE + url : url);

/* Todo texto entra por textContent: nada vindo do usuário vira HTML. */
function el(tag, attrs = {}, ...filhos) {
  const n = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => (k.startsWith("on") ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v)));
  filhos.forEach((f) => n.append(f));
  return n;
}

function tabela(cabecalho, linhas, destaque = () => false) {
  return el("table", {},
    el("thead", {}, el("tr", {}, ...cabecalho.map((c) => el("th", { scope: "col" }, c)))),
    el("tbody", {}, ...linhas.map((l, i) => el("tr", destaque(i) ? { class: "escolhido" } : {},
      ...l.map((c) => el("td", {}, c))))));
}

async function api(url, opcoes = {}) {
  let r;
  try {
    r = await fetch(rota(url), { headers: { "Content-Type": "application/json" }, ...opcoes });
  } catch {
    throw new Error(`Não foi possível falar com o servidor${BASE ? " em " + BASE : ""}. Inicie-o com: uvicorn app.main:app --reload`);
  }
  if (r.status === 204) return null;
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = corpo.erro || corpo.detail || `Erro ${r.status}`;
    throw new Error([msg, ...(corpo.detalhes || [])].join("\n• "));
  }
  return corpo;
}

function mostrarErro(e) {
  const caixa = $("#erro");
  caixa.textContent = e ? e.message : "";
  caixa.style.whiteSpace = "pre-line";
  caixa.hidden = !e;
  if (e) caixa.scrollIntoView({ block: "nearest" });
}
const tentar = (fn) => async (...a) => { try { mostrarErro(); await fn(...a); } catch (e) { mostrarErro(e); } };

function preencher(dados) {
  for (const campo of form.elements) {
    if (campo.name && campo.name in dados) campo.value = dados[campo.name] ?? "";
  }
  alternarFonte();
}

function lerFormulario() {
  const dados = {};
  for (const campo of form.elements) {
    if (!campo.name) continue;
    const texto = campo.value.trim();
    if (campo.name === "nome" || campo.name === "fonte_curva") dados[campo.name] = texto;
    else if (campo.name === "dataset_id") dados[campo.name] = texto ? Number(texto) : null;
    else if (texto === "") {
      if (OPCIONAIS.includes(campo.name)) dados[campo.name] = null;
      else throw new Error(`Preencha o campo "${campo.labels[0].firstChild.textContent.trim()}".`);
    } else dados[campo.name] = Number(texto);
  }
  return dados;
}

function alternarFonte() {
  const ds = form.fonte_curva.value === "dataset";
  $("#campo-dataset").hidden = !ds;
  document.querySelectorAll(".calibra").forEach((n) => (n.hidden = ds));
}

function mostrar({ entrada, resultado: r }) {
  $("#resultado").hidden = false;
  const o = r.otimo, c = r.comparacao;
  $("#r-v").textContent = num(o.velocidade);
  $("#r-frase").textContent = c.economia_viagem >= 0.005
    ? `Em vez de ${num(c.atual.velocidade, 0)} km/h, isso economiza ${brl(c.economia_viagem)} por viagem (${num(c.economia_pct)}%).`
    : `A velocidade atual (${num(c.atual.velocidade, 0)} km/h) custa ${brl(-c.economia_viagem)} a menos, mas não atende às restrições informadas.`;
  const avisos = [...r.avisos];
  if (!c.atual_cumpre_prazo) avisos.push("A velocidade praticada hoje não cumpre o prazo.");
  if (!c.atual_no_dominio) avisos.push("A velocidade praticada hoje está fora dos limites informados.");
  $("#r-avisos").replaceChildren(...avisos.map((a) => el("li", {}, a)));

  const cartao = (t, v, s) => el("div", {}, el("dt", {}, t), el("dd", {}, v, el("small", {}, s)));
  $("#r-numeros").replaceChildren(
    cartao("Custo variável da viagem", brl(o.custo_total), `${brl(o.custo_total / entrada.distancia_km)} por km`),
    cartao("Diesel", `${num(o.litros, 0)} L`, `${num(o.km_por_litro, 2)} km/L · ${brl(o.custo_combustivel)} com Arla`),
    cartao("Duração", `${num(o.horas_totais)} h`, `${o.paradas} parada(s) obrigatória(s) de 30 min`),
    cartao("Custo do tempo", brl(o.custo_tempo), `${c.horas_a_mais >= 0 ? "+" : "−"}${num(Math.abs(c.horas_a_mais))} h em relação a hoje`),
    cartao("Efeito mensal", brl(c.economia_mes), `${entrada.viagens_mes} viagens por mês`));

  desenhar(r, entrada);
  justificar(r);
  sensibilidade(r);
}

function justificar(r) {
  const f = r.formulas, k = r.coeficientes, dom = r.dominio;
  const passo = (titulo, ...conteudo) => el("li", {}, el("strong", {}, titulo), ...conteudo);
  const formula = (t) => el("div", { class: "formula" }, t);
  const p = (t) => el("p", {}, t);
  const nomes = { interior: "ponto crítico interior", fronteira_inferior: "extremo inferior do domínio", fronteira_superior: "extremo superior do domínio" };
  $("#justificativa").replaceChildren(el("ol", {},
    passo("Função objetivo (R$ por viagem)",
      formula(`${f.objetivo}\n${f.numerica.objetivo}`),
      p(`d = distância; P = preço do diesel + Arla = ${num(k.P, 3)} R$/L; a/v + b + c·v² = litros por km (${r.fonte_curva}); h = custo por hora = ${brl(k.h)}; m = manutenção e pneus por km.`)),
    passo("Domínio",
      p(`v ∈ [${num(dom.inferior, 2)}; ${num(dom.superior, 2)}] km/h. O limite inferior vem de: ${dom.motivo_inferior}.`)),
    passo("Primeira derivada e ponto crítico",
      formula(`${f.derivada1}\n${f.numerica.derivada1}\nC'(v) = 0  ⇒  ${f.ponto_critico}${r.ponto_critico === null ? "\nsem ponto crítico positivo" : ` = ${num(r.ponto_critico, 3)} km/h`}`)),
    passo("Segunda derivada",
      formula(f.derivada2),
      p("Com c > 0 e P·a + h > 0, C''(v) > 0 para todo v > 0.")),
    passo("Comparação dos candidatos (método do intervalo fechado)",
      el("div", { class: "rolagem" }, tabela(["Candidato", "v (km/h)", "C(v)", "C'(v)", "C''(v)"],
        r.candidatos.map((x) => [x.tipo, num(x.velocidade, 2), brl(x.custo), num(Math.abs(x.d1) < 5e-4 ? 0 : x.d1, 3), num(x.d2, 4)]),
        (i) => r.candidatos[i].velocidade === r.otimo.velocidade))),
    passo(`Conclusão: v* = ${num(r.otimo.velocidade, 2)} km/h (${nomes[r.situacao]}), C(v*) = ${brl(r.otimo.custo_total)}`,
      p(r.explicacao))),
    el("details", {}, el("summary", {}, "Expressões geradas pelo SymPy"),
      formula(`C'(v)  = ${f.sympy.d1}\nC''(v) = ${f.sympy.d2}\nv*     = ${f.sympy.v_critico}`)));
}

function sensibilidade(r) {
  $("#t-sens").replaceChildren(tabela(
    ["Variação", "v* (km/h)", "Custo ótimo", "Perda se mantiver a recomendação"],
    r.sensibilidade.cenarios.map((s) => {
      const nome = `${s.parametro} ${s.variacao_pct > 0 ? "+" : "−"}${Math.abs(s.variacao_pct)}%`;
      return s.erro ? [nome, "inviável", "—", s.erro]
        : [nome, num(s.velocidade), brl(s.custo), s.viavel_manter ? brl(s.perda_se_manter) : "descumpre o prazo"];
    })));
  const e = r.sensibilidade.elasticidades_ponto_critico;
  $("#r-elast").textContent = e
    ? `Elasticidades do ponto crítico (SymPy): +1% no preço do diesel muda v* em ${num(e.P, 3)}%; +1% no custo da hora, em ${num(e.h, 3)}%; a distância, em ${num(e.d, 0)}%.`
    : "";
  $("#t-robustez").replaceChildren(tabela(
    ["Curva publicada", "v* (km/h)", "Custo ótimo", "Perda ao usar a recomendação"],
    r.robustez.map((x) => [x.fonte, num(x.velocidade), brl(x.custo), brl(x.perda_da_recomendacao)])));
}

function desenhar(r, entrada) {
  const largura = Math.round(Math.min(720, Math.max(300, $("#grafico").clientWidth || 720)));
  const pts = r.grafico, W = largura, H = 340, M = { e: 72, d: 20, t: 24, b: 44 };
  const xs = pts.map((p) => p.v), ys = pts.map((p) => p.total);
  const x0 = xs[0], x1 = xs[xs.length - 1];
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  const folga = (y1 - y0) * 0.12 || 1; y0 -= folga; y1 += folga;
  const X = (v) => M.e + ((v - x0) / (x1 - x0)) * (W - M.e - M.d);
  const Y = (c) => H - M.b - ((c - y0) / (y1 - y0)) * (H - M.t - M.b);
  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs, texto) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    if (texto !== undefined) n.textContent = texto;
    return n;
  };
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Custo da viagem por velocidade; mínimo em ${num(r.otimo.velocidade)} km/h` });
  const dom = r.dominio;
  [[x0, dom.inferior], [dom.superior, x1]].forEach(([a, b]) => {
    if (b > a) svg.append(s("rect", { x: X(a), y: M.t, width: X(b) - X(a), height: H - M.t - M.b, fill: "var(--shade)" }));
  });
  for (let i = 0; i <= 4; i++) {
    const c = y0 + ((y1 - y0) * i) / 4;
    svg.append(s("line", { x1: M.e, x2: W - M.d, y1: Y(c), y2: Y(c), stroke: "var(--line)" }),
      s("text", { x: M.e - 8, y: Y(c) + 4, "text-anchor": "end" }, `R$ ${num(c, 0)}`));
  }
  for (let i = 0; i <= 5; i++) {
    const v = x0 + ((x1 - x0) * i) / 5;
    svg.append(s("text", { x: X(v), y: H - M.b + 18, "text-anchor": "middle" }, num(v, 0)));
  }
  svg.append(s("text", { x: (W + M.e) / 2, y: H - 6, "text-anchor": "middle" }, "velocidade (km/h)"));
  svg.append(s("path", { d: pts.map((p, i) => `${i ? "L" : "M"}${X(p.v)},${Y(p.total)}`).join(""), fill: "none", stroke: "var(--serie)", "stroke-width": 2 }));
  const marca = (v, c, texto, cheio, dy) => {
    if (v < x0 || v > x1) return;
    svg.append(s("circle", { cx: X(v), cy: Y(c), r: 6, fill: cheio ? "var(--marca)" : "var(--surface)", stroke: "var(--marca)", "stroke-width": 2 }));
    const fim = X(v) > W * 0.75, ini = X(v) < M.e + 90;
    svg.append(s("text", { class: "rotulo", x: X(v), y: Math.max(14, Y(c) + dy), "text-anchor": fim ? "end" : ini ? "start" : "middle" }, texto));
  };
  marca(r.otimo.velocidade, r.otimo.custo_total, `ótimo: ${num(r.otimo.velocidade)} km/h`, true, 24);
  marca(entrada.v_atual, r.comparacao.atual.custo_total, `hoje: ${num(entrada.v_atual, 0)} km/h`, false, -14);
  const guia = s("line", { y1: M.t, y2: H - M.b, stroke: "var(--muted)", "stroke-dasharray": "3 3", visibility: "hidden" });
  svg.append(guia);
  const dica = el("div", { class: "dica" }); dica.hidden = true;
  svg.addEventListener("pointermove", (ev) => {
    const caixa = svg.getBoundingClientRect();
    const px = ((ev.clientX - caixa.left) / caixa.width) * W;
    const p = pts.reduce((m, q) => (Math.abs(X(q.v) - px) < Math.abs(X(m.v) - px) ? q : m));
    guia.setAttribute("x1", X(p.v)); guia.setAttribute("x2", X(p.v)); guia.setAttribute("visibility", "visible");
    dica.hidden = false;
    dica.textContent = `${num(p.v)} km/h\nTotal: ${brl(p.total)}\nDiesel + Arla: ${brl(p.combustivel)}\nTempo: ${brl(p.tempo)}`;
    const esq = (X(p.v) / W) * caixa.width;
    dica.style.left = `${esq > caixa.width / 2 ? esq - dica.offsetWidth - 10 : esq + 10}px`;
    dica.style.top = "8px";
  });
  svg.addEventListener("pointerleave", () => { dica.hidden = true; guia.setAttribute("visibility", "hidden"); });
  const linhas = pts.filter((_, i) => i % 10 === 0).map((p) => [num(p.v), brl(p.combustivel), brl(p.tempo), brl(p.total)]);
  $("#grafico").replaceChildren(svg, dica, el("details", {}, el("summary", {}, "Ver dados em tabela"),
    el("div", { class: "rolagem" }, tabela(["km/h", "Diesel + Arla", "Tempo", "Total (com manutenção)"], linhas))));
}

async function carregarHistorico() {
  const lista = await api("/api/cenarios");
  $("#t-historico").replaceChildren(lista.length ? tabela(["Cenário", "Data", "v* (km/h)", "Custo", ""],
    lista.map((c) => [`${c.id}. ${c.nome}`, new Date(c.criado_em).toLocaleString("pt-BR"), num(c.velocidade), brl(c.custo),
      el("span", {},
        el("button", { type: "button", class: "mini sec", onclick: tentar(async () => {
          const d = await api(`/api/cenarios/${c.id}`);
          preencher(d.entrada); mostrar(d); $("#resultado").scrollIntoView();
        }) }, "Abrir"), " ",
        el("button", { type: "button", class: "mini sec", onclick: tentar(async () => {
          if (!confirm(`Apagar o cenário "${c.nome}"?`)) return;
          await api(`/api/cenarios/${c.id}`, { method: "DELETE" }); await carregarHistorico();
        }) }, "Apagar"))])) : el("p", { class: "nota" }, "Nenhum cenário salvo ainda."));
}

async function carregarDatasets(selecionar) {
  const lista = await api("/api/datasets");
  const sel = form.dataset_id, atual = selecionar ?? sel.value;
  sel.replaceChildren(el("option", { value: "" }, "Selecione…"), ...lista.map((d) => el("option", { value: d.id }, `${d.id}. ${d.nome}`)));
  sel.value = atual;
  $("#t-datasets").replaceChildren(lista.length ? tabela(["Conjunto", "Medições", "R²", "Erro médio", ""],
    lista.map((d) => [d.nome, String(d.metricas.n), num(d.metricas.r2, 4), `${num(d.metricas.mape_pct, 2)}%`,
      el("a", { href: rota(`/api/datasets/${d.id}/exportar.csv`) }, "Exportar")])) : el("p", { class: "nota" }, "Nenhum conjunto importado."));
}

form.addEventListener("submit", tentar(async (ev) => {
  ev.preventDefault();
  const botao = form.querySelector("[type=submit]");
  botao.disabled = true; $("#status").textContent = "Calculando…";
  try {
    const d = await api("/api/otimizar", { method: "POST", body: JSON.stringify({ entrada: lerFormulario() }) });
    mostrar(d); await carregarHistorico();
    $("#resultado").scrollIntoView({ block: "start" });
  } catch (e) { $("#resultado").hidden = true; throw e; } finally { botao.disabled = false; $("#status").textContent = ""; }
}));
form.fonte_curva.addEventListener("change", alternarFonte);
$("#restaurar").addEventListener("click", () => preencher(padroes));

function aoEscolher(id, fn) {
  $(id).addEventListener("change", tentar(async (ev) => {
    const arq = ev.target.files[0];
    if (!arq) return;
    try { await fn(await arq.text(), arq); } finally { ev.target.value = ""; }
  }));
}
aoEscolher("#imp-json", async (texto) => {
  let dados;
  try { dados = JSON.parse(texto); } catch { throw new Error("O arquivo não é um JSON válido."); }
  const r = await api("/api/importar", { method: "POST", body: JSON.stringify(dados) });
  $("#status").textContent = `${r.ids.length} cenário(s) importado(s).`; await carregarHistorico();
});
aoEscolher("#imp-csv", async (texto, arq) => {
  const nome = $("#ds-nome").value.trim() || arq.name.slice(0, 80);
  const d = await api("/api/datasets", { method: "POST", body: JSON.stringify({ nome, csv: texto }) });
  await carregarDatasets(d.id);
  form.fonte_curva.value = "dataset"; alternarFonte();
  $("#status").textContent = `Medições importadas (R² = ${num(d.metricas.r2, 4)}) e selecionadas no formulário.`;
});

tentar(async () => {
  await descobrirBase();
  document.querySelectorAll('a[href^="/api"]').forEach((a) => a.setAttribute("href", rota(a.getAttribute("href"))));
  padroes = await api("/api/padroes");
  await carregarDatasets();
  preencher(padroes);
  await carregarHistorico();
})();
