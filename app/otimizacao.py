"""Função objetivo, derivadas e método do intervalo fechado, com SymPy.

    C(v) = d · [ P·(a/v + b + c·v²) + h/v + m ],   v ∈ [v_inf, v_sup]
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

import sympy as sp

from .consumo import Curva, ErroModelo

v = sp.symbols("v", positive=True)
d, P, h = sp.symbols("d P h", positive=True)
a, b, c, m = sp.symbols("a b c m", real=True)

CUSTO = d * (P * (a / v + b + c * v**2) + h / v + m)

DIRECAO_CONTINUA_MAX = 5.5   # h (CTB, art. 67-C)
PARADA = 0.5                 # h


@lru_cache(maxsize=1)
def simbolico() -> dict:
    """Derivadas e ponto crítico obtidos uma única vez, de forma simbólica."""
    d1 = sp.factor(sp.diff(CUSTO, v))
    d2 = sp.simplify(sp.diff(CUSTO, v, 2))
    # numerador de C'(v): 2·P·c·v³ − (P·a + h) = 0
    numerador = sp.expand(sp.together(sp.diff(CUSTO, v) / d).as_numer_denom()[0])
    k3 = numerador.coeff(v, 3)
    k0 = numerador.subs(v, 0)
    v_critico = sp.cbrt(-k0 / k3)
    elasticidades = {
        str(s): sp.simplify(sp.diff(v_critico, s) * s / v_critico) for s in (P, h, a, c, d)
    }
    return {"d1": d1, "d2": d2, "numerador": numerador, "v_critico": v_critico,
            "elasticidades": elasticidades}


def paradas_obrigatorias(horas_direcao: float) -> int:
    return max(0, math.ceil(horas_direcao / DIRECAO_CONTINUA_MAX - 1e-9) - 1)


def max_horas_direcao(prazo: float) -> float:
    """Maior tempo de direção t tal que t + 0,5·paradas(t) ≤ prazo."""
    melhor = 0.0
    for n in range(0, int(prazo / DIRECAO_CONTINUA_MAX) + 2):
        teto = min(DIRECAO_CONTINUA_MAX * (n + 1), prazo - PARADA * n)
        if teto > DIRECAO_CONTINUA_MAX * n:
            melhor = max(melhor, teto)
    return melhor


def avaliar(vel: float, dist: float, preco: float, curva: Curva, hora: float, km: float) -> dict:
    litros = dist * curva.consumo(vel)
    t = dist / vel
    combustivel = preco * litros
    tempo = hora * t
    outros = km * dist
    return {
        "velocidade": vel,
        "custo_total": combustivel + tempo + outros,
        "custo_combustivel": combustivel,
        "custo_tempo": tempo,
        "custo_km_fixo": outros,
        "litros": litros,
        "km_por_litro": dist / litros,
        "horas_direcao": t,
        "paradas": paradas_obrigatorias(t),
        "horas_totais": t + PARADA * paradas_obrigatorias(t),
    }


def otimizar(*, distancia: float, preco: float, curva: Curva, custo_hora: float,
             custo_km: float, v_min: float, v_max: float, prazo: float | None = None) -> dict:
    if v_min >= v_max:
        raise ErroModelo("A velocidade mínima deve ser menor que a máxima.")
    inferior, motivo_inferior = v_min, "velocidade mínima"
    if prazo is not None:
        t_max = max_horas_direcao(prazo)
        v_prazo = distancia / t_max
        if v_prazo > v_max + 1e-9:
            t_min = distancia / v_max
            total = t_min + PARADA * paradas_obrigatorias(t_min)
            raise ErroModelo(
                f"Prazo inviável: mesmo a {v_max:.0f} km/h a viagem leva "
                f"{f'{total:.2f}'.replace('.', ',')} h com as paradas obrigatórias.")
        if v_prazo > inferior:
            inferior, motivo_inferior = min(v_prazo, v_max), "prazo de entrega"

    if min(curva.consumo(x) for x in _amostra(inferior, v_max)) <= 0:
        raise ErroModelo("A curva de consumo fica nula ou negativa dentro do domínio.")

    s = simbolico()
    valores = {d: distancia, P: preco, a: curva.a, b: curva.b, c: curva.c,
               h: custo_hora, m: custo_km}
    f_custo = sp.lambdify(v, CUSTO.subs(valores), "math")
    f_d1 = sp.lambdify(v, s["d1"].subs(valores), "math")
    f_d2 = sp.lambdify(v, s["d2"].subs(valores), "math")

    # Ponto crítico: existe, é real e positivo quando P·a + h > 0 e c > 0
    v_crit = None
    if curva.c > 0 and preco * curva.a + custo_hora > 0:
        v_crit = float(s["v_critico"].subs(valores).evalf(20))

    candidatos = [("extremo inferior", inferior), ("extremo superior", v_max)]
    interno = v_crit is not None and inferior < v_crit < v_max
    if interno:
        candidatos.insert(1, ("ponto crítico", v_crit))
    tabela = [{"tipo": t, "velocidade": x, "custo": float(f_custo(x)),
               "d1": float(f_d1(x)), "d2": float(f_d2(x))} for t, x in candidatos]
    melhor = min(tabela, key=lambda r: r["custo"])
    v_otimo = melhor["velocidade"]

    if interno and melhor["tipo"] == "ponto crítico":
        situacao = "interior"
        explicacao = (f"C'(v*) = 0 e C''(v*) = {melhor['d2']:.4f} > 0: mínimo local. "
                      "Como C''(v) > 0 em todo o domínio, a função é estritamente convexa e "
                      "este é o mínimo global.")
    elif v_otimo == inferior:
        situacao = "fronteira_inferior"
        onde = "não existe" if v_crit is None else f"vale {v_crit:.1f} km/h"
        explicacao = (f"O ponto crítico {onde}, abaixo do limite inferior de {inferior:.1f} km/h "
                      f"({motivo_inferior}). No domínio C'(v) ≥ 0, ou seja, C é crescente, e o "
                      "mínimo fica no extremo inferior.")
    else:
        situacao = "fronteira_superior"
        explicacao = (f"O ponto crítico ({v_crit:.1f} km/h) está acima da velocidade máxima. "
                      "No domínio C'(v) ≤ 0, ou seja, C é decrescente, e o mínimo fica no "
                      "extremo superior.")

    avisos = []
    if curva.v_dados_min is not None and not (
            curva.v_dados_min - 0.05 <= v_otimo <= curva.v_dados_max + 0.05):
        avisos.append(f"A velocidade recomendada está fora da faixa medida "
                      f"({curva.v_dados_min:.0f} a {curva.v_dados_max:.0f} km/h): é extrapolação.")
    explicacao = re.sub(r"(?<=\d)\.(?=\d)", ",", explicacao)  # decimal em português
    otimo = avaliar(v_otimo, distancia, preco, curva, custo_hora, custo_km)
    if otimo["horas_direcao"] > 10:
        avisos.append("A viagem passa de 10 h de direção: planeje o descanso diário, que não "
                      "está incluído no prazo calculado.")

    return {
        "otimo": otimo,
        "situacao": situacao,
        "restricao_ativa": None if situacao == "interior" else (
            motivo_inferior if situacao == "fronteira_inferior" else "velocidade máxima"),
        "dominio": {"inferior": inferior, "superior": v_max, "motivo_inferior": motivo_inferior},
        "ponto_critico": v_crit,
        "candidatos": tabela,
        "explicacao": explicacao,
        "avisos": avisos,
        "formulas": {
            "objetivo": "C(v) = d·[P·(a/v + b + c·v²) + h/v + m]",
            "derivada1": "C'(v) = d·(2·P·c·v³ − P·a − h) / v²",
            "ponto_critico": "v* = ∛((P·a + h) / (2·P·c))",
            "derivada2": "C''(v) = 2·d·(P·a + h + P·c·v³) / v³",
            "sympy": {k: str(s[k]) for k in ("d1", "d2", "v_critico")},
            "numerica": {k: re.sub(r"(?<=\d)\.(?=\d)", ",", t) for k, t in {
                "objetivo": f"C(v) = {distancia:g}·[{preco:.4f}·({curva.a:.5g}/v "
                            f"{'+' if curva.b >= 0 else '−'} {abs(curva.b):.5g} + {curva.c:.5g}·v²) + {custo_hora:.2f}/v "
                            f"+ {custo_km:.4f}]",
                "derivada1": f"C'(v) = {distancia:g}·({2 * preco * curva.c:.5g}·v³ − "
                             f"{preco * curva.a + custo_hora:.4f}) / v²",
            }.items()},
        },
        "coeficientes": {"d": distancia, "P": preco, "a": curva.a, "b": curva.b,
                         "c": curva.c, "h": custo_hora, "m": custo_km},
        "fonte_curva": curva.fonte,
    }


def _amostra(lo: float, hi: float, n: int = 50):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def curva_de_custo(res: dict, v_min: float, v_max: float, n: int = 91) -> list[dict]:
    k = res["coeficientes"]
    curva = Curva(k["a"], k["b"], k["c"], "")
    pts = []
    for x in _amostra(v_min, v_max, n - 1):
        r = avaliar(x, k["d"], k["P"], curva, k["h"], k["m"])
        pts.append({"v": x, "total": r["custo_total"], "combustivel": r["custo_combustivel"],
                    "tempo": r["custo_tempo"]})
    return pts
