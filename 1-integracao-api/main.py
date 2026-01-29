import os
import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
from zipfile import ZipFile
import io
import zipfile
import pandas as pd
import unicodedata
import shutil

BASE_URL = "https://dadosabertos.ans.gov.br/FTP/PDA/demonstracoes_contabeis/"

DEFAULT_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "10"))
VERIFY_SSL = os.getenv("HTTP_VERIFY", "false").strip().lower() in ("1", "true", "yes")
MAX_RETRIES = int(os.getenv("HTTP_RETRIES", "3"))
BACKOFF = float(os.getenv("HTTP_BACKOFF", "0.5"))
USER_AGENT = os.getenv("HTTP_USER_AGENT", "intuitive-care-bot/1.0 (+requests)")
DEBUG_LOG = os.getenv("DEBUG_LOG", "false").strip().lower() in ("1", "true", "yes")


def get_http_session():
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    retry = Retry(
        total=MAX_RETRIES,
        connect=MAX_RETRIES,
        read=MAX_RETRIES,
        status=MAX_RETRIES,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET", "HEAD"]),
        backoff_factor=BACKOFF,
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.verify = VERIFY_SSL
    return s


SESSION = get_http_session()

def get_soup(url):
    try:
        response = SESSION.get(url, timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
        return BeautifulSoup(response.text, 'html.parser')
    except Exception as e:
        print(f"Erro ao acessar {url}: {e}")
        return None

def get_last_3_quarters_urls():
    soup_root = get_soup(BASE_URL)
    if not soup_root:
        return []
    
    year_links = []
    for link in soup_root.find_all('a', href=True):
        href = link['href']
        if re.match(r'^\d{4}/$', href):
            year_links.append(href)
    
    year_links.sort(key=lambda x: int(x.strip('/')), reverse=True)
    
    quarter_urls = []
    
    for year_folder in year_links:
        year_url = urljoin(BASE_URL, year_folder)
        print(f"Verificando ano: {year_folder}")
        
        soup_year = get_soup(year_url)
        if not soup_year:
            continue

        
        zip_quarters = [] 
        for link in soup_year.find_all('a', href=True):
            href = link['href']
            m = re.match(r'^([1-4])T(\d{4})\.zip$', href, re.IGNORECASE)
            if m:
                q = int(m.group(1))
                y = int(m.group(2))
                try:
                    if y == int(year_folder.strip('/')):
                        zip_quarters.append((q, href))
                except Exception:
                    pass

        if zip_quarters:
            zip_quarters.sort(key=lambda t: t[0], reverse=True)
            for q, href in zip_quarters:
                full_quarter_url = urljoin(year_url, href)
                quarter_urls.append(full_quarter_url)
                if len(quarter_urls) >= 3:
                    return quarter_urls
        else:
            folder_quarters = []
            for link in soup_year.find_all('a', href=True):
                href = link['href']
                if re.match(r'^[1-4]T\d{4}/?$', href, re.IGNORECASE):
                    if not href.endswith('/'):
                        href = href + '/'
                    folder_quarters.append(href)

            folder_quarters.sort(reverse=True)
            for q_folder in folder_quarters:
                full_quarter_url = urljoin(year_url, q_folder)
                quarter_urls.append(full_quarter_url)
                if len(quarter_urls) >= 3:
                    return quarter_urls

    return quarter_urls

def _ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def _strip_accents(s: str) -> str:
    if not isinstance(s, str):
        return s
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))

def _norm(s: str) -> str:
    if s is None:
        return ''
    return _strip_accents(s).lower()

def parse_period_from_url(url: str):
    m = re.search(r"([1-4])T(\d{4})", url)
    if m:
        return int(m.group(2)), int(m.group(1))
    return None, None

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
RAW_DIR = os.path.join(DATA_DIR, 'raw')
EXTRACT_DIR = os.path.join(DATA_DIR, 'extract')
OUT_DIR = os.path.join(DATA_DIR, 'normalized')
OUT_FILE = os.path.join(OUT_DIR, 'despesas_sinistros.csv')
CONSOLIDATED_CSV = os.path.join(OUT_DIR, 'consolidado_despesas.csv')
CONSOLIDATED_ZIP = os.path.join(OUT_DIR, 'consolidado_despesas.zip')
ISSUES_CSV = os.path.join(OUT_DIR, 'consolidado_despesas_issues.csv')

KEYWORDS = ["despesa", "despesas", "evento", "eventos", "sinistro", "sinistros"]

def download_zip(url: str, dest_dir: str) -> str | None:
    _ensure_dir(dest_dir)
    fname = url.rsplit('/', 1)[-1]
    dest_path = os.path.join(dest_dir, fname)
    try:
        with SESSION.get(url, timeout=max(30, DEFAULT_TIMEOUT), stream=True) as r:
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
    _ensure_dir(path)
    for member in zipf.infolist():
        member_path = os.path.join(path, member.filename)
        if not _is_within_directory(path, member_path):
            raise Exception("Tentativa de Zip-Slip detectada")
    zipf.extractall(path)

def extract_zip(zip_path: str, out_dir: str) -> str | None:
    _ensure_dir(out_dir)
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
    name = _norm(os.path.basename(path))
    return any(k in name for k in KEYWORDS)

def _header_or_sample_matches(path: str) -> bool:
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".csv", ".txt"):
            df = pd.read_csv(path, sep=None, engine="python", dtype=str, nrows=50)
        elif ext in (".xlsx", ".xlsm", ".xltx", ".xltm"):
            df = pd.read_excel(path, dtype=str, nrows=50)
        else:
            return False
    except Exception:
        return False
    
    norm_cols = [_norm(c) for c in df.columns]
    for k in KEYWORDS:
        if any(k in c for c in norm_cols):
            return True
    
    try:
        sample_text = " ".join(
            _norm(str(v)) for v in df.head(20).astype(str).fillna("").values.ravel().tolist()
        )
        return any(k in sample_text for k in KEYWORDS)
    except Exception:
        return False

ALLOWED_EXTS = (".csv", ".txt", ".xlsx", ".xlsm", ".xltx", ".xltm")

def discover_candidate_files(root_dir: str) -> list[str]:
    by_name = []
    tabular = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            if file_matches_keywords(full):
                by_name.append(full)
            elif os.path.splitext(full)[1].lower() in ALLOWED_EXTS:
                tabular.append(full)

    if by_name:
        return by_name
    
    return tabular

def find_best_column(cols: list[str], patterns: list[str]) -> str | None:
    norm_cols = [(_norm(c), c) for c in cols]
    pats = [re.compile(p, flags=re.IGNORECASE) for p in patterns]
    for p in pats:
        for nc, original in norm_cols:
            if p.search(nc):
                return original
    return None

def normalize_dataframe(df: pd.DataFrame, *, ano: int | None, trimestre: int | None, arquivo: str) -> pd.DataFrame:
    cols = list(df.columns)
    valor_col = find_best_column(cols, [r"\bvalor(es)?\b", r"\bvlr?\b", r"despesa", r"total"]) or None
    desc_col = find_best_column(cols, [r"descricao", r"conta", r"item", r"titulo"]) or None
    ans_col = find_best_column(cols, [r"registro\s*ans", r"\bans\b", r"codigo\s*ans"]) or None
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

def _filter_rows_by_keywords(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    mask = pd.Series(False, index=df.index)
    obj_cols = [c for c in df.columns if df[c].dtype == object]
    for c in obj_cols:
        try:
            col_norm = df[c].astype(str).map(_norm)
            for k in KEYWORDS:
                mask = mask | col_norm.str.contains(k, na=False)
        except Exception:
            continue
    return df[mask]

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
                    if DEBUG_LOG:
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
                if df.empty and DEBUG_LOG:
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
            if df.empty and DEBUG_LOG:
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
    raw_q_dir = os.path.join(RAW_DIR, f"{ano}-{tri}T")
    ext_q_dir = os.path.join(EXTRACT_DIR, f"{ano}-{tri}T")
    _ensure_dir(OUT_DIR)
    _ensure_dir(raw_q_dir)
    _ensure_dir(ext_q_dir)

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
                fpath = os.path.join(dirpath, fn)
                try:
                    ext = os.path.splitext(fpath)[1].lower()
                    if ext in (".csv", ".txt"):
                        dfp = pd.read_csv(fpath, sep=None, engine="python", dtype=str, nrows=2)
                        print("   colunas:", list(dfp.columns))
                    elif ext in (".xlsx", ".xlsm", ".xltx", ".xltm"):
                        dfp = pd.read_excel(fpath, dtype=str, nrows=2)
                        print("   colunas:", list(dfp.columns))
                except Exception as e:
                    print("   (falha ao ler amostra:", e, ")")
                listed += 1
                if listed >= 20:
                    print(" ... (lista truncada)")
                    break
            if listed >= 20:
                break
        return

    out_exists = os.path.exists(OUT_FILE)
    for f in files:
        df_norm = process_file(f, ano=ano, trimestre=tri)
        if df_norm.empty:
            continue
        df_norm.to_csv(OUT_FILE, index=False, mode='a', header=not out_exists)
        out_exists = True

def run_pipeline():
    urls = get_last_3_quarters_urls()
    if not urls:
        print("Nenhuma URL de trimestre encontrada.")
        return
    for u in urls:
        process_quarter_zip(u)

def load_operadoras_mapping() -> pd.DataFrame:
    # Estratégia: carrega a partir de URL fornecida via env, ou arquivo local, com detecção de colunas
    src_url = os.getenv("OPERADORAS_CSV_URL", "").strip()
    local_path = os.getenv("OPERADORAS_CSV_PATH", "").strip()

    def _normalize_operadoras_df(df: pd.DataFrame) -> pd.DataFrame:
        cols = list(df.columns)
        reg_col = find_best_column(cols, [r"registro\s*ans", r"\bans\b", r"codigo\s*ans", r"cod.*ans"]) or None
        cnpj_col = find_best_column(cols, [r"cnpj"]) or None
        razao_col = find_best_column(cols, [r"razao\s*social", r"nome\s*empresarial", r"razao"]) or None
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
        # Remove linhas sem registro_ans
        out = out[out["registro_ans"].str.len() > 0].drop_duplicates()
        return out

    # 1) URL explícita
    if src_url:
        try:
            df = pd.read_csv(src_url, sep=None, engine="python", dtype=str)
            return _normalize_operadoras_df(df)
        except Exception as e:
            print(f"[WARN] Falha ao baixar operadoras de URL: {e}")
    # 2) Caminho local explícito
    if local_path and os.path.exists(local_path):
        try:
            df = pd.read_csv(local_path, sep=None, engine="python", dtype=str)
            return _normalize_operadoras_df(df)
        except Exception as e:
            print(f"[WARN] Falha ao ler operadoras de arquivo local: {e}")
    # 3) Tentativas de URLs conhecidas (pode variar ao longo do tempo)
    guessed_urls = [
        # Adicione aqui URLs conhecidas do portal ANS quando disponíveis
    ]
    for u in guessed_urls:
        try:
            df = pd.read_csv(u, sep=None, engine="python", dtype=str)
            mapped = _normalize_operadoras_df(df)
            if not mapped.empty:
                return mapped
        except Exception:
            continue
    print("[WARN] Mapeamento de operadoras indisponível; CNPJ/RazaoSocial podem ficar vazios.")
    return pd.DataFrame(columns=["registro_ans","cnpj","razao_social"])  # vazio

def quarter_from_month(m: int) -> int | None:
    if 1 <= m <= 3:
        return 1
    if 4 <= m <= 6:
        return 2
    if 7 <= m <= 9:
        return 3
    if 10 <= m <= 12:
        return 4
    return None

def parse_competencia_quarter(s: str) -> tuple[int | None, int | None]:
    if not isinstance(s, str) or not s.strip():
        return None, None
    st = _norm(s)
    # formatos comuns: mm/aaaa, aaaa-mm, aaaa/mm, mm-aaaa
    m = re.search(r"\b(\d{1,2})[\-\/]?(\d{4})\b", st)
    if m:
        month = int(m.group(1))
        year = int(m.group(2))
        return year, quarter_from_month(month)
    m = re.search(r"\b(\d{4})[\-\/]?(\d{1,2})\b", st)
    if m:
        year = int(m.group(1))
        month = int(m.group(2))
        return year, quarter_from_month(month)
    return None, None

def consolidate_and_analyze():
    _ensure_dir(OUT_DIR)
    # 1) Carregar normalizado
    if not os.path.exists(OUT_FILE):
        print(f"[INFO] Arquivo normalizado ausente: {OUT_FILE}. Nada a consolidar.")
        # ainda assim gera CSV vazio com cabeçalho requerido
        pd.DataFrame(columns=["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]).to_csv(CONSOLIDATED_CSV, index=False)
        # gera issues vazio
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(ISSUES_CSV, index=False)
        # zip
        with zipfile.ZipFile(CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(CONSOLIDATED_CSV, arcname=os.path.basename(CONSOLIDATED_CSV))
        return
    df = pd.read_csv(OUT_FILE, dtype={"ano":"Int64","trimestre":"Int64"})
    if df.empty:
        print("[INFO] Nenhuma linha normalizada; gerando consolidado vazio.")
        pd.DataFrame(columns=["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]).to_csv(CONSOLIDATED_CSV, index=False)
        # gera issues vazio
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(ISSUES_CSV, index=False)
        with zipfile.ZipFile(CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(CONSOLIDATED_CSV, arcname=os.path.basename(CONSOLIDATED_CSV))
        return
    # 2) Join com operadoras (REGISTRO_ANS -> CNPJ/Razao)
    oper = load_operadoras_mapping()
    if not oper.empty:
        df = df.merge(oper, how="left", left_on=df["registro_ans"].astype(str).str.extract(r"(\d+)")[0], right_on="registro_ans", suffixes=("",""))
        # após merge, colunas: cnpj, razao_social
    else:
        df["cnpj"] = None
        df["razao_social"] = None

    # 3) Inconsistências
    issues = []
    # 3.1) CNPJs duplicados com razões sociais diferentes
    cnpj_variants = df.dropna(subset=["cnpj"]).groupby("cnpj")["razao_social"].nunique().reset_index(name="razoes")
    prob_multi_razao = set(cnpj_variants.loc[cnpj_variants["razoes"] > 1, "cnpj"].astype(str).tolist())
    if prob_multi_razao:
        issues.append(pd.DataFrame({
            "tipo":"CNPJ_MULTIPLAS_RAZOES",
            "cnpj": list(prob_multi_razao)
        }))
        # Estratégia: manter a razão social mais frequente por CNPJ
        top_name = (
            df.dropna(subset=["cnpj","razao_social"]) 
              .groupby(["cnpj","razao_social"]).size().reset_index(name="freq")
              .sort_values(["cnpj","freq"], ascending=[True, False])
        )
        prefer = top_name.drop_duplicates("cnpj")[ ["cnpj","razao_social"] ]
        df = df.drop(columns=["razao_social"]).merge(prefer, on="cnpj", how="left")

    # 3.2) Valores zerados ou negativos
    bad_values = df[df["valor"]<=0] if "valor" in df else pd.DataFrame()
    if not bad_values.empty:
        tmp = bad_values[["cnpj","razao_social","trimestre","ano","valor"]].copy()
        tmp["tipo"] = "VALOR_NAO_POSITIVO"
        issues.append(tmp)

    # 3.3) Trimestres com formato de data inconsistentes (competencia conflita)
    if "competencia" in df:
        comp = df["competencia"].fillna("")
        parsed = comp.apply(parse_competencia_quarter)
        comp_ano = parsed.apply(lambda x: x[0])
        comp_tri = parsed.apply(lambda x: x[1])
        mask_conf = (
            comp_ano.notna() & comp_tri.notna() &
            (comp_ano.astype("Int64") != df["ano"]) |
            (comp_tri.astype("Int64") != df["trimestre"]) 
        )
        inconsistent = df[mask_conf]
        if not inconsistent.empty:
            tmp = inconsistent[["cnpj","razao_social","trimestre","ano","competencia"]].copy()
            tmp["tipo"] = "COMPETENCIA_INCONSISTENTE"
            issues.append(tmp)

    # 4) Agregar e montar CSV final
    # ValorDespesas = soma de 'valor' por CNPJ, RazaoSocial, Ano, Trimestre
    aggregated = (
        df.assign(CNPJ=df.get("cnpj"), RazaoSocial=df.get("razao_social"),
                  Ano=df.get("ano"), Trimestre=df.get("trimestre"), ValorDespesas=df.get("valor"))
          [["CNPJ","RazaoSocial","Trimestre","Ano","ValorDespesas"]]
          .groupby(["CNPJ","RazaoSocial","Trimestre","Ano"], dropna=False, as_index=False)
          .sum(numeric_only=True)
    )
    aggregated.to_csv(CONSOLIDATED_CSV, index=False)

    # 5) Gravar issues
    if issues:
        issues_df = pd.concat(issues, ignore_index=True, sort=False)
        issues_df.to_csv(ISSUES_CSV, index=False)
    else:
        # cria arquivo vazio com cabeçalhos padrão
        pd.DataFrame(columns=["tipo","cnpj","razao_social","trimestre","ano","valor","competencia"]).to_csv(ISSUES_CSV, index=False)

    # 6) Compactar CSV final
    with zipfile.ZipFile(CONSOLIDATED_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(CONSOLIDATED_CSV, arcname=os.path.basename(CONSOLIDATED_CSV))


if __name__ == "__main__":
    import urllib3
    if not VERIFY_SSL:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning) 
    
    urls_finais = get_last_3_quarters_urls()
    print("\n--- URLs Encontradas ---")
    for url in urls_finais:
        print(url)
    
    print("\n--- Iniciando processamento incremental ---")
    run_pipeline()

    print("\n--- Consolidando e analisando inconsistências ---")
    consolidate_and_analyze()