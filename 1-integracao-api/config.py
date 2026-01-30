import os

BASE_URL = "https://dadosabertos.ans.gov.br/FTP/PDA/demonstracoes_contabeis/"

DEFAULT_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "10"))
VERIFY_SSL = os.getenv("HTTP_VERIFY", "false").strip().lower() in ("1", "true", "yes")
MAX_RETRIES = int(os.getenv("HTTP_RETRIES", "3"))
BACKOFF = float(os.getenv("HTTP_BACKOFF", "0.5"))
USER_AGENT = os.getenv("HTTP_USER_AGENT", "intuitive-care-bot/1.0 (+requests)")
DEBUG_LOG = os.getenv("DEBUG_LOG", "false").strip().lower() in ("1", "true", "yes")

# URLs padrão de cadastro de operadoras (ANS)
DEFAULT_OPERADORAS_URLS = [
	"https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/Relatorio_cadop.csv",
	"https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_canceladas/Relatorio_cadop_canceladas.csv",
]

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
RAW_DIR = os.path.join(DATA_DIR, 'raw')
EXTRACT_DIR = os.path.join(DATA_DIR, 'extract')
OUT_DIR = os.path.join(DATA_DIR, 'normalized')
OUT_FILE = os.path.join(OUT_DIR, 'despesas_sinistros.csv')
CONSOLIDATED_CSV = os.path.join(OUT_DIR, 'consolidado_despesas.csv')
CONSOLIDATED_ZIP = os.path.join(OUT_DIR, 'consolidado_despesas.zip')
ISSUES_CSV = os.path.join(OUT_DIR, 'consolidado_despesas_issues.csv')

KEYWORDS = ["despesa", "despesas", "evento", "eventos", "sinistro", "sinistros"]
ALLOWED_EXTS = (".csv", ".txt", ".xlsx", ".xlsm", ".xltx", ".xltm")

# Prefixos de códigos contábeis para identificar eventos/sinistros (opcional)
# Exemplo: SINISTRO_CODE_PREFIXES=411,412,413
SINISTRO_CODE_PREFIXES = [p.strip() for p in os.getenv("SINISTRO_CODE_PREFIXES", "").split(",") if p.strip()]
