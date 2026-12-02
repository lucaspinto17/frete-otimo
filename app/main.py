"""API do Frete Ótimo (FastAPI). Documentação interativa em /docs."""
from __future__ import annotations

import csv
import io
import logging
import os
import time
from contextlib import asynccontextmanager
from dataclasses import asdict
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from . import banco, servico
from .consumo import ErroModelo, ajustar_curva, ler_csv
from .schemas import Entrada, Importacao, NovoDataset, Pedido

RAIZ = Path(__file__).resolve().parent.parent
log = logging.getLogger("frete")


def configurar_logs() -> None:
    if log.handlers:
        return
    pasta = Path(os.getenv("FRETE_LOGS", RAIZ / "logs"))
    pasta.mkdir(parents=True, exist_ok=True)
    formato = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for h in (RotatingFileHandler(pasta / "app.log", maxBytes=1_000_000, backupCount=3,
                                  encoding="utf-8"), logging.StreamHandler()):
        h.setFormatter(formato)
        log.addHandler(h)
    log.setLevel(logging.INFO)


@asynccontextmanager
async def ciclo(_: FastAPI):
    configurar_logs()
    banco.iniciar()
    log.info("Aplicação iniciada; banco em %s", banco.caminho())
    yield


app = FastAPI(title="Frete Ótimo", version="1.0.0", lifespan=ciclo)
# Permite abrir o front por outro servidor local (ex.: Live Server) ou direto do disco.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def registrar(request: Request, call_next):
    inicio = time.perf_counter()
    try:
        resposta = await call_next(request)
    except Exception:
        log.exception("Erro não tratado em %s %s", request.method, request.url.path)
        return JSONResponse({"erro": "Erro interno. Consulte logs/app.log."}, status_code=500)
    log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, resposta.status_code,
             1000 * (time.perf_counter() - inicio))
    return resposta


@app.exception_handler(ErroModelo)
async def erro_modelo(_: Request, exc: ErroModelo):
    log.warning("Pedido recusado: %s", exc)
    return JSONResponse({"erro": str(exc)}, status_code=422)


@app.exception_handler(RequestValidationError)
async def erro_validacao(_: Request, exc: RequestValidationError):
    campos = []
    for e in exc.errors():
        nome = ".".join(str(p) for p in e["loc"] if p not in ("body", "entrada"))
        msg = e["msg"].removeprefix("Value error, ")
        campos.append(f"{nome}: {msg}" if nome else msg)
    log.warning("Dados inválidos: %s", campos)
    return JSONResponse({"erro": "Confira os dados informados.", "detalhes": campos},
                        status_code=422)


@app.get("/api/saude")
def saude():
    return {"status": "ok"}


@app.get("/api/padroes")
def padroes():
    return Entrada(nome="Belém: carga de 800 km").model_dump()


@app.post("/api/otimizar")
def otimizar(pedido: Pedido):
    entrada = pedido.entrada.model_dump()
    resultado = servico.recomendar(entrada, banco.obter_dataset)
    cid = banco.salvar_cenario(entrada, resultado) if pedido.salvar else None
    return {"id": cid, "entrada": entrada, "resultado": resultado}


@app.get("/api/cenarios")
def cenarios():
    return [{"id": c["id"], "nome": c["nome"], "criado_em": c["criado_em"],
             "velocidade": c["resultado"]["otimo"]["velocidade"],
             "custo": c["resultado"]["otimo"]["custo_total"]} for c in banco.listar_cenarios()]


@app.get("/api/cenarios/{cid}")
def cenario(cid: int):
    c = banco.obter_cenario(cid)
    if not c:
        raise HTTPException(404, "Cenário não encontrado.")
    return c


@app.delete("/api/cenarios/{cid}", status_code=204)
def apagar(cid: int):
    if not banco.apagar_cenario(cid):
        raise HTTPException(404, "Cenário não encontrado.")


def _celula(texto):
    """Evita que planilhas interpretem texto do usuário como fórmula."""
    if isinstance(texto, str) and texto.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + texto
    return texto


@app.get("/api/exportar.json")
def exportar_json():
    dados = {"cenarios": [c["entrada"] for c in reversed(banco.listar_cenarios())]}
    return JSONResponse(dados, headers={
        "Content-Disposition": 'attachment; filename="cenarios.json"'})


@app.get("/api/exportar.csv")
def exportar_csv():
    saida = io.StringIO()
    campos = list(Entrada.model_fields)
    extras = ["velocidade_otima", "custo_total", "litros", "horas_totais", "situacao"]
    w = csv.writer(saida)
    w.writerow(["id", "criado_em", *campos, *extras])
    for c in reversed(banco.listar_cenarios()):
        r, o = c["resultado"], c["resultado"]["otimo"]
        w.writerow([c["id"], c["criado_em"], *(_celula(c["entrada"].get(k)) for k in campos),
                    o["velocidade"], o["custo_total"], o["litros"], o["horas_totais"],
                    r["situacao"]])
    return Response("﻿" + saida.getvalue(), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": 'attachment; filename="cenarios.csv"'})


@app.post("/api/importar")
def importar(dados: Importacao):
    """Recalcula e grava cada cenário; se um falhar, nenhum é gravado."""
    calculados = []
    for i, item in enumerate(dados.cenarios, start=1):
        e = item.model_dump()
        try:
            calculados.append((e, servico.recomendar(e, banco.obter_dataset)))
        except ErroModelo as erro:
            raise ErroModelo(f"Cenário {i} ({e['nome']}): {erro}") from None
    return {"ids": [banco.salvar_cenario(e, r) for e, r in calculados]}


@app.get("/api/datasets")
def datasets():
    return banco.listar_datasets()


@app.post("/api/datasets", status_code=201)
def novo_dataset(novo: NovoDataset):
    pontos = ler_csv(novo.csv)
    curva, metricas = ajustar_curva(pontos, novo.nome)
    dados = asdict(curva)
    did = banco.salvar_dataset(novo.nome, dados, metricas, pontos)
    return {"id": did, "nome": novo.nome, "curva": dados, "metricas": metricas}


@app.get("/api/datasets/{did}")
def dataset(did: int):
    ds = banco.obter_dataset(did)
    if not ds:
        raise HTTPException(404, "Conjunto de medições não encontrado.")
    return ds


@app.get("/api/datasets/{did}/exportar.csv")
def exportar_dataset(did: int):
    ds = dataset(did)
    linhas = ["velocidade_kmh,consumo_l_100km"] + [
        f"{m['velocidade_kmh']},{m['consumo_l_100km']}" for m in ds["medicoes"]]
    return Response("\n".join(linhas) + "\n", media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="medicoes_{did}.csv"'})


@app.get("/", include_in_schema=False)
def pagina():
    return RedirectResponse("/static/index.html")


app.mount("/static", StaticFiles(directory=RAIZ / "static", html=True), name="static")
