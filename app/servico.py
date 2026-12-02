"""Junta entradas do usuário, curva de consumo, otimização, comparação e sensibilidade."""
from __future__ import annotations

from . import consumo as cm
from . import otimizacao as ot
from .parametros import ANTT


def montar_curva(e: dict, obter_dataset=None) -> cm.Curva:
    fonte = e["fonte_curva"]
    if fonte == "literatura":
        return cm.curva_literatura(e["massa_total_kg"]).escalar(e["rendimento_km_l"], e["v_referencia"])
    if fonte == "medida":
        return cm.curva_medida().escalar(e["rendimento_km_l"], e["v_referencia"])
    ds = obter_dataset(e.get("dataset_id")) if obter_dataset else None
    if ds is None:
        raise cm.ErroModelo("Selecione um conjunto de medições importado.")
    k = ds["curva"]
    return cm.Curva(k["a"], k["b"], k["c"], f"Medições do usuário: {ds['nome']}",
                    k["v_dados_min"], k["v_dados_max"])


def preco_efetivo(e: dict) -> float:
    """Diesel + Arla 32, consumido na proporção dos rendimentos da ANTT (2,0 / 40 = 5%)."""
    proporcao = ANTT["rendimento_km_l"] / ANTT["rendimento_arla_km_l"]
    return e["preco_diesel"] + proporcao * e["preco_arla"]


def custo_hora(e: dict) -> float:
    motorista = (e["salario"] * (1 + e["encargos_pct"] / 100) + e["diaria_mes"]) / e["horas_mes"]
    return motorista + e["outros_custos_hora"]


def _resolver(e: dict, curva: cm.Curva) -> dict:
    return ot.otimizar(
        distancia=e["distancia_km"], preco=preco_efetivo(e), curva=curva,
        custo_hora=custo_hora(e), custo_km=e["custo_km"],
        v_min=e["v_min"], v_max=e["v_max"], prazo=e.get("prazo_h"))


def sensibilidade(e: dict, base: dict, obter_dataset=None) -> dict:
    v_base = base["otimo"]["velocidade"]
    variaveis = [("preco_diesel", "Preço do diesel"), ("salario", "Salário do motorista"),
                 ("outros_custos_hora", "Outros custos por hora"), ("distancia_km", "Distância")]
    if e["fonte_curva"] != "dataset":
        variaveis.append(("rendimento_km_l", "Rendimento (km/L)"))
    linhas = []
    for chave, nome in variaveis:
        for delta in (-0.2, 0.2):
            novo = {**e, chave: e[chave] * (1 + delta)}
            if novo[chave] == e[chave]:
                continue
            try:
                curva = montar_curva(novo, obter_dataset)
                r = _resolver(novo, curva)
            except cm.ErroModelo as erro:
                linhas.append({"parametro": nome, "variacao_pct": 100 * delta, "erro": str(erro)})
                continue
            k = r["coeficientes"]
            mantendo = ot.avaliar(v_base, k["d"], k["P"], curva, k["h"], k["m"])["custo_total"]
            linhas.append({
                "parametro": nome, "variacao_pct": 100 * delta,
                "velocidade": r["otimo"]["velocidade"],
                "custo": r["otimo"]["custo_total"],
                # quanto se perde mantendo a recomendação original no cenário alterado
                "perda_se_manter": max(0.0, mantendo - r["otimo"]["custo_total"]),
                "viavel_manter": v_base >= r["dominio"]["inferior"] - 1e-9,
            })
    k = base["coeficientes"]
    valores = {ot.P: k["P"], ot.h: k["h"], ot.a: k["a"], ot.c: k["c"], ot.d: k["d"]}
    elast = None
    if base["ponto_critico"] is not None:
        elast = {n: float(x.subs(valores)) for n, x in ot.simbolico()["elasticidades"].items()}
    return {"cenarios": linhas, "elasticidades_ponto_critico": elast}


def comparar_modelos(e: dict, recomendado: float) -> list[dict]:
    """Robustez: resolve o mesmo caso com as duas curvas publicadas."""
    saida = []
    for fonte in ("literatura", "medida"):
        try:
            curva = montar_curva({**e, "fonte_curva": fonte})
            r = _resolver({**e, "fonte_curva": fonte}, curva)
        except cm.ErroModelo:
            continue
        k = r["coeficientes"]
        no_recomendado = ot.avaliar(recomendado, k["d"], k["P"], curva, k["h"], k["m"])
        saida.append({
            "fonte": curva.fonte,
            "velocidade": r["otimo"]["velocidade"],
            "custo": r["otimo"]["custo_total"],
            "perda_da_recomendacao": max(0.0, no_recomendado["custo_total"]
                                         - r["otimo"]["custo_total"]),
        })
    return saida


def recomendar(e: dict, obter_dataset=None) -> dict:
    curva = montar_curva(e, obter_dataset)
    res = _resolver(e, curva)
    k = res["coeficientes"]
    atual = ot.avaliar(e["v_atual"], k["d"], k["P"], curva, k["h"], k["m"])
    otimo = res["otimo"]
    economia = atual["custo_total"] - otimo["custo_total"]
    res["comparacao"] = {
        "atual": atual,
        "economia_viagem": economia,
        "economia_pct": 100 * economia / atual["custo_total"],
        "economia_mes": economia * e["viagens_mes"],
        "litros_poupados": atual["litros"] - otimo["litros"],
        "horas_a_mais": otimo["horas_totais"] - atual["horas_totais"],
        "atual_cumpre_prazo": e.get("prazo_h") is None
        or atual["horas_totais"] <= e["prazo_h"] + 1e-9,
        "atual_no_dominio": e["v_min"] <= e["v_atual"] <= e["v_max"],
    }
    res["grafico"] = ot.curva_de_custo(res, e["v_min"], e["v_max"])
    res["sensibilidade"] = sensibilidade(e, res, obter_dataset)
    res["robustez"] = comparar_modelos(e, otimo["velocidade"])
    return res
