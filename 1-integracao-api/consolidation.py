import os
import zipfile
import pandas as pd

import config
from utils import parse_competencia_quarter


def load_operadoras_mapping() -> pd.DataFrame:
    src_url = os.getenv("OPERADORAS_CSV_URL", "").strip()
    local_path = os.getenv("OPERADORAS_CSV_PATH", "").strip()

    def _read_operadoras_csv(path_or_url: str) -> pd.DataFrame:
        # Prioriza UTF-8 (cadastro ANS atual), com fallback para Latin-1
        try:
            return pd.read_csv(path_or_url, sep=None, engine="python", dtype=str, encoding="utf-8")
        except Exception:
            return pd.read_csv(path_or_url, sep=None, engine="python", dtype=str, encoding="latin1")

    def _normalize_operadoras_df(df: pd.DataFrame) -> pd.DataFrame:
        from utils import find_best_column
        cols = list(df.columns)
        reg_col = find_best_column(
            cols,
            [
                r"registro\s*ans",
                r"\bans\b",
                r"codigo\s*ans",
                r"cod.*ans",
                r"registro[_\s]*operadora",
            ],
        ) or None
        cnpj_col = find_best_column(cols, [r"cnpj"]) or None
        razao_col = find_best_column(
            cols,
            [r"razao[_\s]*social", r"nome\s*empresarial", r"razao"],
        ) or None
        if not reg_col:
            return pd.DataFrame(columns=["registro_ans","cnpj","razao_social"])  # vazio
        out = pd.DataFrame()
        out["registro_ans"] = df[reg_col].astype(str).str.extract(r"(\d+)").fillna("")
        if cnpj_col and cnpj_col in df:
            out["cnpj"] = df[cnpj_col].astype(str).str.replace(r"\D", "", regex=True)
        else:
            out["cnpj"] = None
        if razao_col and razao_col in df:
            out["razao_social"] = df[razao_col].astype(str)
        else:
            out["razao_social"] = None
        out = out[out["registro_ans"].str.len() > 0].drop_duplicates()
        return out

    if src_url:
        try:
            df = _read_operadoras_csv(src_url)
            return _normalize_operadoras_df(df)
        except Exception as e:
            print(f"[WARN] Falha ao baixar operadoras de URL: {e}")
    if local_path and os.path.exists(local_path):
        try:
            df = _read_operadoras_csv(local_path)
            return _normalize_operadoras_df(df)
        except Exception as e:
            print(f"[WARN] Falha ao ler operadoras de arquivo local: {e}")
    # Fallback padrão (ANS): concatena ativas + canceladas
    fallback_frames = []
    for url in config.DEFAULT_OPERADORAS_URLS:
        try:
            df = _read_operadoras_csv(url)
            fallback_frames.append(_normalize_operadoras_df(df))
        except Exception as e:
            print(f"[WARN] Falha ao baixar operadoras padrão {url}: {e}")
    if fallback_frames:
        merged = pd.concat(fallback_frames, ignore_index=True)
        return merged.drop_duplicates()

    print("[WARN] Mapeamento de operadoras indisponível; CNPJ/RazaoSocial podem ficar vazios.")
    return pd.DataFrame(columns=["registro_ans","cnpj","razao_social"])  # vazio


def consolidate_and_analyze():
    from utils import ensure_dir
    ensure_dir(config.OUT_DIR)

    if not os.path.exists(config.OUT_FILE):
        print(f"[INFO] Arquivo normalizado ausente: {config.OUT_FILE}. Nada a consolidar.")
        pd.DataFrame(columns=["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]).to_csv(config.CONSOLIDATED_CSV, index=False)
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(config.ISSUES_CSV, index=False)
        with zipfile.ZipFile(config.CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(config.CONSOLIDATED_CSV, arcname=os.path.basename(config.CONSOLIDATED_CSV))
        return

    df = pd.read_csv(config.OUT_FILE, dtype={"ano":"Int64","trimestre":"Int64"})
    if df.empty:
        print("[INFO] Nenhuma linha normalizada; gerando consolidado vazio.")
        pd.DataFrame(columns=["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]).to_csv(config.CONSOLIDATED_CSV, index=False)
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(config.ISSUES_CSV, index=False)
        with zipfile.ZipFile(config.CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(config.CONSOLIDATED_CSV, arcname=os.path.basename(config.CONSOLIDATED_CSV))
        return

    oper = load_operadoras_mapping()
    if not oper.empty:
        df["registro_ans_key"] = df["registro_ans"].astype(str).str.extract(r"(\d+)")[0]
        df = df.merge(
            oper,
            how="left",
            left_on="registro_ans_key",
            right_on="registro_ans",
            suffixes=("", "_oper"),
        )
        df = df.drop(columns=["registro_ans_key"])
    else:
        df["cnpj"] = None
        df["razao_social"] = None

    issues = []
    cnpj_variants = df.dropna(subset=["cnpj"]).groupby("cnpj")["razao_social"].nunique().reset_index(name="razoes")
    prob_multi_razao = set(cnpj_variants.loc[cnpj_variants["razoes"] > 1, "cnpj"].astype(str).tolist())
    if prob_multi_razao:
        issues.append(pd.DataFrame({"tipo":"CNPJ_MULTIPLAS_RAZOES","cnpj": list(prob_multi_razao)}))
        top_name = (
            df.dropna(subset=["cnpj","razao_social"]).groupby(["cnpj","razao_social"]).size().reset_index(name="freq")
              .sort_values(["cnpj","freq"], ascending=[True, False])
        )
        prefer = top_name.drop_duplicates("cnpj")[ ["cnpj","razao_social"] ]
        df = df.drop(columns=["razao_social"]).merge(prefer, on="cnpj", how="left")

    bad_values = df[df["valor"]<=0] if "valor" in df else pd.DataFrame()
    if not bad_values.empty:
        tmp = bad_values[["cnpj","razao_social","trimestre","ano","valor"]].copy()
        tmp["tipo"] = "VALOR_NAO_POSITIVO"
        issues.append(tmp)

    if "competencia" in df:
        comp = df["competencia"].fillna("")
        parsed = comp.apply(parse_competencia_quarter)
        comp_ano = parsed.apply(lambda x: x[0])
        comp_tri = parsed.apply(lambda x: x[1])
        mask_conf = (
            comp_ano.notna()
            & comp_tri.notna()
            & (
                (comp_ano.astype("Int64") != df["ano"])
                | (comp_tri.astype("Int64") != df["trimestre"])
            )
        )
        inconsistent = df[mask_conf]
        if not inconsistent.empty:
            tmp = inconsistent[["cnpj","razao_social","trimestre","ano","competencia"]].copy()
            tmp["tipo"] = "COMPETENCIA_INCONSISTENTE"
            issues.append(tmp)

    aggregated = (
        df.assign(CNPJ=df.get("cnpj"), RazaoSocial=df.get("razao_social"),
                  Ano=df.get("ano"), Trimestre=df.get("trimestre"), ValorDespesas=df.get("valor"))
          [["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]]
          .groupby(["CNPJ","RazaoSocial","Trimestre","Ano"], dropna=False, as_index=False)
          .sum(numeric_only=True)
    )
    aggregated.to_csv(config.CONSOLIDATED_CSV, index=False)

    if issues:
        issues_df = pd.concat(issues, ignore_index=True, sort=False)
        issues_df.to_csv(config.ISSUES_CSV, index=False)
    else:
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(config.ISSUES_CSV, index=False)

    with zipfile.ZipFile(config.CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(config.CONSOLIDATED_CSV, arcname=os.path.basename(config.CONSOLIDATED_CSV))
