from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_CONSOLIDADO = BASE_DIR / "1-integracao-api" / "data" / "normalized" / "consolidado_despesas.csv"
DEFAULT_OPERADORAS = BASE_DIR / "2-transformacao-validacao" / "data" / "input" / "Relatorio_cadop.csv"
DEFAULT_AGREGADAS = BASE_DIR / "2-transformacao-validacao" / "data" / "output" / "despesas_agregadas.csv"

CONSOLIDADO_CSV = Path(os.getenv("CONSOLIDADO_CSV", str(DEFAULT_CONSOLIDADO)))
OPERADORAS_CSV = Path(os.getenv("OPERADORAS_CSV", str(DEFAULT_OPERADORAS)))
AGREGADAS_CSV = Path(os.getenv("AGREGADAS_CSV", str(DEFAULT_AGREGADAS)))

CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "600"))

app = FastAPI(title="Intuitive Care API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"] ,
    allow_headers=["*"],
)


def _read_csv_any(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8")
    except Exception:
        return pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="latin1")


def _normalize_cnpj(value: Any) -> str | None:
    if value is None:
        return None
    digits = "".join([c for c in str(value) if c.isdigit()])
    return digits if digits else None


def _find_col(cols: list[str], keywords: list[str]) -> str | None:
    lowered = {c.lower(): c for c in cols}
    for k in keywords:
        for lc, orig in lowered.items():
            if k in lc:
                return orig
    return None


def _parse_decimal_series(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip()
    has_comma = cleaned.str.contains(",", na=False)
    parsed = pd.Series(np.nan, index=cleaned.index, dtype="float64")

    if has_comma.any():
        br = cleaned[has_comma].str.replace(".", "", regex=False).str.replace(",", ".")
        parsed.loc[has_comma] = pd.to_numeric(br, errors="coerce")

    if (~has_comma).any():
        parsed.loc[~has_comma] = pd.to_numeric(cleaned[~has_comma], errors="coerce")

    return parsed


def load_operadoras() -> pd.DataFrame:
    df = _read_csv_any(OPERADORAS_CSV)
    if df.empty:
        return pd.DataFrame(columns=["cnpj", "razao_social", "registro_ans", "modalidade", "uf"])

    cols = list(df.columns)
    cnpj_col = _find_col(cols, ["cnpj"])
    razao_col = _find_col(cols, ["razao social", "nome empresarial", "razao"])
    reg_col = _find_col(cols, ["registro ans", "ans", "codigo ans", "cod ans"])
    mod_col = _find_col(cols, ["modalidade"])
    uf_col = _find_col(cols, [" uf", "uf ", " sigla uf", "estado"])

    out = pd.DataFrame()
    out["cnpj"] = df[cnpj_col].apply(_normalize_cnpj) if cnpj_col else None
    out["razao_social"] = df[razao_col].astype(str) if razao_col else None
    out["registro_ans"] = df[reg_col].astype(str) if reg_col else None
    out["modalidade"] = df[mod_col].astype(str) if mod_col else None
    out["uf"] = df[uf_col].astype(str).str.upper() if uf_col else None

    out = out.dropna(subset=["cnpj"]).drop_duplicates(subset=["cnpj"], keep="first")
    return out


def load_consolidado() -> pd.DataFrame:
    df = _read_csv_any(CONSOLIDADO_CSV)
    if df.empty:
        return pd.DataFrame(columns=["cnpj", "razao_social", "trimestre", "ano", "valor_despesas"])

    cols = list(df.columns)
    cnpj_col = _find_col(cols, ["cnpj"])
    razao_col = _find_col(cols, ["razaosocial", "razao social", "razao"])
    tri_col = _find_col(cols, ["trimestre", "tri"])
    ano_col = _find_col(cols, ["ano"])
    val_col = _find_col(cols, ["valordespesas", "valor despesas", "valor"])

    out = pd.DataFrame()
    out["cnpj"] = df[cnpj_col].apply(_normalize_cnpj) if cnpj_col else None
    out["razao_social"] = df[razao_col].astype(str) if razao_col else None
    out["trimestre"] = pd.to_numeric(df[tri_col], errors="coerce").astype("Int64") if tri_col else None
    out["ano"] = pd.to_numeric(df[ano_col], errors="coerce").astype("Int64") if ano_col else None
    out["valor_despesas"] = (
        _parse_decimal_series(df[val_col])
        if val_col
        else None
    )
    return out.dropna(subset=["cnpj"])


def load_agregadas() -> pd.DataFrame:
    df = _read_csv_any(AGREGADAS_CSV)
    if df.empty:
        return pd.DataFrame(columns=["razao_social", "uf", "total_despesas"]) 

    cols = list(df.columns)
    razao_col = _find_col(cols, ["razaosocial", "razao social", "razao"])
    uf_col = _find_col(cols, ["uf"])
    total_col = _find_col(cols, ["totaldespesas", "total despesas", "total"]) 

    out = pd.DataFrame()
    out["razao_social"] = df[razao_col].astype(str) if razao_col else None
    out["uf"] = df[uf_col].astype(str).str.upper() if uf_col else None
    out["total_despesas"] = (
        _parse_decimal_series(df[total_col])
        if total_col
        else None
    )
    return out


def _paginate(df: pd.DataFrame, page: int, limit: int) -> dict[str, Any]:
    total = int(df.shape[0])
    pages = max((total + limit - 1) // limit, 1)
    page = max(min(page, pages), 1)
    start = (page - 1) * limit
    end = start + limit
    data = df.iloc[start:end].to_dict(orient="records")
    return {
        "data": data,
        "total": total,
        "page": page,
        "limit": limit,
        "pages": pages,
    }


def _build_operadoras_view() -> pd.DataFrame:
    oper = load_operadoras()
    cons = load_consolidado()

    totals = (
        cons.groupby(["cnpj", "razao_social"], dropna=False)["valor_despesas"]
        .sum()
        .reset_index()
        .rename(columns={"valor_despesas": "total_despesas"})
    )

    if oper.empty:
        merged = totals.copy()
        merged["registro_ans"] = None
        merged["modalidade"] = None
        merged["uf"] = None
        return merged.sort_values("total_despesas", ascending=False)

    merged = oper.merge(totals, on="cnpj", how="left", suffixes=("_oper", "_cons"))
    merged["razao_social"] = merged["razao_social_oper"].fillna(merged["razao_social_cons"])
    merged["razao_social"] = merged["razao_social"].fillna("-")
    merged["total_despesas"] = merged["total_despesas"].fillna(0)
    merged = merged.drop(columns=[c for c in ["razao_social_oper", "razao_social_cons"] if c in merged.columns])

    return merged.sort_values("total_despesas", ascending=False)


_cache_stats: dict[str, Any] = {"data": None, "expires": 0.0}


def _get_stats_cached() -> dict[str, Any]:
    now = time.time()
    if _cache_stats["data"] and now < _cache_stats["expires"]:
        return _cache_stats["data"]

    cons = load_consolidado()
    if cons.empty:
        stats = {"total_despesas": 0, "media_despesas": 0, "top_operadoras": [], "despesas_por_uf": []}
    else:
        total_despesas = float(cons["valor_despesas"].sum())
        media_despesas = float(cons["valor_despesas"].mean())
        top = (
            cons.groupby(["cnpj", "razao_social"], dropna=False)["valor_despesas"]
            .sum()
            .reset_index()
            .sort_values("valor_despesas", ascending=False)
            .head(5)
            .rename(columns={"valor_despesas": "total_despesas"})
        )

        by_uf: list[dict[str, Any]] = []
        agregadas = load_agregadas()
        if not agregadas.empty:
            by_uf = (
                agregadas.groupby("uf", dropna=False)["total_despesas"]
                .sum()
                .reset_index()
                .sort_values("total_despesas", ascending=False)
            ).to_dict(orient="records")
        else:
            oper = load_operadoras()
            if not oper.empty:
                cons_uf = cons.merge(oper[["cnpj", "uf"]], on="cnpj", how="left")
                by_uf = (
                    cons_uf.groupby("uf", dropna=False)["valor_despesas"]
                    .sum()
                    .reset_index()
                    .sort_values("valor_despesas", ascending=False)
                    .rename(columns={"valor_despesas": "total_despesas"})
                ).to_dict(orient="records")

        stats = {
            "total_despesas": total_despesas,
            "media_despesas": media_despesas,
            "top_operadoras": top.to_dict(orient="records"),
            "despesas_por_uf": by_uf,
        }

    _cache_stats["data"] = stats
    _cache_stats["expires"] = now + CACHE_TTL_SECONDS
    return stats


@app.get("/api/operadoras")
def list_operadoras(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=200),
    q: str | None = None,
):
    df = _build_operadoras_view()
    if q:
        qn = "".join([c for c in q if c.isalnum()]).lower()
        df = df[df["cnpj"].str.contains(qn, na=False) | df["razao_social"].str.lower().str.contains(q.lower(), na=False)]
    return _paginate(df, page, limit)


@app.get("/api/operadoras/{cnpj}")
def get_operadora(cnpj: str):
    cnpj_norm = _normalize_cnpj(cnpj)
    if not cnpj_norm:
        raise HTTPException(status_code=400, detail="CNPJ inválido")

    df = _build_operadoras_view()
    row = df[df["cnpj"] == cnpj_norm]
    if row.empty:
        raise HTTPException(status_code=404, detail="Operadora não encontrada")
    return row.iloc[0].to_dict()


@app.get("/api/operadoras/{cnpj}/despesas")
def get_despesas_operadora(cnpj: str):
    cnpj_norm = _normalize_cnpj(cnpj)
    if not cnpj_norm:
        raise HTTPException(status_code=400, detail="CNPJ inválido")

    cons = load_consolidado()
    if cons.empty:
        return {"data": []}

    data = (
        cons[cons["cnpj"] == cnpj_norm]
        .groupby(["ano", "trimestre"], dropna=False)["valor_despesas"]
        .sum()
        .reset_index()
        .sort_values(["ano", "trimestre"])
        .rename(columns={"valor_despesas": "total_despesas"})
        .to_dict(orient="records")
    )
    return {"data": data}


@app.get("/api/estatisticas")
def get_estatisticas():
    stats = _get_stats_cached()
    stats["generated_at"] = int(time.time())
    return stats
