# -*- coding: utf-8 -*-
"""Gera o relatório PDF de desempenho a partir de um log CSV.

Uso:
    python src/gerar_relatorio.py data/resultados_log_exemplo.csv \
        --banca-inicial 1000 --saida saida/

O relatório inclui: KPIs, parâmetros, evolução da banca, drawdown,
calibração do modelo, distribuição do CLV e amostra do log.
"""
from __future__ import annotations

import argparse
import os
import tempfile

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, Image,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

from graficos import gerar_todos
from metricas import Metricas, calcular_metricas, carregar_log

C_ESCURO = colors.HexColor("#0F3D2E")
C_VERDE = colors.HexColor("#1B6B4A")
C_CLARO = colors.HexColor("#DBEEE4")
C_VERM = colors.HexColor("#B3402F")
C_CINZA = colors.HexColor("#5B6660")
C_FUNDO = colors.HexColor("#F5F8F6")
C_DOURADO = colors.HexColor("#B98A2F")


def brl(v: float) -> str:
    """Formata float como moeda brasileira (1234.5 -> '1.234,50')."""
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _estilos() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica",
                               fontSize=9.3, leading=13.8, alignment=TA_JUSTIFY,
                               textColor=colors.HexColor("#25302B"), spaceAfter=6),
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold",
                             fontSize=13, textColor=C_ESCURO, spaceBefore=14, spaceAfter=4),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName="Helvetica",
                                fontSize=8, leading=11, textColor=C_CINZA),
        "kpi_num": ParagraphStyle("kpinum", fontName="Helvetica-Bold", fontSize=17,
                                  textColor=C_ESCURO, alignment=TA_CENTER, leading=20),
        "kpi_lbl": ParagraphStyle("kpilbl", fontName="Helvetica-Bold", fontSize=7.4,
                                  textColor=C_CINZA, alignment=TA_CENTER, leading=9),
    }


def _cabecalho_rodape(canvas, doc) -> None:
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(C_ESCURO)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, stroke=0, fill=1)
    canvas.setFillColor(C_DOURADO)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10.5)
    canvas.drawString(18 * mm, h - 10.5 * mm, "SISTEMA TRINDADE")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#BFD9CC"))
    canvas.drawRightString(w - 18 * mm, h - 10.5 * mm, "Relatório de Desempenho")
    canvas.setFillColor(C_CINZA)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(18 * mm, 10 * mm,
                      "Relatório automatizado do Painel de Resultados (Shadow Mode)")
    canvas.drawRightString(w - 18 * mm, 10 * mm, f"Página {doc.page}")
    canvas.setStrokeColor(C_CLARO)
    canvas.setLineWidth(0.8)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.restoreState()


def _cartao_kpi(valor: str, rotulo: str, largura: float, st, cor=C_ESCURO) -> Table:
    t = Table([[Paragraph(valor, ParagraphStyle("v", parent=st["kpi_num"], textColor=cor))],
               [Paragraph(rotulo, st["kpi_lbl"])]], colWidths=[largura - 4])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_FUNDO),
        ("BOX", (0, 0), (-1, -1), 0.9, C_CLARO),
        ("LINEABOVE", (0, 0), (-1, 0), 2.2, cor),
        ("TOPPADDING", (0, 0), (0, 0), 9),
        ("BOTTOMPADDING", (0, 1), (0, 1), 9),
        ("TOPPADDING", (0, 1), (0, 1), 1),
    ]))
    return t


def _tabela_amostra(df: pd.DataFrame, largura: float, n_pontas: int = 10) -> Table:
    amostra = pd.concat([df.head(n_pontas), df.tail(n_pontas)])
    linhas = [["ID", "Dia", "Partida", "Mercado", "Odd", "Odd fech.",
               "Stake", "Result.", "Lucro/Prej.", "Banca"]]
    for _, r in amostra.iterrows():
        banca = f"R$ {brl(r.banca_resultante)}" if "banca_resultante" in df.columns else "—"
        linhas.append([str(int(r.jogo_id)), f"Dia {int(r.dia)}", r.jogo, r.mercado,
                       f"{r.odd:.2f}", f"{r.odd_fechamento:.2f}", f"R$ {brl(r.stake)}",
                       r.resultado.upper(), f"R$ {brl(r.lucro_prejuizo)}", banca])
    t = Table(linhas, colWidths=[largura * w for w in
                                 [0.045, 0.06, 0.225, 0.115, 0.055, 0.07, 0.10, 0.085, 0.125, 0.12]],
              repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), C_ESCURO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.1),
        ("GRID", (0, 0), (-1, -1), 0.4, C_CLARO),
        ("ALIGN", (4, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (1, -1), "CENTER"),
        ("ALIGN", (7, 0), (7, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
    ]
    for i, (_, r) in enumerate(amostra.iterrows(), start=1):
        cor, fundo = ((C_VERDE, "#F2F9F5") if r.resultado == "green"
                      else (C_VERM, "#FBF3F1"))
        estilo += [("TEXTCOLOR", (7, i), (7, i), cor),
                   ("BACKGROUND", (0, i), (-1, i), colors.HexColor(fundo))]
    t.setStyle(TableStyle(estilo))
    return t


def gerar(caminho_csv: str, banca_inicial: float, pasta_saida: str,
          origem_dados: str = "dados simulados") -> str:
    """Monta o PDF completo e devolve o caminho do arquivo gerado."""
    os.makedirs(pasta_saida, exist_ok=True)
    df = carregar_log(caminho_csv)
    m: Metricas = calcular_metricas(df, banca_inicial)
    st = _estilos()

    with tempfile.TemporaryDirectory() as tmp:
        charts = gerar_todos(df, banca_inicial, tmp)
        destino = os.path.join(pasta_saida, "relatorio_desempenho.pdf")
        doc = BaseDocTemplate(destino, pagesize=A4,
                              leftMargin=18 * mm, rightMargin=18 * mm,
                              topMargin=24 * mm, bottomMargin=18 * mm,
                              title="Sistema Trindade — Relatório de Desempenho")
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
        doc.addPageTemplates([PageTemplate(id="p", frames=[frame],
                                           onPage=_cabecalho_rodape)])
        largura = doc.width
        story = [
            Paragraph("SISTEMA TRINDADE — Relatório de Desempenho",
                      ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17,
                                     textColor=C_ESCURO, leading=21, spaceAfter=2)),
            Paragraph(f"{df['dia'].max()} dias · {m.n} entradas · {origem_dados} · Shadow Mode",
                      ParagraphStyle("s", fontName="Helvetica", fontSize=9.5,
                                     textColor=C_CINZA, spaceAfter=10)),
            HRFlowable(width="100%", thickness=2, color=C_ESCURO, spaceAfter=10),
            Paragraph("1. Resumo Executivo das Métricas", st["h1"]),
            HRFlowable(width="100%", thickness=1, color=C_CLARO, spaceAfter=8),
        ]
        kpis = Table([[
            _cartao_kpi(f"{m.taxa_acerto*100:.1f}%", "TAXA DE ACERTO", largura / 4, st),
            _cartao_kpi(f"R$ {brl(m.banca_final)}", "BANCA FINAL", largura / 4, st),
            _cartao_kpi(f"{m.roi*100:.2f}%", "ROI / YIELD", largura / 4, st),
            _cartao_kpi(f"{m.clv_medio*100:+.2f}%", "CLV MÉDIO", largura / 4, st, C_VERDE),
        ]], colWidths=[largura / 4] * 4)
        story += [kpis, Spacer(1, 6)]
        kpis2 = Table([[
            _cartao_kpi(f"{m.drawdown_maximo*100:.1f}%", "DRAWDOWN MÁXIMO", largura / 4, st, C_VERM),
            _cartao_kpi(f"R$ {brl(m.banca_minima)}", "BANCA MÍNIMA", largura / 4, st, C_VERM),
            _cartao_kpi(str(m.maior_sequencia_reds), "MAIOR SEQ. DE REDS", largura / 4, st),
            _cartao_kpi(f"{m.breakeven_implicito*100:.1f}%", "BREAK-EVEN IMPLÍCITO", largura / 4, st),
        ]], colWidths=[largura / 4] * 4)
        story += [kpis2, Spacer(1, 8)]

        story += [
            Paragraph("2. Evolução da Banca e Risco", st["h1"]),
            HRFlowable(width="100%", thickness=1, color=C_CLARO, spaceAfter=6),
            Image(charts["banca"], width=largura, height=largura * 5.8 / 9.0),
            Spacer(1, 4),
            Image(charts["drawdown"], width=largura, height=largura * 2.4 / 9.0),
            PageBreak(),
            Paragraph("3. Diagnósticos do Modelo", st["h1"]),
            HRFlowable(width="100%", thickness=1, color=C_CLARO, spaceAfter=6),
        ]
        dupla = Table([[Image(charts["calibracao"], width=largura * 0.49,
                              height=largura * 0.49 * 3.8 / 6.6),
                        Image(charts["clv"], width=largura * 0.49,
                              height=largura * 0.49 * 3.3 / 6.6)]],
                      colWidths=[largura * 0.5] * 2)
        dupla.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story += [
            dupla,
            Paragraph(
                "Leitura: a calibração compara o que o modelo declara com o que acontece; "
                "o CLV mede se o preço obtido bateu o fechamento do mercado — em dados reais, "
                "é o indicador mais confiável de edge. Taxa de acerto isolada não prova nada: "
                f"com odd média de {m.odd_media:.2f}, o break-even é {m.breakeven_implicito*100:.1f}%.",
                st["body"]),
            Paragraph("4. Amostra do Log de Operações", st["h1"]),
            HRFlowable(width="100%", thickness=1, color=C_CLARO, spaceAfter=6),
            _tabela_amostra(df, largura),
            Paragraph("··· entradas intermediárias no CSV de origem ···",
                      ParagraphStyle("o", parent=st["small"], alignment=TA_CENTER,
                                     spaceBefore=5)),
        ]
        doc.build(story)
    return destino


def main() -> None:
    p = argparse.ArgumentParser(description="Gera relatório PDF a partir do log CSV.")
    p.add_argument("csv", help="Caminho do resultados_log.csv")
    p.add_argument("--banca-inicial", type=float, default=1000.0)
    p.add_argument("--saida", default="saida")
    p.add_argument("--origem-dados", default="dados simulados",
                   help="Rótulo de origem exibido no subtítulo (ex.: 'dados simulados')")
    args = p.parse_args()
    destino = gerar(args.csv, args.banca_inicial, args.saida, args.origem_dados)
    print(f"Relatório gerado em: {destino}")


if __name__ == "__main__":
    main()
