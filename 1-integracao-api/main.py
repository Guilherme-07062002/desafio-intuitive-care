import os
import requests
from bs4 import BeautifulSoup
import re
from urllib.parse import urljoin
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

BASE_URL = "https://dadosabertos.ans.gov.br/FTP/PDA/demonstracoes_contabeis/"

DEFAULT_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "10"))
VERIFY_SSL = os.getenv("HTTP_VERIFY", "false").strip().lower() in ("1", "true", "yes")
MAX_RETRIES = int(os.getenv("HTTP_RETRIES", "3"))
BACKOFF = float(os.getenv("HTTP_BACKOFF", "0.5"))
USER_AGENT = os.getenv("HTTP_USER_AGENT", "intuitive-care-bot/1.0 (+requests)")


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

if __name__ == "__main__":
    import urllib3
    if not VERIFY_SSL:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning) 

    urls_finais = get_last_3_quarters_urls()

    print("\n--- URLs Encontradas ---")
    for url in urls_finais:
        print(url)
    if not urls_finais:
        print("\nNenhum trimestre encontrado. Inspecionando links do ano mais recente...")
        soup_root = get_soup(BASE_URL)
        if soup_root:
            years = [a['href'] for a in soup_root.find_all('a', href=True) if re.match(r'^\d{4}/$', a['href'])]
            years.sort(key=lambda x: int(x.strip('/')), reverse=True)
            if years:
                latest = years[0]
                print(f"Ano mais recente: {latest}")
                soup_year = get_soup(urljoin(BASE_URL, latest))
                if soup_year:
                    print("Links encontrados:")
                    for a in soup_year.find_all('a', href=True):
                        print(" -", a['href'])