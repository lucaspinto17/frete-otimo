import pytest
import sympy as sp

from app import consumo as cm
from app import otimizacao as ot
from app import parametros as par
from app import servico
from app.schemas import Entrada


def caso(**extra):
    return servico.recomendar(Entrada(**extra).model_dump())


def test_constantes_do_cmem_reproduzem_kramer_et_al():
    """Com o veículo da Tabela 4 de Kramer et al. (2014), w1 e w4 devem coincidir."""
    veiculo = {"k": 0.2, "N": 33, "D": 5, "Cd": 0.7, "area": 3.912}
    c = cm.curva_literatura(6350, veiculo)
    w1 = c.a / (1000 * 3.6)           # L/s
    w2 = c.b / 1000                   # L/m
    w4 = c.c * 3.6**2 / 1000
    assert w1 == pytest.approx(1.01763908e-3, rel=1e-6)
    assert w2 == pytest.approx(5.33605218e-5, rel=1e-6)
    assert w4 == pytest.approx(1.41223439e-7, rel=1e-6)


def test_derivadas_conferem_com_formulas_publicadas_no_sistema():
    v, d, P, h, a, c = ot.v, ot.d, ot.P, ot.h, ot.a, ot.c
    s = ot.simbolico()
    assert sp.simplify(s["d1"] - d * (2 * P * c * v**3 - P * a - h) / v**2) == 0
    assert sp.simplify(s["d2"] - 2 * d * (P * a + h + P * c * v**3) / v**3) == 0
    assert sp.simplify(s["v_critico"]**3 - (P * a + h) / (2 * P * c)) == 0


def test_otimo_coincide_com_busca_exaustiva():
    r = caso()
    k = r["coeficientes"]
    curva = cm.Curva(k["a"], k["b"], k["c"], "")
    grade = [45 + i * 0.001 for i in range(45001)]
    melhor = min(grade, key=lambda x: ot.avaliar(x, k["d"], k["P"], curva, k["h"], k["m"])["custo_total"])
    assert r["situacao"] == "interior"
    assert r["otimo"]["velocidade"] == pytest.approx(melhor, abs=0.001)


def test_otimo_coincide_com_solucao_numerica_do_sympy():
    r = caso()
    k = r["coeficientes"]
    expr = (2 * k["P"] * k["c"] * ot.v**3 - (k["P"] * k["a"] + k["h"]))
    assert float(sp.nsolve(expr, ot.v, 60)) == pytest.approx(r["ponto_critico"], rel=1e-9)


def test_otimo_nao_depende_da_distancia():
    assert caso(distancia_km=100)["otimo"]["velocidade"] == pytest.approx(
        caso(distancia_km=2000)["otimo"]["velocidade"])


def test_prazo_ativa_a_fronteira():
    r = caso(prazo_h=13)
    assert r["situacao"] == "fronteira_inferior"
    assert r["restricao_ativa"] == "prazo de entrega"
    assert r["otimo"]["velocidade"] == pytest.approx(800 / 12)
    assert r["otimo"]["horas_totais"] == pytest.approx(13)
    assert r["candidatos"][0]["d1"] > 0


def test_fronteira_superior():
    r = caso(v_max=50)
    assert r["situacao"] == "fronteira_superior"
    assert r["otimo"]["velocidade"] == 50
    assert r["candidatos"][-1]["d1"] < 0


def test_prazo_inviavel():
    with pytest.raises(cm.ErroModelo, match="Prazo inviável"):
        caso(prazo_h=9)


@pytest.mark.parametrize("horas,paradas", [(5, 0), (5.5, 0), (5.6, 1), (11, 1), (12, 2)])
def test_paradas(horas, paradas):
    assert ot.paradas_obrigatorias(horas) == paradas


@pytest.mark.parametrize("prazo,direcao", [(5, 5), (5.7, 5.5), (6.5, 6), (13, 12), (11.8, 11)])
def test_tempo_de_direcao_maximo(prazo, direcao):
    assert ot.max_horas_direcao(prazo) == pytest.approx(direcao)


def test_ajuste_com_sympy_coincide_com_numpy():
    np = pytest.importorskip("numpy")
    pontos = cm.pontos_publicados("articulado")
    X = np.array([[1 / v, 1, v * v] for v, _ in pontos])
    y = np.array([q / 100 for _, q in pontos])
    esperado = np.linalg.lstsq(X, y, rcond=None)[0]
    c = cm.curva_medida("articulado")
    assert [c.a, c.b, c.c] == pytest.approx(list(esperado), rel=1e-8)


def test_ajuste_recupera_curva_conhecida():
    verdade = cm.Curva(5, 0.2, 5e-5, "")
    pontos = [(v, 100 * verdade.consumo(v)) for v in (40, 55, 70, 85)]
    c, m = cm.ajustar_curva(pontos, "sintética")
    assert (c.a, c.b, c.c) == pytest.approx((5, 0.2, 5e-5), rel=1e-8)
    assert m["r2"] == pytest.approx(1)


def test_ajuste_recusa_poucos_pontos():
    with pytest.raises(cm.ErroModelo):
        cm.ajustar_curva([(40, 30), (50, 31), (60, 34)], "x")


def test_calibracao_reproduz_rendimento_informado():
    c = cm.curva_literatura(48500).escalar(2.0, 55)
    assert 1 / c.consumo(55) == pytest.approx(2.0)


def test_parametros_antt():
    assert par.custo_hora_motorista() == pytest.approx(51.49, abs=0.01)
    assert par.depreciacao_hora() == pytest.approx(35.48, abs=0.01)
    assert par.manutencao_pneus_km() == pytest.approx(1.1886, abs=0.0001)
