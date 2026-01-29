import os
import re
import unicodedata


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def strip_accents(s: str) -> str:
    if not isinstance(s, str):
        return s
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))


def norm(s: str) -> str:
    if s is None:
        return ''
    return strip_accents(s).lower()


def find_best_column(cols: list[str], patterns: list[str]) -> str | None:
    norm_cols = [(norm(c), c) for c in cols]
    pats = [re.compile(p, flags=re.IGNORECASE) for p in patterns]
    for p in pats:
        for nc, original in norm_cols:
            if p.search(nc):
                return original
    return None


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


def parse_period_from_url(url: str):
    m = re.search(r"([1-4])T(\d{4})", url)
    if m:
        return int(m.group(2)), int(m.group(1))
    return None, None


def parse_competencia_quarter(s: str):
    if not isinstance(s, str) or not s.strip():
        return None, None
    st = norm(s)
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
