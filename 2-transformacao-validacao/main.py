import argparse
import os
import re
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup


BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
OUT_DIR = os.path.join(DATA_DIR, "output")
LOCAL_OPERADORAS = os.path.join(DATA_DIR, "input", "Relatorio_cadop.csv")
INPUT_DEFAULT = os.path.join(
	BASE_DIR,
	"..",
	"1-integracao-api",
	"data",
	"normalized",
	"consolidado_despesas.csv",
)

OPERADORAS_DIR_URL = "https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/"


def ensure_dir(path: str) -> None:
	os.makedirs(path, exist_ok=True)


def strip_accents(s: str) -> str:
	try:
		import unicodedata
		return "".join(
			c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
		)
	except Exception:
		return s


def norm(s: str) -> str:
	if s is None:
		return ""
	return strip_accents(str(s)).lower().strip()


def find_best_column(cols: list[str], patterns: list[str]) -> str | None:
	norm_cols = [(norm(c), c) for c in cols]
	pats = [re.compile(p, flags=re.IGNORECASE) for p in patterns]
	for p in pats:
		for nc, original in norm_cols:
			if p.search(nc):
				return original
	return None


def normalize_cnpj(value: str | None) -> str | None:
	if value is None:
		return None
	digits = re.sub(r"\D", "", str(value))
	return digits if digits else None


def is_valid_cnpj(value: str | None) -> bool:
	if not value:
		return False
	cnpj = normalize_cnpj(value)
	if not cnpj or len(cnpj) != 14:
		return False
	if cnpj == cnpj[0] * 14:
		return False

	def calc_digit(cnpj_base: str, multipliers: list[int]) -> str:
		total = sum(int(d) * m for d, m in zip(cnpj_base, multipliers))
		r = total % 11
		return "0" if r < 2 else str(11 - r)

	mult1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
	mult2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
	d1 = calc_digit(cnpj[:12], mult1)
	d2 = calc_digit(cnpj[:12] + d1, mult2)
	return cnpj[-2:] == d1 + d2


def get_operadoras_csv_url() -> str | None:
	try:
		resp = requests.get(OPERADORAS_DIR_URL, timeout=30)
		resp.raise_for_status()
		soup = BeautifulSoup(resp.text, "html.parser")
		links = [a.get("href") for a in soup.find_all("a", href=True)]
		csv_links = [l for l in links if l and l.lower().endswith(".csv")]
		if not csv_links:
			return None
		prefer = None
		for l in csv_links:
			if "relatorio_cadop" in l.lower():
				prefer = l
				break
		chosen = prefer or csv_links[0]
		return urljoin(OPERADORAS_DIR_URL, chosen)
	except Exception as e:
		print(f"[WARN] Falha ao obter URL do cadastro: {e}")
		return None


def download_csv(url: str, dest_path: str) -> str | None:
	try:
		resp = requests.get(url, timeout=60, stream=True)
		resp.raise_for_status()
		ensure_dir(os.path.dirname(dest_path))
		with open(dest_path, "wb") as f:
			for chunk in resp.iter_content(chunk_size=1024 * 1024):
				if chunk:
					f.write(chunk)
		return dest_path
	except Exception as e:
		print(f"[WARN] Falha ao baixar CSV: {e}")
		return None


def load_operadoras_df(path: str) -> pd.DataFrame:
	try:
		return pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8")
	except Exception:
		return pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="latin1")


def normalize_operadoras(df: pd.DataFrame) -> pd.DataFrame:
	cols = list(df.columns)
	reg_col = find_best_column(
		cols,
		[r"registro\s*ans", r"\bans\b", r"codigo\s*ans", r"registro[_\s]*operadora"],
	)
	cnpj_col = find_best_column(cols, [r"cnpj"])
	mod_col = find_best_column(cols, [r"modalidade"])
	uf_col = find_best_column(cols, [r"\buf\b", r"estado", r"sigla\s*uf"]) 

	if not reg_col or not cnpj_col:
		return pd.DataFrame(columns=["cnpj", "registro_ans", "modalidade", "uf"])

	out = pd.DataFrame()
	out["registro_ans"] = df[reg_col].astype(str).str.extract(r"(\d+)").fillna("")
	out["cnpj"] = df[cnpj_col].astype(str).str.replace(r"\D", "", regex=True)
	out["modalidade"] = df[mod_col].astype(str) if mod_col else None
	out["uf"] = df[uf_col].astype(str) if uf_col else None
	out = out[out["cnpj"].str.len() > 0]
	out = out[out["registro_ans"].str.len() > 0]
	return out


def dedupe_operadoras(df: pd.DataFrame) -> pd.DataFrame:
	if df.empty:
		return df
	freq = (
		df.groupby(["cnpj", "registro_ans", "modalidade", "uf"], dropna=False)
		.size()
		.reset_index(name="freq")
		.sort_values(["cnpj", "freq"], ascending=[True, False])
	)
	best = freq.drop_duplicates("cnpj")[["cnpj", "registro_ans", "modalidade", "uf"]]
	return best


def load_consolidado(path: str) -> pd.DataFrame:
	return pd.read_csv(path, dtype={"CNPJ": str, "RazaoSocial": str, "Ano": "Int64", "Trimestre": "Int64"})


def validate_and_enrich(df: pd.DataFrame, operadoras: pd.DataFrame) -> pd.DataFrame:
	out = df.copy()
	out["CNPJ"] = out["CNPJ"].where(out["CNPJ"].notna(), None)
	out["RazaoSocial"] = out["RazaoSocial"].where(out["RazaoSocial"].notna(), None)

	def _is_nonempty_text(x) -> bool:
		if x is None:
			return False
		s = str(x).strip()
		return s != "" and norm(s) not in ("nan", "none")

	out["cnpj_valido"] = out["CNPJ"].apply(is_valid_cnpj)
	out["valor_positivo"] = pd.to_numeric(out["ValorDespesas"], errors="coerce").fillna(0) > 0
	out["razao_social_valida"] = out["RazaoSocial"].apply(_is_nonempty_text)

	out["cnpj_clean"] = out["CNPJ"].apply(normalize_cnpj)

	if not operadoras.empty:
		oper = dedupe_operadoras(operadoras)
		out = out.merge(
			oper,
			how="left",
			left_on="cnpj_clean",
			right_on="cnpj",
			suffixes=("", "_oper"),
		)
		out = out.drop(columns=["cnpj"])
		out = out.rename(columns={"registro_ans": "RegistroANS", "modalidade": "Modalidade", "uf": "UF"})
	else:
		out["RegistroANS"] = None
		out["Modalidade"] = None
		out["UF"] = None

	out = out.drop(columns=["cnpj_clean"], errors="ignore")
	return out


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
	df = df.copy()
	df["RazaoSocialAgg"] = df.apply(
		lambda r: r["RazaoSocial"] if r.get("razao_social_valida", True) else "SEM_RAZAO_SOCIAL",
		axis=1,
	)
	df["UFAgg"] = df["UF"].apply(
		lambda x: x if x and norm(str(x)) not in ("nan", "none", "") else "SEM_CADASTRO"
	)

	df["ValorDespesas"] = pd.to_numeric(df["ValorDespesas"], errors="coerce").fillna(0)

	agg = (
		df.groupby(["RazaoSocialAgg", "UFAgg"], dropna=False)
		.agg(
			TotalDespesas=("ValorDespesas", "sum"),
			MediaDespesasTrimestre=("ValorDespesas", "mean"),
			DesvioPadraoDespesas=("ValorDespesas", lambda x: x.std(ddof=0)),
		)
		.reset_index()
		.rename(columns={"RazaoSocialAgg": "RazaoSocial", "UFAgg": "UF"})
	)

	agg = agg.sort_values("TotalDespesas", ascending=False)
	return agg


def run(input_csv: str, output_dir: str, operadoras_url: str | None):
	ensure_dir(output_dir)

	if not os.path.exists(input_csv):
		raise FileNotFoundError(f"CSV consolidado não encontrado: {input_csv}")

	oper_url = operadoras_url or get_operadoras_csv_url()
	oper_df = pd.DataFrame(columns=["cnpj", "registro_ans", "modalidade", "uf"])
	oper_loaded = False
	if oper_url:
		dest = os.path.join(DATA_DIR, "input", os.path.basename(oper_url))
		path = download_csv(oper_url, dest)
		if path and os.path.exists(path):
			oper_df = normalize_operadoras(load_operadoras_df(path))
			oper_loaded = not oper_df.empty

	if not oper_loaded and os.path.exists(LOCAL_OPERADORAS):
		oper_df = normalize_operadoras(load_operadoras_df(LOCAL_OPERADORAS))

	df = load_consolidado(input_csv)
	enriched = validate_and_enrich(df, oper_df)

	enriched_csv = os.path.join(output_dir, "consolidado_enriquecido.csv")
	enriched.to_csv(enriched_csv, index=False)

	agg = aggregate(enriched)
	agg_csv = os.path.join(output_dir, "despesas_agregadas.csv")
	agg.to_csv(agg_csv, index=False)

	print("Arquivos gerados:")
	print("-", enriched_csv)
	print("-", agg_csv)


def main():
	parser = argparse.ArgumentParser(description="Etapa 2 - Transformação e Validação")
	parser.add_argument("--input", default=INPUT_DEFAULT, help="Caminho do consolidado_despesas.csv")
	parser.add_argument("--out-dir", default=OUT_DIR, help="Pasta de saída")
	parser.add_argument("--operadoras-url", default=None, help="URL direta do CSV de operadoras ativas")
	args = parser.parse_args()

	run(args.input, args.out_dir, args.operadoras_url)


if __name__ == "__main__":
	main()
