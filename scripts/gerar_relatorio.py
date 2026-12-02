"""Gera docs/relatorio.pdf a partir de docs/resultados.json.

    python scripts/reproduzir.py
    python scripts/gerar_relatorio.py "Nome do aluno 1" "Nome do aluno 2"
"""
import json
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

RAIZ = Path(__file__).resolve().parent.parent
DOCS, FIG = RAIZ / "docs", RAIZ / "docs" / "figuras"
R = json.loads((DOCS / "resultados.json").read_text(encoding="utf-8"))
ALUNOS = " e ".join(sys.argv[1:3]) or "Lucas do Carmo Pinto, João Paulo Koury de Mendonça e Pedro Antônio de Souza Fernandes Filho"

# Fonte com suporte a acentos e símbolos matemáticos (acompanha o matplotlib)
import matplotlib
PASTA = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
for nome, arq in [("DV", "DejaVuSerif"), ("DV-B", "DejaVuSerif-Bold"),
                  ("DV-I", "DejaVuSerif-Italic"), ("DV-BI", "DejaVuSerif-BoldItalic"),
                  ("DM", "DejaVuSansMono")]:
    pdfmetrics.registerFont(TTFont(nome, str(PASTA / f"{arq}.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")

VERDE = colors.HexColor("#0f5c46")
P = ParagraphStyle("p", fontName="DV", fontSize=9.6, leading=14.4, alignment=TA_JUSTIFY,
                   spaceAfter=6)
H1 = ParagraphStyle("h1", parent=P, fontName="DV-B", fontSize=12.5, leading=16, textColor=VERDE,
                    spaceBefore=10, spaceAfter=6, alignment=0, keepWithNext=1)
H2 = ParagraphStyle("h2", parent=H1, fontSize=10.5, spaceBefore=5)
TIT = ParagraphStyle("t", parent=H1, fontSize=18, leading=23, spaceBefore=0)
EQ = ParagraphStyle("eq", parent=P, fontName="DM", fontSize=9, leading=14, leftIndent=18,
                    alignment=0, backColor=colors.HexColor("#f2f4f2"), borderPadding=5,
                    spaceBefore=6, spaceAfter=11)
CEL = ParagraphStyle("c", parent=P, fontSize=8.2, leading=10.5, alignment=0, spaceAfter=0)
LEG = ParagraphStyle("l", parent=CEL, fontName="DV-I", spaceBefore=3, spaceAfter=9)
LARG = A4[0] - 4.4 * cm


def n(x, c=1):
    s = f"{x:,.{c}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def rs(x, c=2):
    return "R$ " + n(x, c)


def p(t):
    return Paragraph(t, P)


def eq(*linhas):
    return Paragraph("<br/>".join(x.replace(" ", "&nbsp;") for x in linhas), EQ)


def itens(*t):
    return [Paragraph(x, ParagraphStyle("i", parent=P, leftIndent=14, bulletIndent=3,
                                        spaceAfter=3), bulletText="•") for x in t]


def tab(legenda, dados, larguras):
    cel = [[Paragraph(f"<b>{c}</b>" if i == 0 else str(c), CEL) for c in l]
           for i, l in enumerate(dados)]
    t = Table(cel, colWidths=[w * LARG for w in larguras], repeatRows=1)
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, VERDE), ("LINEBELOW", (0, 0), (-1, 0), 0.8, VERDE),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, VERDE),
        ("LINEBELOW", (0, 1), (-1, -2), 0.25, colors.HexColor("#d5dad7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return KeepTogether([t, Paragraph(legenda, LEG)])


def fig(arq, legenda, frac=0.92):
    img = Image(str(FIG / arq))
    k = frac * LARG / img.imageWidth
    img.drawWidth, img.drawHeight = img.imageWidth * k, img.imageHeight * k
    return KeepTogether([img, Paragraph(legenda, LEG)])


def rodape(c, d):
    c.setFont("DV", 7.5)
    c.setFillColor(colors.HexColor("#5d6a64"))
    c.drawString(2.2 * cm, 1.2 * cm, "Frete Ótimo · Resolução Diferencial de Problemas · CESUPA")
    c.drawRightString(A4[0] - 2.2 * cm, 1.2 * cm, str(d.page))


B, C = R["base"], R["base"]["coef"]
PZ, CEN, X, VAL = R["prazo13"], R["cenarios"], R["cruzada"], R["validacao"]
A = VAL["articulado"]
cand = {c["tipo"]: c for c in B["candidatos"]}

S = []
S += [Paragraph("Frete Ótimo: velocidade de cruzeiro que minimiza o custo de uma viagem "
                "de caminhão", TIT),
      p(f"Centro Universitário do Estado do Pará · Ciência da Computação<br/>"
        f"Disciplina: Resolução Diferencial de Problemas · Prof. Pedro Girotto<br/>"
        f"Projeto do 2º bimestre · {ALUNOS} · Belém, 2026")]
S += [Paragraph("Resumo", H1), p(
    "Dirigir mais rápido reduz o custo do tempo, mas aumenta o consumo de diesel. Modelamos o "
    "custo variável de uma viagem em função da velocidade, aplicamos os testes da primeira e da "
    "segunda derivada e implementamos um sistema web que recomenda a velocidade ótima. No caso "
    f"de referência (800 km, 48,5 t), o ótimo é <b>{n(B['v'])} km/h</b>, com custo de "
    f"{rs(B['custo'])}, {rs(B['economia'])} ({n(B['economia_pct'])}%) abaixo do custo a "
    f"80 km/h, em troca de {n(B['horas_totais'] - 10.5)} h a mais de viagem. A validação mostra "
    "que a forma da curva de consumo é a principal fonte de incerteza: com uma curva ajustada a "
    f"medições publicadas, o ótimo cai para {n(X['v_med'])} km/h.")]

S += [Paragraph("1. Contexto e artigos de referência", H1), p(
    "O artigo-base é <i>The Pollution-Routing Problem</i>, de Bektaş e Laporte (2011) [1], que "
    "inclui no roteamento de veículos o consumo de combustível, as emissões e o tempo do "
    "motorista, todos dependentes da velocidade. Demir, Bektaş e Laporte (2012) [2] propõem uma "
    "heurística para esse problema, que também define a velocidade em cada trecho. Kramer et "
    "al. (2014) [3] publicam os parâmetros do modelo de consumo CMEM adotado nessa linha e a "
    "velocidade ótima em forma fechada; Moradi et al. [4] apresentam parâmetros para um caminhão "
    "pesado e chegam a uma raiz cúbica da mesma natureza."), p(
    "<b>Recorte.</b> Os artigos tratam de rotas com vários clientes. Aqui isolamos uma decisão: "
    "para um trecho rodoviário já escolhido, qual velocidade de cruzeiro minimiza o custo "
    "variável? Roteirização, trânsito, relevo e escolha do veículo ficam fora do escopo.")]

S += [Paragraph("2. Persona, dor e métricas de sucesso", H1), p(
    "<b>Carla Menezes</b> é uma persona fictícia: 42 anos, gestora de frota de uma pequena "
    "transportadora de Belém, com carretas de 6 eixos. O trajeto de exemplo tem 800 km e se "
    "repete 8 vezes por mês."), p(
    "<b>Dor.</b> A velocidade é decidida pelo hábito (cerca de 80 km/h). Carla sabe que o diesel "
    "pesa no orçamento, mas não sabe quanto custa andar mais rápido, quanto vale uma hora "
    "poupada, nem qual é a menor velocidade que ainda cumpre o prazo."),
    tab("Tabela 1. Métricas de sucesso e resultado no protótipo.", [
        ["Métrica", "Meta", "Resultado no caso de referência"],
        ["Redução do custo variável frente a 80 km/h", "≥ 3%",
         f"{n(B['economia_pct'])}% (sem prazo); {n(PZ['economia_pct'])}% (prazo de 13 h)"],
        ["Cumprimento do prazo informado", "100% das recomendações",
         "restrição no domínio; prazo inviável é recusado"],
        ["Tempo para decidir", "< 1 min", "cálculo em menos de 1 s, com valores padrão"],
        ["Recomendação explicável", "justificativa na tela",
         "seção “Como a solução foi escolhida”"]], [0.38, 0.22, 0.40]),
    p(f"<b>Impacto esperado.</b> Em 8 viagens, a economia calculada é de "
      f"{rs(8 * B['economia'])} por mês no caso sem prazo, antes de considerar efeitos que o "
      "modelo não mede, como segurança e desgaste. É uma estimativa de modelo, não um resultado "
      "observado em campo.")]

S += [Paragraph("3. Modelagem matemática", H1), Paragraph("3.1 Variável e função objetivo", H2),
      p("A variável de decisão é a velocidade de cruzeiro <i>v</i> (km/h). O consumo por "
        "quilômetro (L/km) é a soma de três efeitos: perdas do motor, que pesam mais quanto "
        "maior o tempo de viagem; resistência ao rolamento; e arrasto aerodinâmico."),
      eq("f(v) = a/v + b + c·v²"),
      p("O custo variável de uma viagem de <i>d</i> km é:"),
      eq("C(v) = d · [ P·f(v) + h/v + m ]"),
      p("em que <i>P</i> é o preço do diesel mais o Arla 32 (R$/L), <i>h</i> o custo de uma hora "
        "de viagem (R$/h) e <i>m</i> o custo de manutenção e pneus (R$/km).")]
S += [Paragraph("3.2 Parâmetros", H2), p(
    "Do CMEM [2, 3], com λ = ξ/(κψ), γ = 1/(1000·η<sub>tf</sub>·η) e β = ½·C<sub>d</sub>·ρ·A, "
    "o consumo por metro, com velocidade em m/s, é λ(kND/v + γ·g·C<sub>r</sub>·M + γβv²). A "
    "conversão para L/km e km/h fornece <i>a</i>, <i>b</i> e <i>c</i>. Usamos k = 0,15, "
    "N = 30 rev/s, D = 10,5 L, C<sub>d</sub> = 0,9, A = 10 m², C<sub>r</sub> = 0,01 (caminhão "
    "pesado [4]); ξ = 1, κ = 44 kJ/g, ψ = 737 g/L, η<sub>tf</sub> = 0,4, η = 0,9, "
    "ρ = 1,2041 kg/m³ [3]; M = 48.500 kg. Como esses parâmetros não são do caminhão da persona, "
    "multiplicamos a curva por um fator que reproduz o rendimento informado: 2,0 km/L a "
    "55 km/h [5]. O fator ajusta o nível do consumo e preserva a forma."),
    tab("Tabela 2. Valores do caso de referência.", [
        ["Símbolo", "Valor", "Origem"],
        ["d", "800 km", "exemplo da persona (editável)"],
        ["P", f"{rs(C['P'], 3)}/L",
         "diesel S10 a R$ 7,25 [6] + 0,05 L de Arla a R$ 3,68 [5]"],
        ["h", f"{rs(C['h'])}/h",
         "(3.105,56 × 1,9675 + 3.210,18) / 181 h [5]: salário, encargos e diárias"],
        ["m", f"{rs(C['m'], 4)}/km", "manutenção e pneus, 6 eixos [5]"],
        ["a", n(C["a"], 4) + " L/h", "CMEM calibrado"],
        ["b", n(C["b"], 5) + " L/km", "CMEM calibrado"],
        ["c", f"{C['c']:.4e}".replace(".", ",") + " L·h²/km³", "CMEM calibrado"]],
        [0.11, 0.26, 0.63])]
S += [Paragraph("3.3 Domínio, restrições e hipóteses", H2),
      eq("v ∈ [v_inf, v_sup]", "v_inf = max(45, d / t_max)      v_sup = 90"),
      p("O teto de 90 km/h é o limite do Código de Trânsito Brasileiro para caminhões em "
        "rodovia sem sinalização específica, e 45 km/h corresponde à metade dessa máxima "
        "(arts. 61 e 62) [7]. Havendo prazo <i>T</i>, o maior tempo de direção t<sub>max</sub> "
        "satisfaz t + 0,5·N(t) ≤ T, em que N(t) = máx(0, ⌈t/5,5⌉ − 1) conta paradas de 30 min "
        "que impedem mais de 5,5 h contínuas ao volante (art. 67-C) [7]. A sinalização da via "
        "prevalece e pode ser informada no sistema.")]
S += itens(
    "Trecho plano, velocidade constante e sem congestionamento.",
    "Massa constante na viagem; carga e descarga não dependem de <i>v</i>.",
    "O custo do tempo é proporcional às horas: uma hora poupada tem valor <i>h</i>.",
    "Manutenção e pneus por km não dependem da velocidade.",
    "As paradas entram no prazo, mas não no custo; o descanso diário não é modelado.")

d1, d2 = cand["ponto crítico"], None
S += [Paragraph("4. Derivadas, testes e solução", H1), Paragraph("4.1 Primeira derivada", H2),
      eq("C'(v) = d · [ P·(−a/v² + 2c·v) − h/v² ]",
         "      = d · (2Pc·v³ − Pa − h) / v²"),
      p("Como d &gt; 0 e v² &gt; 0, o sinal de C' é o do numerador. Igualando a zero:"),
      eq("v* = ∛( (Pa + h) / (2Pc) )",
         f"   = ∛( {n(C['P'] * C['a'] + C['h'], 4)} / {n(2 * C['P'] * C['c'], 8)} )",
         f"   = {n(B['critico'], 3)} km/h"),
      p("<b>Teste da primeira derivada:</b> para v &lt; v*, C'(v) &lt; 0 (o custo decresce); para "
        "v &gt; v*, C'(v) &gt; 0 (o custo cresce). Logo, v* é um ponto de mínimo."),
      fig("derivada.png", "Figura 1. Mudança de sinal de C'(v) em v*.", 0.82),
      Paragraph("4.2 Segunda derivada", H2),
      eq("C''(v) = 2d · (Pa + h + Pc·v³) / v³"),
      p(f"<b>Teste da segunda derivada:</b> C''(v*) = {n(d1['d2'], 4)} &gt; 0, mínimo local. "
        "Além disso, com c &gt; 0 e Pa + h &gt; 0, C''(v) &gt; 0 em todo v &gt; 0: a função é "
        "estritamente convexa e o mínimo é global e único."),
      Paragraph("4.3 Intervalo fechado", H2),
      p("C é contínua em [v<sub>inf</sub>, v<sub>sup</sub>], então o mínimo absoluto está em um "
        "ponto crítico interior ou em um extremo (Teorema do Valor Extremo). Pela convexidade, "
        "a solução é v* limitado ao intervalo: se v* &lt; v<sub>inf</sub>, C é crescente e a "
        "resposta é v<sub>inf</sub>; se v* &gt; v<sub>sup</sub>, é v<sub>sup</sub>.")]
linhas = [["Candidato", "v (km/h)", "C(v)", "C'(v)", "C''(v)"]]
for c in B["candidatos"]:
    dd = 0 if abs(c["d1"]) < 5e-4 else c["d1"]
    linhas.append([c["tipo"], n(c["velocidade"], 2), rs(c["custo"]), n(dd, 3), n(c["d2"], 4)])
S += [tab(f"Tabela 3. Sem prazo, o mínimo é o ponto crítico ({n(B['v'])} km/h).", linhas,
          [0.28, 0.16, 0.22, 0.17, 0.17]),
      p(f"<b>Com prazo de 13 h</b>, restam 12 h de direção (2 paradas), e v<sub>inf</sub> = "
        f"800/12 = {n(PZ['v'])} km/h. Como v* fica abaixo desse limite e C'(v<sub>inf</sub>) = "
        f"{n(PZ['candidatos'][0]['d1'], 2)} &gt; 0, a solução está na <b>fronteira</b>: "
        f"{n(PZ['v'])} km/h, custo de {rs(PZ['custo'])}. A derivada não se anula ali; é a "
        "restrição que define a decisão."),
      fig("custo.png", "Figura 2. Custo da viagem, ótimo, solução com prazo e prática atual.",
          0.88),
      Paragraph("4.4 Reprodução com SymPy", H2),
      eq("v,d,P,h,a,c,b,m = symbols('v d P h a c b m')",
         "C  = d*(P*(a/v + b + c*v**2) + h/v + m)",
         "d1 = factor(diff(C, v));  d2 = simplify(diff(C, v, 2))",
         "solve(together(d1/d).as_numer_denom()[0], v)")]

V = R["verificacao"]
S += [Paragraph("5. Sistema desenvolvido", H1), p(
    "O front end (HTML, CSS e JavaScript sem bibliotecas externas) envia os dados a uma API "
    "FastAPI. O back end monta a curva de consumo, deriva a função com SymPy, aplica o método "
    "do intervalo fechado e grava entrada e resultado em SQLite."),
    tab("Tabela 4. Requisitos e como foram atendidos.", [
        ["Requisito", "Implementação"],
        ["Entrada de dados", "formulário com valores padrão; prazo opcional"],
        ["Cálculo", "SymPy para derivadas, ponto crítico, elasticidades e mínimos quadrados"],
        ["Saída", "recomendação, custo, litros, duração, gráfico, comparação e sensibilidade"],
        ["Justificativa", "seção “Como a solução foi escolhida”, com candidatos e derivadas"],
        ["Persistência", "tabelas cenarios, datasets e medicoes (SQLite)"],
        ["Importação e exportação", "CSV de medições; cenários em CSV e JSON"],
        ["Erros e registros", "validação Pydantic, mensagens em português, log rotativo"],
        ["Testes", "pytest: matemática, restrições, ajuste e API"]], [0.27, 0.73]),
    fig("tela_recomendacao.png", "Figura 3. Tela do protótipo: recomendação do caso de "
        "referência.", 0.7),
    fig("tela_justificativa.png", "Figura 4. Seção “Como a solução foi escolhida”.", 0.63)]

S += [Paragraph("6. Resultados e validação", H1),
      Paragraph("6.1 Verificação da solução", H2),
      p(f"Três métodos independentes concordam: fórmula fechada {n(V['analitico'], 4)} km/h; "
        f"solução numérica (nsolve) {n(V['nsolve'], 4)} km/h; busca exaustiva com passo de "
        f"0,001 km/h, {n(V['grade'], 3)} km/h. As constantes do código também reproduzem os "
        "coeficientes w1, w2 e w4 publicados em [3] quando usamos o veículo daquele artigo."),
      tab("Tabela 5. Comparação com velocidades de referência (800 km).", [
          ["Referência", "v (km/h)", "Custo", "Diesel (L)", "Duração (h)"]] + [
          [r["nome"], n(r["v"]), rs(r["custo"]), n(r["litros"], 0), n(r["horas"])]
          for r in R["referencias"]], [0.34, 0.14, 0.22, 0.15, 0.15]),
      p("Entre 55 e 58 km/h a curva é quase plana: pequenas diferenças de velocidade perto do "
        "ótimo custam pouco, o que dá folga operacional ao motorista."),
      Paragraph("6.2 Dados medidos", H2), p(
          "Ildarkhanov (2019) [8] publica consumos medidos de dois caminhões KAMAZ-5320, "
          "sozinhos (15,8 t) e com reboque (26,8 t), de 40 a 80 km/h em asfalto "
          "(C<sub>r</sub> = 0,018). São dados reais, mas de um veículo antigo e menor que o da "
          "persona. Ajustamos a/v + b + c·v² por mínimos quadrados (∂S/∂a = ∂S/∂b = ∂S/∂c = 0, "
          "resolvidas com SymPy) e comparamos com a forma da literatura, calibrando só o nível."),
      tab("Tabela 6. Conjunto articulado: média das duas unidades (L/100 km).", [
          ["v (km/h)", "Medido", "Ajuste", "Literatura calibrada"]] + [
          [n(t["v"], 0), n(t["medido"]), n(t["ajuste"]), n(t["literatura"])]
          for t in A["tabela"]], [0.2, 0.25, 0.25, 0.30]),
      fig("validacao.png", "Figura 5. Medições [8] e curvas.", 0.82),
      p(f"No articulado, o ajuste tem R² = {n(A['r2'], 3)} e erro médio de "
        f"{n(A['mape_pct'])}% (10 pontos); no rígido, R² = {n(VAL['rigido']['r2'], 3)} e erro "
        f"de {n(VAL['rigido']['mape_pct'])}%, pela diferença entre as duas unidades. A forma da "
        f"literatura erra {n(A['mape_lit'])}% e {n(VAL['rigido']['mape_lit'])}%, "
        "respectivamente: <b>ela subestima o quanto o consumo cresce com a velocidade</b> nesses "
        "veículos. Retirando uma velocidade de cada vez e prevendo-a, o maior erro no "
        f"articulado é {n(max(abs(f['erro_pct']) for f in A['fora']))}%, no extremo de "
        "40 km/h. O termo <i>b</i> ajustado ficou ligeiramente negativo, sem sentido físico "
        "isolado: o ajuste é empírico e válido só na faixa medida."),
      p(f"Como segunda referência, Rehder e Rehder (2023) [9] mediram, com um cavalo de 440 cv "
        "e um reboque de arrasto, 0,507 L/km a no máximo 60 km/h e 0,625 L/km a no máximo "
        f"78 km/h: razão de {n(R['rehder']['medido'], 3)}. A literatura prevê "
        f"{n(R['rehder']['literatura'], 3)} e a curva ajustada, "
        f"{n(R['rehder']['medida'], 3)}. A medição fica entre as duas. O teste é curto "
        "(4 km por condição) e inclui acelerações, portanto serve apenas de indício.")]

S += [Paragraph("6.3 Cenários e sensibilidade", H2),
      tab("Tabela 7. Cenários, comparados com 80 km/h na mesma curva.", [
          ["Cenário", "v* (km/h)", "Custo", "Economia", "Duração (h)"]] + [
          [c["nome"], n(c["v"]), rs(c["custo"]), f"{rs(c['economia'])} ({n(c['economia_pct'])}%)",
           n(c["horas_totais"])] for c in CEN], [0.34, 0.11, 0.17, 0.25, 0.13])]
sens = [["Variação de 20%", "v* (km/h)", "Perda se mantiver v* original"]]
for s in B["sens"]["cenarios"]:
    sens.append([f"{s['parametro']} {'+' if s['variacao_pct'] > 0 else '−'}20%",
                 n(s["velocidade"]), rs(s["perda_se_manter"])])
E = B["sens"]["elasticidades_ponto_critico"]
S += [tab("Tabela 8. Sensibilidade do cenário A.", sens, [0.45, 0.2, 0.35]),
      p("Derivando v* com SymPy, obtemos as elasticidades (variação percentual de v* para 1% "
        f"no parâmetro): preço {n(E['P'], 3)}; custo da hora +{n(E['h'], 3)}; coeficiente c "
        f"{n(E['c'], 3)}; distância {n(E['d'], 0)}. O ótimo não depende da distância, que "
        "apenas multiplica o custo. Diesel mais caro pede velocidade menor; tempo mais caro, "
        "maior."),
      fig("sensibilidade.png", "Figura 6. Velocidade ótima em função do custo do tempo.", 0.72),
      p(f"<b>Interpretação.</b> Na curva da literatura, 80 km/h só seria a escolha ótima se "
        f"cada hora valesse {rs(R['h_para_80'])}, cerca de {n(R['h_para_80'] / C['h'])} vezes o "
        "custo do motorista. Se o tempo poupado gera outro frete, <i>h</i> sobe e a velocidade "
        "recomendada também. No cenário C, com a depreciação somada ao custo da hora, a "
        f"economia cai para {n(CEN[2]['economia_pct'])}% e não atinge a meta de 3% da "
        "persona."),
      p(f"<b>Robustez.</b> Se a curva verdadeira fosse a medida, usar {n(X['v_lit'])} km/h "
        f"custaria {rs(X['perda_lit_se_medida'])} a mais que o ótimo dela, mas ainda "
        f"{rs(X['economia_vs80_se_medida'])} a menos que 80 km/h. No caso inverso, usar "
        f"{n(X['v_med'])} km/h custaria {rs(X['perda_med_se_lit'])} a mais. As duas curvas "
        "concordam em reduzir a velocidade, mas discordam bastante sobre o tamanho do ganho "
        f"(a 80 km/h, preveem {n(X['kml80_lit'], 2)} e {n(X['kml80_med'], 2)} km/L). "
        f"Trocando as eficiências para 0,45 e 0,45, o ótimo da literatura passa a "
        f"{n(R['eficiencias_045'])} km/h.")]

S += [Paragraph("7. Limitações", H1)]
S += itens(
    "Não há medições do caminhão da persona; as medições usadas são publicadas, de outros "
    "veículos. Antes de adotar a recomendação, é preciso medir consumo em pelo menos 4 "
    "velocidades e importar o CSV.",
    "Relevo, vento, trânsito, paradas, trocas de marcha e pavimento não são modelados.",
    "Rodar muito abaixo do fluxo pode afetar a segurança e as ultrapassagens; o modelo não "
    "mede esse risco.",
    "O custo do tempo é linear. Na prática, salários são fixos no mês e uma hora poupada só vale "
    "dinheiro se for aproveitada.",
    "O prazo ignora o descanso diário; viagens longas exigem planejamento da jornada.",
    "O custo calculado é variável: não inclui pedágios, depreciação (salvo se informada como "
    "custo por hora), seguros, tributos ou margem. Não é um cálculo de preço de frete.")
S += [Paragraph("8. Trabalhos futuros", H1)]
S += itens(
    "Coletar telemetria (OBD ou CAN) para calibrar a curva por veículo e por trecho.",
    "Dividir a rota em segmentos com inclinação, carga e limite próprios e otimizar um vetor de "
    "velocidades (derivadas parciais e multiplicadores de Lagrange para o prazo).",
    "Incluir jornada com pernoite, janelas de entrega, risco de atraso e emissões de CO2.",
    "Testar em campo, comparando viagens com e sem a recomendação.")
S += [Paragraph("9. Conclusão", H1), p(
    "O problema reduz-se a uma função convexa de uma variável, o que permite justificar a "
    "decisão com os critérios das derivadas: um ponto crítico em forma fechada quando a "
    "restrição não atua e a fronteira do domínio quando o prazo é apertado. Para o caso de "
    f"referência, recomendamos {n(B['v'])} km/h sem prazo e {n(PZ['v'])} km/h com prazo de "
    "13 h, condicionando os valores em reais à calibração com dados do próprio caminhão.")]

REF = [
    "BEKTAŞ, T.; LAPORTE, G. The pollution-routing problem. <i>Transportation Research Part "
    "B</i>, v. 45, n. 8, p. 1232-1250, 2011. doi:10.1016/j.trb.2011.02.004.",
    "DEMIR, E.; BEKTAŞ, T.; LAPORTE, G. An adaptive large neighborhood search heuristic for the "
    "Pollution-Routing Problem. <i>European Journal of Operational Research</i>, v. 223, n. 2, "
    "p. 346-359, 2012. doi:10.1016/j.ejor.2012.06.044.",
    "KRAMER, R.; SUBRAMANIAN, A.; VIDAL, T.; CABRAL, L. A. F. A matheuristic approach for the "
    "Pollution-Routing Problem. 2014. arxiv.org/abs/1404.4895.",
    "MORADI, P.; ARTS, J.; VELÁZQUEZ-MARTÍNEZ, J. C. Load asymptotics and dynamic speed "
    "optimization for the greenest path problem. arxiv.org/abs/2306.01687.",
    "ANTT. Portaria SUROC nº 20, de 20 jul. 2026 (parâmetros dos pisos mínimos de frete), "
    "alterada pela Portaria SUROC nº 22, de 28 set. 2026. anttlegis.antt.gov.br.",
    "ANP, preço médio do diesel S10 em novembro de 2026, conforme CANAL RURAL, 27 nov. 2026. "
    "canalrural.com.br/economia/diesel-s-10-recua-08-em-novembro-mostra-anp/",
    "BRASIL. Lei nº 9.503/1997, Código de Trânsito Brasileiro, arts. 61, 62 e 67-C. "
    "ctbdigital.com.br.",
    "ILDARKHANOV, R. The calculation of the fuel cost for a car. <i>Periodica Polytechnica "
    "Transportation Engineering</i>, v. 47, n. 4, p. 277-282, 2019. doi:10.3311/PPtr.10553.",
    "REHDER, H.; REHDER, G. P. Development of trucks fuel consumption testing methodology on "
    "flat horizontal roads using a towing trailer with electromagnetic brake. SIMEA, 2023. "
    "pdf.blucher.com.br/engineeringproceedings/simea2023/PAP48.pdf"]
S += [Paragraph("Referências", H1)] + [
    Paragraph(f"[{i}] {t}", ParagraphStyle("r", parent=CEL, spaceAfter=1.5, leading=10))
    for i, t in enumerate(REF, 1)]

doc = SimpleDocTemplate(str(DOCS / "relatorio.pdf"), pagesize=A4, leftMargin=2.2 * cm,
                        rightMargin=2.2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
                        title="Frete Ótimo: relatório", author=ALUNOS)
doc.build(S, onFirstPage=rodape, onLaterPages=rodape)
print("Relatório gerado:", DOCS / "relatorio.pdf", "·", doc.page, "páginas")
