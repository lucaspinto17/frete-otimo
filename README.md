# Frete Ótimo

Sistema web que recomenda a **velocidade de cruzeiro que minimiza o custo variável de uma viagem de caminhão**, respeitando o prazo de entrega, e mostra a justificativa matemática (derivadas, testes e método do intervalo fechado).

Projeto do 2º bimestre de Resolução Diferencial de Problemas (Ciência da Computação, CESUPA, Prof. Pedro Girotto).
Autores: **Lucas do Carmo Pinto, João Paulo Koury de Mendonça e Pedro Antônio de Souza Fernandes Filho**.

![Tela do sistema](docs/figuras/tela_resultado.png)

## O problema

Rodar mais rápido poupa horas de motorista, mas gasta mais diesel. Para uma viagem de `d` km:

```
C(v)   = d · [ P·(a/v + b + c·v²) + h/v + m ]
C'(v)  = d · (2·P·c·v³ − P·a − h) / v²
v*     = ∛( (P·a + h) / (2·P·c) )
C''(v) = 2·d · (P·a + h + P·c·v³) / v³  > 0
```

| Símbolo | Significado | Unidade |
|---|---|---|
| `v` | velocidade de cruzeiro (variável de decisão) | km/h |
| `d` | distância | km |
| `P` | preço do diesel mais o Arla 32 (5% do volume de diesel) | R$/L |
| `a/v + b + c·v²` | consumo de combustível | L/km |
| `h` | custo de uma hora de viagem | R$/h |
| `m` | manutenção e pneus | R$/km |

**Domínio:** `v ∈ [max(v_min, d/t_max), v_max]`, com padrão de 45 a 90 km/h. `t_max` é o maior tempo de direção que cabe no prazo, descontadas as paradas de 30 min que impedem mais de 5,5 h contínuas ao volante.

Caso de referência (800 km, 48,5 t): **v\* = 57,6 km/h**, custo de R$ 4.669,73, ou R$ 212,69 (4,4%) a menos que a 80 km/h. Com prazo de 13 h, a solução vai para a fronteira: **66,7 km/h**.

> A persona (Carla Menezes) é fictícia. Os valores em reais dependem da curva de consumo, que deve ser calibrada com medições do próprio caminhão antes de qualquer decisão real. Veja [Limitações](#limitações).

## Requisitos

- Python 3.10 ou superior (testado com 3.13)
- Navegador atual
- Dependências em `requirements.txt`: FastAPI, Uvicorn, SymPy e Pydantic
- Para testes, experimentos e relatório: `requirements-dev.txt` (pytest, httpx, matplotlib, reportlab)

## Instalação e execução

```bash
git clone <url-do-repositorio> frete-otimo
cd frete-otimo

python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt

uvicorn app.main:app --reload
```

Abra <http://127.0.0.1:8000>. A documentação interativa da API fica em <http://127.0.0.1:8000/docs>.

Variáveis de ambiente opcionais:

| Variável | Padrão | Função |
|---|---|---|
| `FRETE_DB` | `instance/frete.db` | caminho do banco SQLite |
| `FRETE_LOGS` | `logs/` | pasta do arquivo `app.log` |

## Exemplos de uso

### Pela interface

1. Clique em **Calcular velocidade ótima** com os valores de exemplo.
2. Preencha **Prazo total** com `13` e calcule de novo: a recomendação passa para a fronteira do domínio.
3. Em **Medições de consumo**, importe `data/exemplo_importacao.csv`.
4. No campo **Curva de consumo**, escolha **Minhas medições importadas** e calcule.
5. Leia a seção **Como a solução foi escolhida**: função, domínio, derivadas, candidatos e conclusão.

### Pela API

Todos os campos de `entrada` têm valor padrão.

```bash
curl -X POST http://127.0.0.1:8000/api/otimizar \
  -H "Content-Type: application/json" \
  -d '{"entrada": {"nome": "Teste", "distancia_km": 800, "prazo_h": 13}, "salvar": true}'
```

Trecho da resposta (valores arredondados):

```json
{
  "id": 1,
  "resultado": {
    "otimo": {"velocidade": 66.67, "custo_total": 4708.51, "litros": 422.3},
    "situacao": "fronteira_inferior",
    "restricao_ativa": "prazo de entrega"
  }
}
```

| Método e rota | Função |
|---|---|
| `GET /api/saude` | verificação de funcionamento |
| `GET /api/padroes` | valores padrão do formulário |
| `POST /api/otimizar` | calcula e, se `salvar` for verdadeiro, grava o cenário |
| `GET /api/cenarios` | histórico |
| `GET`, `DELETE /api/cenarios/{id}` | consulta ou apaga um cenário |
| `GET /api/exportar.json`, `GET /api/exportar.csv` | exporta os cenários |
| `POST /api/importar` | importa cenários em JSON |
| `GET`, `POST /api/datasets` | lista ou importa medições de consumo |
| `GET /api/datasets/{id}` | medições e curva ajustada |
| `GET /api/datasets/{id}/exportar.csv` | exporta as medições |

Erros de dados ou de modelo (por exemplo, prazo inviável) retornam HTTP 422 com uma mensagem em português.

## Como importar e exportar os dados

### Medições de consumo (CSV)

Colunas `velocidade_kmh` e `consumo_l_100km`, separadas por vírgula ou ponto e vírgula, com **pelo menos 4 velocidades diferentes**:

```csv
velocidade_kmh,consumo_l_100km
40,29.2
50,31.6
60,35.4
70,41.5
80,50.2
```

- **Importar:** botão **Importar CSV** na tela, ou `POST /api/datasets` com `{"nome": "...", "csv": "<conteúdo do arquivo>"}`.
- **Exportar:** `GET /api/datasets/{id}/exportar.csv`.

O sistema ajusta `a/v + b + c·v²` por mínimos quadrados e informa R² e erro percentual médio. Conjuntos em que o consumo não cresce com a velocidade da forma esperada (`c ≤ 0`) são recusados.

### Cenários (JSON e CSV)

- **Exportar:** botões **Exportar CSV** (entradas e resultados, para planilha) e **Exportar JSON** (entradas, para reimportar).
- **Importar:** botão **Importar JSON**, ou:

```bash
curl http://127.0.0.1:8000/api/exportar.json -o cenarios.json
curl -X POST http://127.0.0.1:8000/api/importar \
  -H "Content-Type: application/json" --data-binary @cenarios.json
```

Os resultados são recalculados na importação. Se um cenário falhar, nenhum é gravado. Um cenário que usa medições próprias depende de existir, no banco de destino, o conjunto com o mesmo `dataset_id`.

## Como reproduzir os experimentos com SymPy

```bash
pip install -r requirements-dev.txt
python scripts/reproduzir.py                                   # docs/resultados.json e gráficos
python scripts/gerar_relatorio.py "Aluno 1" "Aluno 2"          # docs/relatorio.pdf
pytest                                                         # testes
```

`scripts/reproduzir.py` executa: verificação do ótimo por três métodos (fórmula fechada, `sympy.nsolve` e busca exaustiva), comparação com velocidades de referência, cenários, sensibilidade, robustez entre curvas, ajuste e validação cruzada com dados medidos.

As capturas de tela em `docs/figuras/tela_*.png` não são geradas por esse script.

Versão mínima para conferir a matemática em um terminal Python:

```python
import sympy as sp

v, d, P, h, a, c, b, m = sp.symbols("v d P h a c b m", positive=True)
C = d * (P * (a / v + b + c * v**2) + h / v + m)
d1 = sp.factor(sp.diff(C, v))
d2 = sp.simplify(sp.diff(C, v, 2))
critico = sp.solve(sp.numer(sp.together(d1)), v)
print(d1, d2, critico, sep="\n")
```

## Estrutura dos arquivos

```
app/
  main.py         API, logs e tratamento de erros
  schemas.py      validação das entradas
  servico.py      recomendação, comparação, sensibilidade e robustez
  otimizacao.py   função objetivo, derivadas (SymPy) e intervalo fechado
  consumo.py      curvas de consumo, mínimos quadrados e leitura de CSV
  parametros.py   parâmetros e suas fontes
  banco.py        persistência em SQLite
static/           front end (HTML, CSS e JavaScript, sem dependências externas)
data/             medições publicadas e CSV de exemplo
scripts/          reprodução dos experimentos e geração do relatório
tests/            testes do modelo e da API
docs/             relatório, resultados e figuras
instance/         banco SQLite (criado na execução; fora do Git)
logs/             app.log com rotação (criado na execução; fora do Git)
```

## Estrutura do banco (SQLite)

| Tabela | Colunas | Conteúdo |
|---|---|---|
| `cenarios` | `id`, `nome`, `criado_em`, `entrada`, `resultado` | dados informados e recomendação (JSON) |
| `datasets` | `id`, `nome`, `criado_em`, `curva`, `metricas` | curva ajustada e qualidade do ajuste (JSON) |
| `medicoes` | `id`, `dataset_id`, `velocidade_kmh`, `consumo_l_100km` | pontos de cada conjunto |

`medicoes.dataset_id` referencia `datasets.id` com exclusão em cascata. Datas são gravadas em UTC.

## Dados e validação

| Arquivo | Origem | Uso |
|---|---|---|
| `data/consumo_ildarkhanov_2019.csv` | Ildarkhanov (2019), caminhões KAMAZ-5320, 40 a 80 km/h | ajuste e validação da forma da curva |
| `data/consumo_rehder_2023.csv` | Rehder e Rehder (2023) | segunda referência, só como indício |
| `data/exemplo_importacao.csv` | pontos do conjunto articulado de Ildarkhanov | demonstração da importação |

Conjunto articulado: R² de 0,959 e erro médio de 4,0%. A forma da curva da literatura, calibrada só no nível, erra 12,4% nesses dados.

## Limitações

- Não há medições do caminhão da persona; as usadas são de um veículo antigo e menor.
- Trecho plano, velocidade constante, sem trânsito e com massa constante.
- O custo do tempo é proporcional às horas, o que só vale se o tempo poupado tiver uso.
- O ótimo depende bastante da curva: 57,6 km/h com a da literatura e 46,7 km/h com a medida.
- Descanso diário do motorista, pedágios, seguros, tributos e margem ficam fora do cálculo.
- Rodar bem abaixo do fluxo pode afetar a segurança; o modelo não mede esse risco.
- O sistema não tem autenticação: é um protótipo para uso local.

## Referências

1. Bektaş, T.; Laporte, G. (2011). The pollution-routing problem. *Transportation Research Part B*, 45(8), 1232–1250. [Registro](https://eprints.soton.ac.uk/178007)
2. Demir, E.; Bektaş, T.; Laporte, G. (2012). An adaptive large neighborhood search heuristic for the Pollution-Routing Problem. *EJOR*, 223(2), 346–359. [Registro](https://econpapers.repec.org/RePEc:eee:ejores:v:223:y:2012:i:2:p:346-359)
3. Kramer, R. et al. (2014). A matheuristic approach for the Pollution-Routing Problem. [arXiv:1404.4895](https://arxiv.org/pdf/1404.4895)
4. Moradi, P.; Arts, J.; Velázquez-Martínez, J. C. Load asymptotics and dynamic speed optimization for the greenest path problem. [arXiv:2306.01687](https://arxiv.org/pdf/2306.01687)
5. [ANTT, Portarias SUROC nº 20 e nº 22 de 2026](https://anttlegis.antt.gov.br/action/TematicaAction.php?acao=abrirVinculos&cotematica=15910512&cod_menu=8719&cod_modulo=421)
6. [Preço do diesel S10 em novembro de 2026 (ANP, via Canal Rural)](https://www.canalrural.com.br/economia/diesel-s-10-recua-08-em-novembro-mostra-anp/)
7. Código de Trânsito Brasileiro, [art. 61](https://www.legjur.com/legislacao/art/LEI_00095031997-61), [art. 62](https://garagem360.com.br/?p=185929) e [art. 67-C](https://ctbdigital.com.br/artigo/art67/)
8. Ildarkhanov, R. (2019). [The calculation of the fuel cost for a car](https://pp.bme.hu/tr/article/download/10553/7984/34825). *Periodica Polytechnica Transportation Engineering*, 47(4), 277–282.
9. Rehder, H.; Rehder, G. P. (2023). [Development of trucks fuel consumption testing methodology on flat horizontal roads using a towing trailer with electromagnetic brake](https://pdf.blucher.com.br/engineeringproceedings/simea2023/PAP48.pdf). SIMEA 2023.

## Licença

[MIT](LICENSE).
