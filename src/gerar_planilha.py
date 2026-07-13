# -*- coding: utf-8 -*-
"""Gera o dashboard Excel (Painel + Log + Calibração) a partir do log CSV.

Uso:
    python src/gerar_planilha.py data/resultados_log_exemplo.csv \
        --banca-inicial 1000 --saida saida/

Todas as métricas do painel são fórmulas vivas sobre a aba Log:
altere o log e o painel recalcula.
"""
from __future__ import annotations

import argparse
import os

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.marker import Marker
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from metricas import carregar_log

ESCURO, VERDE, CLARO, FUNDO = "0F3D2E", "1B6B4A", "DBEEE4", "F5F8F6"
VERM, VERM_FILL, VERDE_FILL, CINZA = "B3402F", "FBF3F1", "F2F9F5", "5B6660"
BRL = '"R$" #,##0.00;[Red]"-R$" #,##0.00'
PCT = "0.00%"

F_BODY = Font(name="Arial", size=9)
F_HEAD = Font(name="Arial", size=9, bold=True, color="FFFFFF")
FILL_HEAD = PatternFill("solid", fgColor=ESCURO)
FILL_FUNDO = PatternFill("solid", fgColor=FUNDO)
BORDA = Border(*[Side(style="thin", color=CLARO)] * 4)
AL_C = Alignment(horizontal="center", vertical="center")
AL_R = Alignment(horizontal="right", vertical="center")


def _aba_log(wb: Workbook, df) -> None:
    ws = wb.create_sheet("Log")
    n = len(df)
    cols = ["ID", "Dia", "Partida", "Mercado", "Prob. modelo", "Odd", "Odd fechamento",
            "Stake", "Resultado", "Lucro/Prejuízo", "Banca", "CLV",
            "Pico da banca", "Drawdown"]
    ws.row_dimensions[1].height = 22
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=j, value=c)
        cell.font, cell.fill, cell.alignment, cell.border = F_HEAD, FILL_HEAD, AL_C, BORDA
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:N{n+1}"

    tem_banca = "banca_resultante" in df.columns
    for i, r in df.iterrows():
        row = i + 2
        banca = r.banca_resultante if tem_banca else None
        vals = [int(r.jogo_id), int(r.dia), r.jogo, r.mercado, r.prob_modelo, r.odd,
                r.odd_fechamento, r.stake, r.resultado.upper(), r.lucro_prejuizo,
                banca, r.clv,
                f"=MAX(1000,MAX($K$2:K{row}))", f"=(K{row}-M{row})/M{row}"]
        for j, v in enumerate(vals, 1):
            cell = ws.cell(row=row, column=j, value=v)
            cell.font, cell.border = F_BODY, BORDA
        ws.cell(row=row, column=5).number_format = "0%"
        for j in (6, 7):
            ws.cell(row=row, column=j).number_format = "0.00"
        for j in (8, 10, 11, 13):
            ws.cell(row=row, column=j).number_format = BRL
        for j in (12, 14):
            ws.cell(row=row, column=j).number_format = PCT
        for j in (1, 2, 9):
            ws.cell(row=row, column=j).alignment = AL_C
        for j in range(5, 15):
            if j != 9:
                ws.cell(row=row, column=j).alignment = AL_R
        if row % 2 == 0:
            for j in range(1, 15):
                ws.cell(row=row, column=j).fill = FILL_FUNDO

    ws.conditional_formatting.add(f"I2:I{n+1}", CellIsRule(
        operator="equal", formula=['"GREEN"'],
        font=Font(name="Arial", size=9, bold=True, color=VERDE),
        fill=PatternFill("solid", fgColor=VERDE_FILL)))
    ws.conditional_formatting.add(f"I2:I{n+1}", CellIsRule(
        operator="equal", formula=['"RED"'],
        font=Font(name="Arial", size=9, bold=True, color=VERM),
        fill=PatternFill("solid", fgColor=VERM_FILL)))
    for col in ("J", "L", "N"):
        ws.conditional_formatting.add(f"{col}2:{col}{n+1}", CellIsRule(
            operator="lessThan", formula=["0"],
            font=Font(name="Arial", size=9, color=VERM)))
    for j, w in enumerate([6, 6, 26, 14, 11, 7, 13, 12, 11, 14, 14, 9, 13, 11], 1):
        ws.column_dimensions[get_column_letter(j)].width = w


def _aba_painel(wb: Workbook, n: int) -> None:
    ps = wb.active
    ps.title = "Painel"
    ps.sheet_view.showGridLines = False
    ws = wb["Log"]

    ps.merge_cells("A1:N3")
    ps["A1"] = "SISTEMA TRINDADE"
    ps["A1"].font = Font(name="Arial", size=20, bold=True, color="FFFFFF")
    ps["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for row in ps["A1:N3"]:
        for c in row:
            c.fill = PatternFill("solid", fgColor=ESCURO)
    ps.merge_cells("A4:N4")
    ps["A4"] = f"Painel de Desempenho  ·  {n} entradas  ·  Shadow Mode"
    ps["A4"].font = Font(name="Arial", size=10, color="FFFFFF")
    ps["A4"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for row in ps["A4:N4"]:
        for c in row:
            c.fill = PatternFill("solid", fgColor=VERDE)
    ps.row_dimensions[4].height = 18

    fim = n + 1
    kpis = [
        (f'=COUNTIF(Log!I2:I{fim},"GREEN")/COUNT(Log!A2:A{fim})', "0.0%", "TAXA DE ACERTO", ESCURO),
        (f"=Log!K{fim}", '"R$" #,##0', "BANCA FINAL", ESCURO),
        (f"=SUM(Log!J2:J{fim})/SUM(Log!H2:H{fim})", "0.00%", "ROI / YIELD", ESCURO),
        (f"=AVERAGE(Log!L2:L{fim})", "+0.00%;-0.00%", "CLV MÉDIO", VERDE),
        (f"=MIN(Log!N2:N{fim})", "0.0%", "DRAWDOWN MÁXIMO", VERM),
        (f"=MAX(Log!H2:H{fim})", '"R$" #,##0.00', "MAIOR STAKE", ESCURO),
    ]
    ps.row_dimensions[6].height = 30
    ps.row_dimensions[7].height = 14
    for k, (formula, fmt, rotulo, cor) in enumerate(kpis):
        c1, c2 = 2 + k * 2, 3 + k * 2
        ps.merge_cells(start_row=6, start_column=c1, end_row=6, end_column=c2)
        ps.merge_cells(start_row=7, start_column=c1, end_row=7, end_column=c2)
        num = ps.cell(row=6, column=c1, value=formula)
        num.number_format = fmt
        num.font = Font(name="Arial", size=15, bold=True, color=cor)
        num.alignment = AL_C
        lbl = ps.cell(row=7, column=c1, value=rotulo)
        lbl.font = Font(name="Arial", size=7.5, bold=True, color=CINZA)
        lbl.alignment = AL_C
        topo, fino = Side(style="medium", color=cor), Side(style="thin", color=CLARO)
        for rr in (6, 7):
            for cc in (c1, c2):
                cell = ps.cell(row=rr, column=cc)
                cell.fill = FILL_FUNDO
                cell.border = Border(top=topo if rr == 6 else None,
                                     bottom=fino if rr == 7 else None,
                                     left=fino if cc == c1 else None,
                                     right=fino if cc == c2 else None)

    cats = Reference(ws, min_col=1, min_row=2, max_row=fim)
    ch = LineChart()
    ch.title = f"Evolução da Banca (R$) — {n} entradas"
    ch.y_axis.title, ch.x_axis.title = "Saldo (R$)", "Entrada"
    ch.add_data(Reference(ws, min_col=11, min_row=1, max_row=fim), titles_from_data=True)
    ch.set_categories(cats)
    ch.series[0].graphicalProperties.line.solidFill = ESCURO
    ch.series[0].graphicalProperties.line.width = 22000
    ch.series[0].marker = Marker(symbol="none")
    ch.legend = None
    ch.width, ch.height = 25, 10.5
    ps.add_chart(ch, "B9")

    ch2 = BarChart()
    ch2.type, ch2.gapWidth = "col", 20
    ch2.title = "Tamanho do Stake por Entrada"
    ch2.add_data(Reference(ws, min_col=8, min_row=1, max_row=fim), titles_from_data=True)
    ch2.set_categories(cats)
    ch2.series[0].graphicalProperties.solidFill = VERDE
    ch2.legend = None
    ch2.y_axis.title, ch2.x_axis.title = "Stake (R$)", "Entrada"
    ch2.width, ch2.height = 25, 7.5
    ps.add_chart(ch2, "B31")

    itens = [
        ("Total de entradas", f"=COUNT(Log!A2:A{fim})", "0"),
        ("Greens", f'=COUNTIF(Log!I2:I{fim},"GREEN")', "0"),
        ("Reds", f'=COUNTIF(Log!I2:I{fim},"RED")', "0"),
        ("Total apostado", f"=SUM(Log!H2:H{fim})", BRL),
        ("Lucro líquido acumulado", f"=SUM(Log!J2:J{fim})", BRL),
        ("Entradas com CLV positivo", f'=COUNTIF(Log!L2:L{fim},">0")/COUNT(Log!A2:A{fim})', PCT),
        ("Banca mínima registrada", f"=MIN(Log!K2:K{fim})", BRL),
        ("Odd média", f"=AVERAGE(Log!F2:F{fim})", "0.00"),
        ("Break-even implícito (1/odd média)", f"=1/AVERAGE(Log!F2:F{fim})", PCT),
    ]
    r0 = 48
    ps.cell(row=r0, column=2, value="ESTATÍSTICAS COMPLEMENTARES").font = Font(
        name="Arial", size=10, bold=True, color=ESCURO)
    hr = r0 + 1
    ps.merge_cells(start_row=hr, start_column=2, end_row=hr, end_column=5)
    ps.merge_cells(start_row=hr, start_column=6, end_row=hr, end_column=7)
    ps.cell(row=hr, column=2, value="Métrica").alignment = AL_C
    ps.cell(row=hr, column=6, value="Valor").alignment = AL_C
    for cc in range(2, 8):
        cell = ps.cell(row=hr, column=cc)
        cell.font, cell.fill, cell.border = F_HEAD, FILL_HEAD, BORDA
    for k, (nome, formula, fmt) in enumerate(itens):
        row = hr + 1 + k
        ps.merge_cells(start_row=row, start_column=2, end_row=row, end_column=5)
        ps.merge_cells(start_row=row, start_column=6, end_row=row, end_column=7)
        ps.cell(row=row, column=2, value=nome).font = F_BODY
        v = ps.cell(row=row, column=6, value=formula)
        v.font = Font(name="Arial", size=9, bold=True)
        v.number_format, v.alignment = fmt, AL_R
        for cc in range(2, 8):
            ps.cell(row=row, column=cc).border = BORDA
            if row % 2 == 0:
                ps.cell(row=row, column=cc).fill = FILL_FUNDO
    for j, w in enumerate([2.5] + [10.5] * 13, 1):
        ps.column_dimensions[get_column_letter(j)].width = w


def _aba_calibracao(wb: Workbook, df) -> None:
    cs = wb.create_sheet("Calibração")
    cs.sheet_view.showGridLines = False
    cs.merge_cells("B2:F2")
    cs["B2"] = "CALIBRAÇÃO — Probabilidade declarada vs. frequência observada"
    cs["B2"].font = Font(name="Arial", size=12, bold=True, color=ESCURO)
    heads = ["Prob. declarada", "Entradas (n)", "Greens", "Acerto observado",
             "Desvio (obs − decl)"]
    r0, fim = 4, len(df) + 1
    cs.row_dimensions[r0].height = 20
    for j, h in enumerate(heads, 2):
        c = cs.cell(row=r0, column=j, value=h)
        c.font, c.fill, c.alignment, c.border = F_HEAD, FILL_HEAD, AL_C, BORDA
    probs = sorted(df["prob_modelo"].unique())
    for k, p in enumerate(probs):
        row = r0 + 1 + k
        cs.cell(row=row, column=2, value=float(p)).number_format = "0%"
        cs.cell(row=row, column=3, value=f"=COUNTIF(Log!E2:E{fim},B{row})")
        cs.cell(row=row, column=4,
                value=f'=COUNTIFS(Log!E2:E{fim},B{row},Log!I2:I{fim},"GREEN")')
        cs.cell(row=row, column=5,
                value=f"=IF(C{row}=0,0,D{row}/C{row})").number_format = PCT
        cs.cell(row=row, column=6,
                value=f"=E{row}-B{row}").number_format = "+0.0%;-0.0%;0%"
        for j in range(2, 7):
            cc = cs.cell(row=row, column=j)
            cc.font, cc.border, cc.alignment = F_BODY, BORDA, AL_R
        if row % 2 == 0:
            for j in range(2, 7):
                cs.cell(row=row, column=j).fill = FILL_FUNDO
    rngd = f"F{r0+1}:F{r0+len(probs)}"
    for op, lim in (("lessThan", "-0.1"), ("greaterThan", "0.1")):
        cs.conditional_formatting.add(rngd, CellIsRule(
            operator=op, formula=[lim],
            font=Font(name="Arial", size=9, bold=True, color=VERM)))
    for j, w in zip(range(2, 7), [15, 12, 9, 16, 17]):
        cs.column_dimensions[get_column_letter(j)].width = w

    chc = BarChart()
    chc.type, chc.grouping = "col", "clustered"
    chc.title = "Declarado vs. Observado"
    chc.add_data(Reference(cs, min_col=5, min_row=r0, max_row=r0 + len(probs)),
                 titles_from_data=True)
    chc.set_categories(Reference(cs, min_col=2, min_row=r0 + 1, max_row=r0 + len(probs)))
    chc.series[0].graphicalProperties.solidFill = VERDE
    chc.width, chc.height = 16, 9
    cs.add_chart(chc, "H4")


def gerar(caminho_csv: str, banca_inicial: float, pasta_saida: str) -> str:
    """Monta o workbook completo e devolve o caminho do arquivo gerado."""
    os.makedirs(pasta_saida, exist_ok=True)
    df = carregar_log(caminho_csv)
    wb = Workbook()
    _aba_log(wb, df)
    _aba_painel(wb, len(df))
    _aba_calibracao(wb, df)
    destino = os.path.join(pasta_saida, "painel_desempenho.xlsx")
    wb.save(destino)
    return destino


def main() -> None:
    p = argparse.ArgumentParser(description="Gera dashboard Excel a partir do log CSV.")
    p.add_argument("csv", help="Caminho do resultados_log.csv")
    p.add_argument("--banca-inicial", type=float, default=1000.0)
    p.add_argument("--saida", default="saida")
    args = p.parse_args()
    destino = gerar(args.csv, args.banca_inicial, args.saida)
    print(f"Planilha gerada em: {destino}")


if __name__ == "__main__":
    main()
