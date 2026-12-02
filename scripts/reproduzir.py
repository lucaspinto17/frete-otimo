"""Reproduz todos os experimentos do relatório.

    python scripts/reproduzir.py

Gera docs/resultados.json e as figuras em docs/figuras/.
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sympy as sp

from app import consumo as cm
from app import otimizacao as ot
from app import parametros as par
from app import servico
from app.schemas import Entrada

FIG = RAIZ / "docs" / "figuras"
FIG.mkdir(parents=True, exist_ok=True)
AZUL, LARANJA, TINTA, CINZA = "#2a78d6", "#eb6834", "#17201c", "#d5dad7"


def entrada(**kw):
    return Entrada(**kw).model_dump()


def caso(**kw):
    return servico.recomendar(entrada(**kw))


def custo_em(res, v):
    k = res["coeficientes"]
    return ot.avaliar(v, k["d"], k["P"], cm.Curva(k["a"], k["b"], k["c"], ""), k["h"], k["m"])


def resumo(res, v_atual=80):
    o = res["otimo"]
    atual = custo_em(res, v_atual)
    return {"v": o["velocidade"], "custo": o["custo_total"], "litros": o["litros"],
            "horas_direcao": o["horas_direcao"], "horas_totais": o["horas_totais"],
            "combustivel": o["custo_combustivel"], "tempo": o["custo_tempo"],
            "outros": o["custo_km_fixo"], "situacao": res["situacao"],
            "custo_80": atual["custo_total"], "economia": atual["custo_total"] - o["custo_total"],
            "economia_pct": 100 * (atual["custo_total"] - o["custo_total"]) / atual["custo_total"]}


R = {}
base = caso()
R["base"] = {**resumo(base), "coef": base["coeficientes"], "critico": base["ponto_critico"],
             "candidatos": base["candidatos"], "sens": base["sensibilidade"]}
R["prazo13"] = {**resumo(caso(prazo_h=13)), "candidatos": caso(prazo_h=13)["candidatos"]}

# 1) Verificação do ótimo por três métodos
k = base["coeficientes"]
grade = [45 + i * 0.001 for i in range(45001)]
R["verificacao"] = {
    "analitico": base["ponto_critico"],
    "nsolve": float(sp.nsolve(2 * k["P"] * k["c"] * ot.v**3 - (k["P"] * k["a"] + k["h"]),
                              ot.v, 60)),
    "grade": min(grade, key=lambda x: custo_em(base, x)["custo_total"]),
}

# 2) Velocidades de referência
R["referencias"] = []
for nome, v in [("Ótimo calculado", base["otimo"]["velocidade"]),
                ("Média usada pela ANTT", 55), ("Intermediária", 70),
                ("Prática da persona", 80), ("Máxima legal", 90)]:
    x = custo_em(base, v)
    R["referencias"].append({"nome": nome, "v": v, "custo": x["custo_total"],
                             "litros": x["litros"], "horas": x["horas_totais"]})

# 3) Cenários
cenarios = [
    ("A. Base (literatura)", {}),
    ("B. Prazo de 13 h", {"prazo_h": 13}),
    ("C. Com depreciação (+R$ 35,48/h)", {"outros_custos_hora": round(par.depreciacao_hora(), 2)}),
    ("D. Curva medida", {"fonte_curva": "medida"}),
    ("E. Curva medida e prazo de 13 h", {"fonte_curva": "medida", "prazo_h": 13}),
]
R["cenarios"] = [{"nome": n, **resumo(caso(**kw))} for n, kw in cenarios]

# sensibilidade às eficiências do motor/transmissão
ef = cm.curva_literatura(48500, {"eta": 0.45, "eta_tf": 0.45}).escalar(2.0, 55)
e = entrada()
alt = servico._resolver(e, ef)
R["eficiencias_045"] = alt["otimo"]["velocidade"]

# custo/hora que tornaria 80 km/h ótimo
R["h_para_80"] = 2 * k["P"] * k["c"] * 80**3 - k["P"] * k["a"]

# 4) Robustez cruzada
medida = caso(fonte_curva="medida")
R["cruzada"] = {
    "v_lit": base["otimo"]["velocidade"], "v_med": medida["otimo"]["velocidade"],
    "perda_lit_se_medida": custo_em(medida, base["otimo"]["velocidade"])["custo_total"]
    - medida["otimo"]["custo_total"],
    "perda_med_se_lit": custo_em(base, medida["otimo"]["velocidade"])["custo_total"]
    - base["otimo"]["custo_total"],
    "economia_vs80_se_medida": custo_em(medida, 80)["custo_total"]
    - custo_em(medida, base["otimo"]["velocidade"])["custo_total"],
    "kml80_lit": 1 / cm.Curva(k["a"], k["b"], k["c"], "").consumo(80),
    "kml80_med": custo_em(medida, 80)["km_por_litro"],
}

# 5) Validação com dados medidos
R["validacao"] = {}
for veic, massa in (("articulado", 26800), ("rigido", 15800)):
    pts = cm.pontos_publicados(veic)
    curva, met = cm.ajustar_curva(pts, veic)
    vels = sorted({v for v, _ in pts})
    medias = {v: sum(y for x, y in pts if x == v) / 2 for v in vels}
    fora = []
    for v in vels:  # deixa uma velocidade de fora
        c, _ = cm.ajustar_curva([p for p in pts if p[0] != v], veic)
        fora.append({"v": v, "medido": medias[v], "previsto": 100 * c.consumo(v),
                     "erro_pct": 100 * (100 * c.consumo(v) - medias[v]) / medias[v]})
    # literatura: massa e Cr do ensaio; só o nível é calibrado (mínimos quadrados)
    lit = cm.curva_literatura(massa, {"Cr": 0.018})
    prev = [100 * lit.consumo(v) for v, _ in pts]
    obs = [y for _, y in pts]
    fator = sum(p * o for p, o in zip(prev, obs)) / sum(p * p for p in prev)
    mape_lit = 100 * sum(abs(fator * p - o) / o for p, o in zip(prev, obs)) / len(obs)
    media = sum(obs) / len(obs)
    r2_lit = 1 - sum((o - fator * p) ** 2 for p, o in zip(prev, obs)) / sum(
        (o - media) ** 2 for o in obs)
    R["validacao"][veic] = {
        "a": curva.a, "b": curva.b, "c": curva.c, **met, "fora": fora,
        "mape_lit": mape_lit, "r2_lit": r2_lit, "fator_lit": fator,
        "tabela": [{"v": v, "medido": medias[v], "ajuste": 100 * curva.consumo(v),
                    "literatura": 100 * fator * lit.consumo(v)} for v in vels]}

lit_br = cm.curva_literatura(48500).escalar(2.0, 55)
med = cm.curva_medida()
R["rehder"] = {"medido": 0.625 / 0.507,
               "literatura": lit_br.consumo(78) / lit_br.consumo(60),
               "medida": med.consumo(78) / med.consumo(60)}

(RAIZ / "docs" / "resultados.json").write_text(
    json.dumps(R, indent=2, ensure_ascii=False), encoding="utf-8")

# ---------------- figuras ----------------
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": CINZA,
                     "axes.grid": True, "grid.color": CINZA, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "text.color": TINTA, "axes.labelcolor": TINTA, "figure.dpi": 220})
vs = [45 + i * 0.25 for i in range(181)]


def virgula(x, c=1):
    return f"{x:.{c}f}".replace(".", ",")


def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(FIG / nome)
    plt.close(fig)


fig, ax = plt.subplots(figsize=(6.6, 3.2))
ax.plot(vs, [custo_em(base, v)["custo_total"] for v in vs], color=AZUL, lw=2)
for v, rot, dx, dy in [(base["otimo"]["velocidade"], "ótimo", 0, 60), (80, "hoje", -6, 40),
                       (800 / 12, "prazo de 13 h", 3, -85)]:
    y = custo_em(base, v)["custo_total"]
    ax.plot(v, y, "o", ms=7, color=LARANJA)
    ax.annotate(f"{rot}: {virgula(v, 0 if v == 80 else 1)} km/h", (v, y), (v + dx, y + dy),
                ha="center", fontsize=9)
ax.set(xlabel="velocidade (km/h)", ylabel="C(v), R$ por viagem", ylim=(4540, 5120))
salvar(fig, "custo.png")

fig, ax = plt.subplots(figsize=(6.6, 2.6))
d1 = sp.lambdify(ot.v, ot.simbolico()["d1"].subs(
    {ot.d: k["d"], ot.P: k["P"], ot.a: k["a"], ot.c: k["c"], ot.h: k["h"]}), "math")
ax.plot(vs, [d1(v) for v in vs], color=AZUL, lw=2)
ax.axhline(0, color=TINTA, lw=0.8)
ax.plot(base["ponto_critico"], 0, "o", color=LARANJA, ms=7)
ax.annotate("C' < 0: custo cai", (48, -11), (47, 6), fontsize=9)
ax.annotate("C' > 0: custo sobe", (75, 10), (70, -9), fontsize=9)
ax.set(xlabel="velocidade (km/h)", ylabel="C'(v), R$ por km/h")
salvar(fig, "derivada.png")

val = R["validacao"]["articulado"]
pts = cm.pontos_publicados("articulado")
x = [40 + i * 0.5 for i in range(81)]
curva = cm.curva_medida()
lit = cm.curva_literatura(26800, {"Cr": 0.018})
fig, ax = plt.subplots(figsize=(6.6, 3.2))
ax.plot([p[0] for p in pts], [p[1] for p in pts], "o", color=TINTA, ms=5, label="medido")
ax.plot(x, [100 * curva.consumo(v) for v in x], color=AZUL, lw=2, label="ajuste a/v + b + c·v²")
ax.plot(x, [100 * val["fator_lit"] * lit.consumo(v) for v in x], color=LARANJA, lw=2, ls="--",
        label="literatura (nível calibrado)")
ax.set(xlabel="velocidade (km/h)", ylabel="consumo (L/100 km)")
ax.legend(frameon=False)
salvar(fig, "validacao.png")

fig, ax = plt.subplots(figsize=(6.6, 2.9))
hs = list(range(0, 201, 4))
for fonte, cor, ls, nome in (("literatura", AZUL, "-", "literatura"),
                             ("medida", LARANJA, "--", "curva medida")):
    c = servico.montar_curva(entrada(fonte_curva=fonte))
    ys = [min(90, max(45, ((k["P"] * c.a + h) / (2 * k["P"] * c.c)) ** (1 / 3))) for h in hs]
    ax.plot(hs, ys, color=cor, lw=2, ls=ls, label=nome)
ax.axvline(k["h"], color=TINTA, lw=0.8, ls=":")
ax.annotate("motorista (ANTT)", (k["h"] + 3, 83), fontsize=9)
ax.set(xlabel="custo do tempo h (R$/h)", ylabel="velocidade ótima (km/h)", ylim=(40, 90))
ax.legend(frameon=False, loc="lower right")
salvar(fig, "sensibilidade.png")

print(json.dumps({x: R[x] for x in ("verificacao", "cenarios", "eficiencias_045", "h_para_80",
                                    "cruzada", "rehder", "referencias")}, indent=1,
                 ensure_ascii=False))
for veic, d in R["validacao"].items():
    print(veic, {a: b for a, b in d.items() if a not in ("tabela",)})
print(R["base"]["sens"]["cenarios"], R["base"]["coef"])
