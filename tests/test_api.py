def pedir(cliente, **entrada):
    return cliente.post("/api/otimizar", json={"entrada": entrada})


def test_pagina_e_padroes(cliente):
    assert "Como a solução foi escolhida" in cliente.get("/").text
    assert cliente.get("/api/padroes").json()["preco_diesel"] == 7.25


def test_ciclo_completo(cliente):
    r = pedir(cliente, nome="=teste")
    assert r.status_code == 200
    cid = r.json()["id"]
    assert cliente.get(f"/api/cenarios/{cid}").json()["entrada"]["nome"] == "=teste"
    assert "'=teste" in cliente.get("/api/exportar.csv").text
    exportado = cliente.get("/api/exportar.json").json()
    assert len(cliente.post("/api/importar", json=exportado).json()["ids"]) == 1
    assert len(cliente.get("/api/cenarios").json()) == 2
    assert cliente.delete(f"/api/cenarios/{cid}").status_code == 204
    assert cliente.get(f"/api/cenarios/{cid}").status_code == 404


def test_dados_invalidos(cliente):
    r = pedir(cliente, distancia_km=-1)
    assert r.status_code == 422 and r.json()["detalhes"]
    assert pedir(cliente, v_min=90, v_max=50).status_code == 422
    assert pedir(cliente, fonte_curva="dataset", dataset_id=99).status_code == 422


def test_prazo_inviavel_nao_grava(cliente):
    r = pedir(cliente, prazo_h=2)
    assert r.status_code == 422 and "inviável" in r.json()["erro"]
    assert cliente.get("/api/cenarios").json() == []


def test_importacao_e_atomica(cliente):
    corpo = {"cenarios": [{"nome": "ok"}, {"nome": "ruim", "prazo_h": 1}]}
    assert cliente.post("/api/importar", json=corpo).status_code == 422
    assert cliente.get("/api/cenarios").json() == []


def test_medicoes(cliente):
    from app.consumo import DADOS
    csv = (DADOS / "exemplo_importacao.csv").read_text(encoding="utf-8")
    r = cliente.post("/api/datasets", json={"nome": "exemplo", "csv": csv})
    assert r.status_code == 201 and r.json()["metricas"]["n"] == 10
    did = r.json()["id"]
    res = pedir(cliente, fonte_curva="dataset", dataset_id=did)
    assert res.status_code == 200
    assert cliente.get(f"/api/datasets/{did}/exportar.csv").text.count("\n") == 11
    ruim = cliente.post("/api/datasets", json={"nome": "x", "csv": "a,b\n1,2"})
    assert ruim.status_code == 422 and "colunas" in ruim.json()["erro"]
