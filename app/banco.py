"""Persistência em SQLite (biblioteca padrão)."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cenarios (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL,
    criado_em  TEXT NOT NULL,
    entrada    TEXT NOT NULL,   -- JSON com os dados informados
    resultado  TEXT NOT NULL    -- JSON com a recomendação calculada
);
CREATE TABLE IF NOT EXISTS datasets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nome       TEXT NOT NULL,
    criado_em  TEXT NOT NULL,
    curva      TEXT NOT NULL,   -- JSON: a, b, c, faixa de velocidades
    metricas   TEXT NOT NULL    -- JSON: n, r2, mape_pct
);
CREATE TABLE IF NOT EXISTS medicoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id      INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    velocidade_kmh  REAL NOT NULL,
    consumo_l_100km REAL NOT NULL
);
"""


def caminho() -> Path:
    padrao = Path(__file__).resolve().parent.parent / "instance" / "frete.db"
    return Path(os.getenv("FRETE_DB", padrao))


@contextmanager
def conexao():
    arq = caminho()
    arq.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(arq)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def iniciar() -> None:
    with conexao() as con:
        con.executescript(ESQUEMA)


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def salvar_cenario(entrada: dict, resultado: dict) -> int:
    with conexao() as con:
        cur = con.execute(
            "INSERT INTO cenarios (nome, criado_em, entrada, resultado) VALUES (?, ?, ?, ?)",
            (entrada["nome"], _agora(), json.dumps(entrada), json.dumps(resultado)))
        return cur.lastrowid


def _cenario(linha) -> dict:
    return {"id": linha["id"], "nome": linha["nome"], "criado_em": linha["criado_em"],
            "entrada": json.loads(linha["entrada"]), "resultado": json.loads(linha["resultado"])}


def listar_cenarios() -> list[dict]:
    with conexao() as con:
        return [_cenario(r) for r in con.execute("SELECT * FROM cenarios ORDER BY id DESC")]


def obter_cenario(cid: int) -> dict | None:
    with conexao() as con:
        r = con.execute("SELECT * FROM cenarios WHERE id = ?", (cid,)).fetchone()
        return _cenario(r) if r else None


def apagar_cenario(cid: int) -> bool:
    with conexao() as con:
        return con.execute("DELETE FROM cenarios WHERE id = ?", (cid,)).rowcount > 0


def salvar_dataset(nome: str, curva: dict, metricas: dict, pontos: list) -> int:
    with conexao() as con:
        cur = con.execute(
            "INSERT INTO datasets (nome, criado_em, curva, metricas) VALUES (?, ?, ?, ?)",
            (nome, _agora(), json.dumps(curva), json.dumps(metricas)))
        con.executemany(
            "INSERT INTO medicoes (dataset_id, velocidade_kmh, consumo_l_100km) VALUES (?, ?, ?)",
            [(cur.lastrowid, v, y) for v, y in pontos])
        return cur.lastrowid


def _dataset(r) -> dict:
    return {"id": r["id"], "nome": r["nome"], "criado_em": r["criado_em"],
            "curva": json.loads(r["curva"]), "metricas": json.loads(r["metricas"])}


def listar_datasets() -> list[dict]:
    with conexao() as con:
        return [_dataset(r) for r in con.execute("SELECT * FROM datasets ORDER BY id DESC")]


def obter_dataset(did) -> dict | None:
    if did is None:
        return None
    with conexao() as con:
        r = con.execute("SELECT * FROM datasets WHERE id = ?", (did,)).fetchone()
        if not r:
            return None
        ds = _dataset(r)
        ds["medicoes"] = [dict(x) for x in con.execute(
            "SELECT velocidade_kmh, consumo_l_100km FROM medicoes WHERE dataset_id = ? ORDER BY id",
            (did,))]
        return ds
