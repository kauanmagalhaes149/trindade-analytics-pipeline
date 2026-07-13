# -*- coding: utf-8 -*-
"""Métricas estatísticas de desempenho para logs de análise preditiva.

Este módulo é agnóstico ao domínio: recebe um log de previsões com
probabilidade declarada, preço (odd), resultado e stake, e devolve as
métricas que separam sorte de habilidade — CLV, calibração, ROI e
drawdown. Nenhuma métrica é calculada com dados que o log não contém.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

COLUNAS_OBRIGATORIAS = {
    "jogo_id", "dia", "jogo", "mercado", "prob_modelo",
    "odd", "odd_fechamento", "stake", "resultado",
}


@dataclass(frozen=True)
class Metricas:
    """Resumo estatístico de um log de operações."""

    n: int
    greens: int
    reds: int
    taxa_acerto: float
    total_apostado: float
    lucro_liquido: float
    roi: float
    clv_medio: float
    pct_clv_positivo: float
    banca_final: float
    banca_minima: float
    drawdown_maximo: float
    maior_stake: float
    odd_media: float
    breakeven_implicito: float
    maior_sequencia_reds: int


def carregar_log(caminho_csv: str) -> pd.DataFrame:
    """Carrega e valida o log de operações.

    Levanta ``ValueError`` se colunas obrigatórias estiverem ausentes,
    para que um log malformado falhe cedo e com mensagem clara.
    """
    df = pd.read_csv(caminho_csv)
    faltantes = COLUNAS_OBRIGATORIAS - set(df.columns)
    if faltantes:
        raise ValueError(f"Colunas ausentes no log: {sorted(faltantes)}")
    df["resultado"] = df["resultado"].str.lower()
    if "clv" not in df.columns:
        df["clv"] = (df["odd"] - df["odd_fechamento"]) / df["odd_fechamento"]
    if "lucro_prejuizo" not in df.columns:
        df["lucro_prejuizo"] = np.where(
            df["resultado"] == "green",
            df["stake"] * (df["odd"] - 1.0),
            -df["stake"],
        )
    return df


def curva_banca(df: pd.DataFrame, banca_inicial: float) -> np.ndarray:
    """Série da banca incluindo o ponto inicial (len = n + 1)."""
    if "banca_resultante" in df.columns:
        return np.concatenate([[banca_inicial], df["banca_resultante"].to_numpy()])
    return banca_inicial + np.concatenate([[0.0], df["lucro_prejuizo"].cumsum().to_numpy()])


def drawdown(banca: np.ndarray) -> np.ndarray:
    """Drawdown fracionário por ponto em relação ao pico histórico."""
    pico = np.maximum.accumulate(banca)
    return (banca - pico) / pico


def maior_sequencia(df: pd.DataFrame, alvo: str = "red") -> int:
    """Comprimento da maior sequência consecutiva de um resultado."""
    atual = maior = 0
    for r in df["resultado"]:
        atual = atual + 1 if r == alvo else 0
        maior = max(maior, atual)
    return maior


def calibracao(df: pd.DataFrame) -> pd.DataFrame:
    """Frequência observada de acerto por probabilidade declarada.

    Um modelo calibrado acerta perto do que declara em todas as faixas;
    desvios grandes nas pontas indicam excesso de confiança em amostra
    fina (o artefato clássico que shrinkage corrige).
    """
    tabela = (
        df.groupby("prob_modelo")
        .agg(
            n=("resultado", "size"),
            greens=("resultado", lambda s: int((s == "green").sum())),
        )
        .reset_index()
    )
    tabela["acerto_observado"] = tabela["greens"] / tabela["n"]
    tabela["desvio"] = tabela["acerto_observado"] - tabela["prob_modelo"]
    return tabela


def calcular_metricas(df: pd.DataFrame, banca_inicial: float) -> Metricas:
    """Consolida todas as métricas do log em um único objeto imutável."""
    banca = curva_banca(df, banca_inicial)
    dd = drawdown(banca)
    greens = int((df["resultado"] == "green").sum())
    total_apostado = float(df["stake"].sum())
    lucro = float(df["lucro_prejuizo"].sum())
    odd_media = float(df["odd"].mean())
    return Metricas(
        n=len(df),
        greens=greens,
        reds=int((df["resultado"] == "red").sum()),
        taxa_acerto=greens / len(df),
        total_apostado=total_apostado,
        lucro_liquido=lucro,
        roi=lucro / total_apostado,
        clv_medio=float(df["clv"].mean()),
        pct_clv_positivo=float((df["clv"] > 0).mean()),
        banca_final=float(banca[-1]),
        banca_minima=float(banca.min()),
        drawdown_maximo=float(dd.min()),
        maior_stake=float(df["stake"].max()),
        odd_media=odd_media,
        breakeven_implicito=1.0 / odd_media,
        maior_sequencia_reds=maior_sequencia(df, "red"),
    )
