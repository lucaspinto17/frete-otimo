"""Curvas de consumo no formato f(v) = a/v + b + c·v²  (L/km, v em km/h)."""
from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import sympy as sp

from .parametros import CMEM_PESADO

DADOS = Path(__file__).resolve().parent.parent / "data"


class ErroModelo(ValueError):
    """Erro de negócio com mensagem que pode ser mostrada ao usuário."""


@dataclass(frozen=True)
class Curva:
    a: float
    b: float
    c: float
    fonte: str
    v_dados_min: float | None = None
    v_dados_max: float | None = None

    def consumo(self, v: float) -> float:
        return self.a / v + self.b + self.c * v * v

    def escalar(self, km_por_litro: float, v_ref: float) -> "Curva":
        """Calibra o NÍVEL da curva para o rendimento observado em v_ref, mantendo a forma."""
        base = self.consumo(v_ref)
        if base <= 0:
            raise ErroModelo("A curva de consumo não é positiva na velocidade de referência.")
        fator = (1.0 / km_por_litro) / base
        return Curva(self.a * fator, self.b * fator, self.c * fator, self.fonte,
                     self.v_dados_min, self.v_dados_max)


def curva_literatura(massa_kg: float, p: dict | None = None) -> Curva:
    """Converte o CMEM (v em m/s, consumo por metro) para L/km com v em km/h."""
    p = {**CMEM_PESADO, **(p or {})}
    lam = p["xi"] / (p["kappa"] * p["psi"])
    gam = 1.0 / (1000.0 * p["eta_tf"] * p["eta"])
    beta = 0.5 * p["Cd"] * p["rho"] * p["area"]
    a = 1000.0 * lam * p["k"] * p["N"] * p["D"] * 3.6
    b = 1000.0 * lam * gam * p["g"] * p["Cr"] * massa_kg
    c = 1000.0 * lam * gam * beta / 3.6 ** 2
    return Curva(a, b, c, "Literatura (CMEM, Demir et al. 2012)")


@lru_cache(maxsize=1)
def _solucao_minimos_quadrados():
    """Deriva as equações normais com SymPy: ∂S/∂a = ∂S/∂b = ∂S/∂c = 0."""
    a, b, c = sp.symbols("a b c")
    s = sp.symbols("s11 s12 s13 s22 s23 s33 t1 t2 t3")
    s11, s12, s13, s22, s23, s33, t1, t2, t3 = s
    soma_quadrados = (s11 * a**2 + s22 * b**2 + s33 * c**2 + 2 * s12 * a * b
                      + 2 * s13 * a * c + 2 * s23 * b * c - 2 * (t1 * a + t2 * b + t3 * c))
    eqs = [sp.diff(soma_quadrados, x) / 2 for x in (a, b, c)]
    return (a, b, c), s, eqs


def ajustar_curva(pontos: list[tuple[float, float]], fonte: str) -> tuple[Curva, dict]:
    """Ajusta a, b, c a pontos (velocidade km/h, consumo L/100 km) por mínimos quadrados."""
    if len({round(v, 3) for v, _ in pontos}) < 4:
        raise ErroModelo("São necessárias medições em pelo menos 4 velocidades diferentes.")
    for v, y in pontos:
        if not (math.isfinite(v) and math.isfinite(y)) or not (5 <= v <= 150) or not (1 <= y <= 300):
            raise ErroModelo(f"Medição fora da faixa aceita: velocidade {v}, consumo {y}.")
    base = [(1 / v, 1.0, v * v, y / 100) for v, y in pontos]
    pares = [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2), (0, 3), (1, 3), (2, 3)]
    somas = [sum(linha[i] * linha[j] for linha in base) for i, j in pares]
    incognitas, simbolos, eqs = _solucao_minimos_quadrados()
    # sistema linear 3x3 com números de alta precisão (as colunas têm escalas muito diferentes)
    valores = {s: sp.Float(x, 30) for s, x in zip(simbolos, somas)}
    matriz, vetor = sp.linear_eq_to_matrix([e.subs(valores) for e in eqs], incognitas)
    sol = matriz.LUsolve(vetor)
    a, b, c = (float(x) for x in sol)
    vs = [v for v, _ in pontos]
    curva = Curva(a, b, c, fonte, min(vs), max(vs))
    if c <= 0:
        raise ErroModelo("O ajuste resultou em c ≤ 0 (o consumo não cresce com v²). "
                         "Revise os dados ou inclua velocidades mais altas.")
    obs = [y / 100 for _, y in pontos]
    prev = [curva.consumo(v) for v in vs]
    media = sum(obs) / len(obs)
    sq_res = sum((o - q) ** 2 for o, q in zip(obs, prev))
    sq_tot = sum((o - media) ** 2 for o in obs)
    metricas = {
        "n": len(pontos),
        "r2": 1 - sq_res / sq_tot if sq_tot else 1.0,
        "mape_pct": 100 * sum(abs(o - q) / o for o, q in zip(obs, prev)) / len(obs),
    }
    return curva, metricas


def ler_csv(texto: str) -> list[tuple[float, float]]:
    """Lê CSV com colunas velocidade_kmh e consumo_l_100km (separador , ou ;)."""
    texto = texto.lstrip("﻿").strip()
    if not texto:
        raise ErroModelo("O arquivo CSV está vazio.")
    sep = ";" if ";" in texto.splitlines()[0] else ","
    leitor = csv.DictReader(io.StringIO(texto), delimiter=sep)
    nomes = [n.strip().lower() for n in (leitor.fieldnames or [])]
    if "velocidade_kmh" not in nomes or "consumo_l_100km" not in nomes:
        raise ErroModelo("O CSV precisa das colunas velocidade_kmh e consumo_l_100km.")
    leitor.fieldnames = nomes
    pontos = []
    for i, linha in enumerate(leitor, start=2):
        try:
            v = linha["velocidade_kmh"].strip()
            y = linha["consumo_l_100km"].strip()
            if sep == ";":
                v, y = v.replace(",", "."), y.replace(",", ".")
            pontos.append((float(v), float(y)))
        except (ValueError, AttributeError, TypeError):
            raise ErroModelo(f"Valor inválido na linha {i} do CSV.") from None
        if len(pontos) > 5000:
            raise ErroModelo("O CSV excede 5000 medições.")
    return pontos


def pontos_publicados(veiculo: str = "articulado") -> list[tuple[float, float]]:
    with open(DADOS / "consumo_ildarkhanov_2019.csv", encoding="utf-8") as arq:
        return [(float(r["velocidade_kmh"]), float(r["consumo_l_100km"]))
                for r in csv.DictReader(arq) if r["veiculo"] == veiculo]


@lru_cache(maxsize=2)
def curva_medida(veiculo: str = "articulado") -> Curva:
    curva, _ = ajustar_curva(pontos_publicados(veiculo),
                             "Medições publicadas (Ildarkhanov 2019)")
    return curva
