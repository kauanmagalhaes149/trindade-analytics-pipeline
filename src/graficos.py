# -*- coding: utf-8 -*-
"""Geração de gráficos do pipeline (matplotlib, backend headless)."""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from metricas import calibracao, curva_banca, drawdown

VERDE_ESCURO = "#0F3D2E"
VERDE = "#1B6B4A"
VERMELHO = "#B3402F"
CINZA = "#5B6660"
CINZA_CLARO = "#EDF1EF"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#C9D3CE",
    "axes.linewidth": 0.8,
    "axes.titleweight": "bold",
    "axes.titlecolor": VERDE_ESCURO,
    "axes.labelcolor": CINZA,
    "xtick.color": CINZA,
    "ytick.color": CINZA,
    "figure.facecolor": "white",
})


def _limpar_eixo(*eixos) -> None:
    for ax in eixos:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color=CINZA_CLARO, lw=0.8)
        ax.set_axisbelow(True)


def grafico_banca_e_stakes(df: pd.DataFrame, banca_inicial: float, caminho: str) -> str:
    """Curva patrimonial + histograma de stakes, no padrão do relatório."""
    banca = curva_banca(df, banca_inicial)
    x = np.arange(len(banca))
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(9.0, 5.8), gridspec_kw={"height_ratios": [2.5, 1]}
    )
    ax1.plot(x, banca, color=VERDE_ESCURO, lw=1.8, zorder=3, label="Evolução da banca (R$)")
    ax1.fill_between(x, banca_inicial, banca, where=banca >= banca_inicial, color=VERDE, alpha=0.12)
    ax1.fill_between(x, banca_inicial, banca, where=banca < banca_inicial, color=VERMELHO, alpha=0.12)
    ax1.axhline(banca_inicial, color=CINZA, lw=0.9, ls="--", alpha=0.7)
    ax1.set_title(f"Evolução da Banca — {len(df)} entradas", fontsize=11, pad=10)
    ax1.set_ylabel("Saldo (R$)", fontsize=9)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax1.legend(fontsize=8, frameon=False, loc="upper left")

    ax2.bar(np.arange(1, len(df) + 1), df["stake"], width=1.0, color=VERDE,
            alpha=0.75, edgecolor="white", lw=0.2)
    ax2.set_ylabel("Stake (R$)", fontsize=9)
    ax2.set_xlabel("Número da entrada", fontsize=9)
    _limpar_eixo(ax1, ax2)
    fig.tight_layout()
    fig.savefig(caminho, dpi=180)
    plt.close(fig)
    return caminho


def grafico_drawdown(df: pd.DataFrame, banca_inicial: float, caminho: str) -> str:
    """Drawdown por entrada — a métrica de risco que curvas de lucro escondem."""
    banca = curva_banca(df, banca_inicial)
    dd = drawdown(banca) * 100
    x = np.arange(len(banca))
    fig, ax = plt.subplots(figsize=(9.0, 2.4))
    ax.fill_between(x, dd, 0, color=VERMELHO, alpha=0.32)
    ax.plot(x, dd, color=VERMELHO, lw=1.0)
    ax.annotate(f"Drawdown máximo: {dd.min():.1f}%", xy=(dd.argmin(), dd.min()),
                xytext=(dd.argmin() + 10, dd.min() + 10), fontsize=8.5,
                color=VERMELHO, fontweight="bold")
    ax.set_title("Drawdown da banca por entrada", fontsize=10.5, pad=8)
    ax.set_ylabel("Drawdown (%)", fontsize=9)
    ax.set_xlabel("Número da entrada", fontsize=9)
    _limpar_eixo(ax)
    fig.tight_layout()
    fig.savefig(caminho, dpi=180)
    plt.close(fig)
    return caminho


def grafico_calibracao(df: pd.DataFrame, caminho: str) -> str:
    """Dispersão declarado × observado com linha de calibração perfeita."""
    cal = calibracao(df)
    probs = cal["prob_modelo"] * 100
    obs = cal["acerto_observado"] * 100
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    lim = (probs.min() - 5, probs.max() + 5)
    ax.plot(lim, lim, ls="--", color=CINZA, lw=1.0, label="Calibração perfeita")
    tamanhos = 22 + (cal["n"] / cal["n"].max()) * 260
    cores = [VERMELHO if abs(o - p) > 15 else VERDE for p, o in zip(probs, obs)]
    ax.scatter(probs, obs, s=tamanhos, c=cores, alpha=0.85, edgecolor="white",
               lw=1.2, zorder=3)
    for p, o, k in zip(probs, obs, cal["n"]):
        ax.annotate(f"n={k}", (p, o), textcoords="offset points", xytext=(0, 11),
                    ha="center", fontsize=7, color=CINZA)
    ax.set_xlabel("Probabilidade declarada pelo modelo (%)", fontsize=9)
    ax.set_ylabel("Frequência observada de acerto (%)", fontsize=9)
    ax.set_title("Calibração do Modelo", fontsize=11, pad=10)
    ax.legend(fontsize=8, frameon=False)
    _limpar_eixo(ax)
    ax.grid(color=CINZA_CLARO, lw=0.8)
    fig.tight_layout()
    fig.savefig(caminho, dpi=180)
    plt.close(fig)
    return caminho


def grafico_clv(df: pd.DataFrame, caminho: str) -> str:
    """Distribuição do CLV — o indicador mais confiável de edge."""
    clv = df["clv"] * 100
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    passo = 0.5
    bins = np.arange(np.floor(clv.min()), np.ceil(clv.max()) + passo, passo)
    ax.hist(clv[clv <= 0], bins=bins, color=VERMELHO, alpha=0.75,
            edgecolor="white", lw=0.6, label="CLV negativo")
    ax.hist(clv[clv > 0], bins=bins, color=VERDE, alpha=0.85,
            edgecolor="white", lw=0.6, label="CLV positivo")
    media = clv.mean()
    ax.axvline(media, color=VERDE_ESCURO, lw=1.6)
    ax.annotate(f"Média: {media:+.2f}%", xy=(media, 0),
                xytext=(media + 0.4, ax.get_ylim()[1] * 0.85),
                fontsize=8.5, color=VERDE_ESCURO, fontweight="bold")
    ax.set_xlabel("CLV por entrada (%)", fontsize=9)
    ax.set_ylabel("Nº de entradas", fontsize=9)
    ax.set_title("Distribuição do CLV", fontsize=11, pad=10)
    ax.legend(fontsize=8, frameon=False)
    _limpar_eixo(ax)
    fig.tight_layout()
    fig.savefig(caminho, dpi=180)
    plt.close(fig)
    return caminho


def gerar_todos(df: pd.DataFrame, banca_inicial: float, pasta: str) -> dict[str, str]:
    """Gera os quatro gráficos e devolve {nome: caminho}."""
    os.makedirs(pasta, exist_ok=True)
    return {
        "banca": grafico_banca_e_stakes(df, banca_inicial, os.path.join(pasta, "banca.png")),
        "drawdown": grafico_drawdown(df, banca_inicial, os.path.join(pasta, "drawdown.png")),
        "calibracao": grafico_calibracao(df, os.path.join(pasta, "calibracao.png")),
        "clv": grafico_clv(df, os.path.join(pasta, "clv.png")),
    }
