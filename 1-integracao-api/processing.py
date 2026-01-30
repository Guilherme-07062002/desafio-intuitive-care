import os
import re
import zipfile
from zipfile import ZipFile
import pandas as pd

import config
from http_client import SESSION
from scraper import get_last_3_quarters_urls
from utils import ensure_dir, norm, find_best_column, parse_period_from_url


def download_zip(url: str, dest_dir: str) -> str | None:
    ensure_dir(dest_dir)
    fname = url.rsplit('/', 1)[-1]
    dest_path = os.path.join(dest_dir, fname)
    try:
        with SESSION.get(url, timeout=max(30, config.DEFAULT_TIMEOUT), stream=True) as r:
            r.raise_for_status()
            with open(dest_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        return dest_path
    except Exception as e:
        print(f"Falha no download {url}: {e}")
        return None


def _is_within_directory(directory: str, target: str) -> bool:
    abs_directory = os.path.abspath(directory)
    abs_target = os.path.abspath(target)
    return os.path.commonprefix([abs_directory, abs_target]) == abs_directory


def safe_extract(zipf: ZipFile, path: str):
    ensure_dir(path)
    for member in zipf.infolist():
        member_path = os.path.join(path, member.filename)
        if not _is_within_directory(path, member_path):
            raise Exception("Tentativa de Zip-Slip detectada")
    zipf.extractall(path)


def extract_zip(zip_path: str, out_dir: str) -> str | None:
    ensure_dir(out_dir)
    try:
        with ZipFile(zip_path) as zf:
            base = os.path.splitext(os.path.basename(zip_path))[0]
            target = os.path.join(out_dir, base)
            safe_extract(zf, target)
            return target
    except zipfile.BadZipFile:
        print(f"Arquivo ZIP inválido: {zip_path}")
        return None
    except Exception as e:
        print(f"Falha ao extrair {zip_path}: {e}")
        return None


def file_matches_keywords(path: str) -> bool:
    name = norm(os.path.basename(path))
    return any(k in name for k in config.KEYWORDS)


def discover_candidate_files(root_dir: str) -> list[str]:
    by_name = []
    tabular = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            if file_matches_keywords(full):
                by_name.append(full)
            elif os.path.splitext(full)[1].lower() in config.ALLOWED_EXTS:
                tabular.append(full)
    if by_name:
        return by_name
    return tabular


def _filter_rows_by_keywords(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    mask = pd.Series(False, index=df.index)
    evento_terms = ["evento", "eventos", "sinistro", "sinistros"]
    evento_regex = "|".join(evento_terms)
    # Critério adicional por códigos contábeis (quando configurado)
    if config.SINISTRO_CODE_PREFIXES:
        code_col = find_best_column(
            list(df.columns),
            [r"conta.*contabil", r"cd[_\s]*conta", r"codigo.*conta", r"conta.*codigo"],
        )
        if code_col and code_col in df:
            prefixes = [re.sub(r"\D", "", p) for p in config.SINISTRO_CODE_PREFIXES]
            prefixes = [p for p in prefixes if p]
            if prefixes:
                try:
                    codes = df[code_col].astype(str).str.replace(r"\D", "", regex=True)
                    mask_code = codes.str.startswith(tuple(prefixes))
                    mask = mask | mask_code
                except Exception:
                    pass
    # Prioriza a coluna DESCRICAO quando presente
    if 'DESCRICAO' in df.columns:
        try:
            col_norm = df['DESCRICAO'].astype(str).map(norm)
            mask_event = col_norm.str.contains(evento_regex, na=False)
            mask_despesa_event = col_norm.str.contains("despesa", na=False) & mask_event
            # Excluir categorias claramente não relacionadas a eventos/sinistros
            excl_terms = [
                "administrativ", "financeir", "publicidad", "propagand", "tribut",
                "receit", "aplicacao", "aplicacoes", "juros", "variacao cambial",
            ]
            excl_regex = "|".join(excl_terms)
            mask_excl = col_norm.str.contains(excl_regex, na=False)
            mask = mask | ((mask_event | mask_despesa_event) & ~mask_excl)
        except Exception:
            pass
    # Fallback: escaneia todas colunas textuais (somente termos de evento/sinistro)
    if not mask.any():
        obj_cols = [c for c in df.columns if pd.api.types.is_object_dtype(df[c])]
        for c in obj_cols:
            try:
                col_norm = df[c].astype(str).map(norm)
                mask = mask | col_norm.str.contains(evento_regex, na=False)
            except Exception:
                continue
    return df[mask]


def normalize_dataframe(df: pd.DataFrame, *, ano: int | None, trimestre: int | None, arquivo: str) -> pd.DataFrame:
    cols = list(df.columns)
    valor_col = find_best_column(
        cols,
        [
            r"\bvalor(es)?\b",
            r"\bvlr?\b",
            r"despesa",
            r"total",
            r"vl[_ ]?saldo[_ ]?final",
            r"saldo[_ ]?final",
            r"vl[_ ]?saldo[_ ]?inicial",
        ],
    ) or None
    desc_col = find_best_column(cols, [r"descricao", r"conta", r"item", r"titulo"]) or None
    ans_col = find_best_column(cols, [r"registro\s*ans", r"\bans\b", r"codigo\s*ans", r"reg[_ ]?ans"]) or None
    comp_col = find_best_column(cols, [r"competencia", r"periodo", r"mes", r"ano"]) or None

    out = pd.DataFrame()
    if valor_col and valor_col in df:
        out["valor"] = pd.to_numeric(df[valor_col].astype(str).str.replace(".", "", regex=False).str.replace(",", "."), errors="coerce")
    else:
        num_cols = df.select_dtypes(include=['number']).columns.tolist()
        if num_cols:
            out["valor"] = pd.to_numeric(df[num_cols[0]], errors="coerce")
        else:
            out["valor"] = pd.Series(dtype="float64")

    if desc_col and desc_col in df:
        out["descricao"] = df[desc_col].astype(str)
    else:
        str_candidate = None
        for c in df.columns:
            if df[c].dtype == object:
                str_candidate = c
                break
        out["descricao"] = df[str_candidate].astype(str) if str_candidate else ""

    if ans_col and ans_col in df:
        out["registro_ans"] = df[ans_col].astype(str)
    else:
        out["registro_ans"] = None

    if comp_col and comp_col in df:
        out["competencia"] = df[comp_col].astype(str)
    else:
        out["competencia"] = None

    out["ano"] = ano
    out["trimestre"] = trimestre
    out["arquivo"] = os.path.basename(arquivo)
    out = out[~out["valor"].isna()].copy()
    return out


def process_file(path: str, *, ano: int | None, trimestre: int | None) -> pd.DataFrame:
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".csv", ".txt"):
            try:
                chunks = pd.read_csv(path, sep=None, engine="python", dtype=str, chunksize=100_000)
                acc = []
                for ch in chunks:
                    ch = _filter_rows_by_keywords(ch)
                    if ch.empty:
                        continue
                    df_chunk = normalize_dataframe(ch, ano=ano, trimestre=trimestre, arquivo=path)
                    if not df_chunk.empty:
                        acc.append(df_chunk)
                if acc:
                    return pd.concat(acc, ignore_index=True)
                else:
                    if config.DEBUG_LOG:
                        try:
                            sample = pd.read_csv(path, sep=None, engine="python", dtype=str, nrows=10)
                            print(f"[DEBUG] (chunks) Sem match em {os.path.basename(path)}. Colunas: {list(sample.columns)}")
                            for c in ["DESCRICAO", "CD_CONTA_CONTABIL"]:
                                if c in sample.columns:
                                    print(f"[DEBUG] {c} amostra: ", sample[c].head(5).tolist())
                        except Exception as e:
                            print(f"[DEBUG] Falha amostra {path}: {e}")
                    return pd.DataFrame(columns=["valor","descricao","registro_ans","competencia","ano","trimestre","arquivo"])
            except ValueError:
                df = pd.read_csv(path, sep=None, engine="python", dtype=str)
                df = _filter_rows_by_keywords(df)
                if df.empty and config.DEBUG_LOG:
                    try:
                        sample = pd.read_csv(path, sep=None, engine="python", dtype=str, nrows=10)
                        print(f"[DEBUG] Sem match em {os.path.basename(path)}. Colunas: {list(sample.columns)}")
                        for c in ["DESCRICAO", "CD_CONTA_CONTABIL"]:
                            if c in sample.columns:
                                print(f"[DEBUG] {c} amostra: ", sample[c].head(5).tolist())
                    except Exception as e:
                        print(f"[DEBUG] Falha amostra {path}: {e}")
                return normalize_dataframe(df, ano=ano, trimestre=trimestre, arquivo=path)
        elif ext in (".xlsx", ".xlsm", ".xltx", ".xltm"):
            df = pd.read_excel(path, dtype=str)
            df = _filter_rows_by_keywords(df)
            if df.empty and config.DEBUG_LOG:
                try:
                    sample = pd.read_excel(path, dtype=str, nrows=10)
                    print(f"[DEBUG] Sem match em {os.path.basename(path)}. Colunas: {list(sample.columns)}")
                    for c in ["DESCRICAO", "CD_CONTA_CONTABIL"]:
                        if c in sample.columns:
                            print(f"[DEBUG] {c} amostra: ", sample[c].head(5).tolist())
                except Exception as e:
                    print(f"[DEBUG] Falha amostra {path}: {e}")
            return normalize_dataframe(df, ano=ano, trimestre=trimestre, arquivo=path)
        else:
            return pd.DataFrame(columns=["valor","descricao","registro_ans","competencia","ano","trimestre","arquivo"])
    except Exception as e:
        print(f"Falha ao processar {path}: {e}")
        return pd.DataFrame(columns=["valor","descricao","registro_ans","competencia","ano","trimestre","arquivo"])


def process_quarter_zip(url: str):
    ano, tri = parse_period_from_url(url)
    print(f"Processando trimestre: {tri}T{ano} -> {url}")
    raw_q_dir = os.path.join(config.RAW_DIR, f"{ano}-{tri}T")
    ext_q_dir = os.path.join(config.EXTRACT_DIR, f"{ano}-{tri}T")
    ensure_dir(config.OUT_DIR)
    ensure_dir(raw_q_dir)
    ensure_dir(ext_q_dir)

    zip_path = download_zip(url, raw_q_dir)
    if not zip_path:
        return
    extracted_root = extract_zip(zip_path, ext_q_dir)
    if not extracted_root:
        return

    files = discover_candidate_files(extracted_root)
    if not files:
        print("Nenhum arquivo candidato encontrado por nome ou conteúdo; ignorando este trimestre.")
        listed = 0
        for dirpath, _, filenames in os.walk(extracted_root):
            for fn in filenames:
                print(" - arquivo extraído:", os.path.join(dirpath, fn))
                listed += 1
                if listed >= 20:
                    print(" ... (lista truncada)")
                    break
            if listed >= 20:
                break
        return

    out_exists = os.path.exists(config.OUT_FILE)
    for f in files:
        df_norm = process_file(f, ano=ano, trimestre=tri)
        if df_norm.empty:
            continue
        df_norm.to_csv(config.OUT_FILE, index=False, mode='a', header=not out_exists)
        out_exists = True


def run_pipeline():
    # Tornar execução idempotente: recriar arquivo normalizado a cada run
    import os
    os.makedirs(config.OUT_DIR, exist_ok=True)
    if os.path.exists(config.OUT_FILE):
        try:
            os.remove(config.OUT_FILE)
        except Exception as e:
            print(f"[WARN] Não foi possível remover arquivo normalizado existente: {e}")
    urls = get_last_3_quarters_urls()
    if not urls:
        print("Nenhuma URL de trimestre encontrada.")
        return
    for u in urls:
        process_quarter_zip(u)
