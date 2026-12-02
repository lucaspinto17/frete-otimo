from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .parametros import ANTT, PRECO_DIESEL, manutencao_pneus_km


class Entrada(BaseModel):
    """Dados informados pela persona. Os padrões vêm da ANTT e da ANP (ver parametros.py)."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    nome: str = Field("Cenário sem nome", min_length=1, max_length=80)
    distancia_km: float = Field(800, gt=0, le=10000)
    massa_total_kg: float = Field(48500, ge=5000, le=80000)
    preco_diesel: float = Field(PRECO_DIESEL, gt=0, le=50)
    preco_arla: float = Field(ANTT["preco_arla"], ge=0, le=50)
    fonte_curva: Literal["literatura", "medida", "dataset"] = "literatura"
    dataset_id: int | None = None
    rendimento_km_l: float = Field(ANTT["rendimento_km_l"], gt=0.5, le=15)
    v_referencia: float = Field(ANTT["velocidade_media"], ge=20, le=100)
    salario: float = Field(ANTT["salario"], ge=0, le=100000)
    encargos_pct: float = Field(ANTT["encargos"] * 100, ge=0, le=300)
    diaria_mes: float = Field(ANTT["diaria_mes"], ge=0, le=100000)
    horas_mes: float = Field(ANTT["horas_mes"], gt=0, le=744)
    outros_custos_hora: float = Field(0, ge=0, le=10000)
    custo_km: float = Field(round(manutencao_pneus_km(), 4), ge=0, le=100)
    v_min: float = Field(45, ge=10, le=120)
    v_max: float = Field(90, ge=20, le=130)
    prazo_h: float | None = Field(None, gt=0, le=1000)
    v_atual: float = Field(80, ge=10, le=130)
    viagens_mes: int = Field(8, ge=0, le=200)

    @model_validator(mode="after")
    def coerencia(self):
        if self.v_min >= self.v_max:
            raise ValueError("A velocidade mínima deve ser menor que a máxima.")
        if self.fonte_curva == "dataset" and self.dataset_id is None:
            raise ValueError("Selecione um conjunto de medições importado.")
        return self


class Pedido(BaseModel):
    entrada: Entrada
    salvar: bool = True


class NovoDataset(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    csv: str = Field(min_length=1, max_length=200_000)


class Importacao(BaseModel):
    cenarios: list[Entrada] = Field(min_length=1, max_length=100)
