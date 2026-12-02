"""Parâmetros padrão e suas fontes. Todos podem ser alterados pelo usuário."""

# Modelo de consumo (CMEM simplificado)
# Combustível e eficiências: Kramer et al. (2014), Tabela 4, a partir de Demir et al. (2012).
# Veículo pesado (k, N, D, Cd, área, Cr): Moradi et al. (arXiv 2306.01687), Tabela 4, coluna HDD.
CMEM_PESADO = {
    "xi": 1.0,        # razão combustível/ar
    "kappa": 44.0,    # poder calorífico do diesel (kJ/g)
    "psi": 737.0,     # conversão g/L
    "k": 0.15,        # atrito do motor (kJ/rev/L)
    "N": 30.0,        # rotação do motor (rev/s)
    "D": 10.5,        # cilindrada (L)
    "Cd": 0.9,        # arrasto aerodinâmico
    "rho": 1.2041,    # densidade do ar (kg/m³)
    "area": 10.0,     # área frontal (m²)
    "Cr": 0.01,       # resistência ao rolamento
    "g": 9.81,
    "eta_tf": 0.4,    # eficiência da transmissão
    "eta": 0.9,       # parâmetro de eficiência do motor diesel
}

# ANTT, Portaria SUROC nº 20/2026 (alterada pela nº 22/2026), composição de 6 eixos
ANTT = {
    "salario": 3105.56,
    "encargos": 0.9675,
    "diaria_mes": 3210.18,
    "horas_mes": 181.0,
    "rendimento_km_l": 2.0,
    "velocidade_media": 55.0,
    "preco_arla": 3.68,
    "rendimento_arla_km_l": 40.0,
    "manutencao_km": 0.5393,
    "pneu_dir_preco": 2653.34,
    "pneu_tras_preco": 3005.03,
    "recapagem": 870.24,
    "pneus_dir": 2,
    "pneus_tras": 20,
    "vida_dir_km": 100000,
    "vida_tras_km": 130000,
    "valor_cavalo": 842142.59,
    "valor_implemento": 158719.80,
    "fracao_revenda": 0.461,
    "vida_meses": 84,
}

# ANP, média nacional do diesel S10 em novembro/2026 (divulgada em 27/11/2026)
PRECO_DIESEL = 7.25


def custo_hora_motorista() -> float:
    a = ANTT
    return (a["salario"] * (1 + a["encargos"]) + a["diaria_mes"]) / a["horas_mes"]


def depreciacao_hora() -> float:
    a = ANTT
    valor = a["valor_cavalo"] + a["valor_implemento"]
    return valor * (1 - a["fracao_revenda"]) / a["vida_meses"] / a["horas_mes"]


def manutencao_pneus_km() -> float:
    a = ANTT
    dianteiros = a["pneus_dir"] * a["pneu_dir_preco"] / a["vida_dir_km"]
    traseiros = a["pneus_tras"] * (a["pneu_tras_preco"] + a["recapagem"]) / a["vida_tras_km"]
    return a["manutencao_km"] + dianteiros + traseiros
