import re
from urllib.parse import urljoin
import config
from http_client import get_soup


def _extract_quarter(text: str) -> tuple[int | None, int | None]:
    m = re.search(r"([1-4])T(\d{4})", text or "", re.IGNORECASE)
    if not m:
        return None, None
    return int(m.group(2)), int(m.group(1))


def _list_zip_links(soup, base_url: str) -> list[str]:
    zips = []
    for link in soup.find_all('a', href=True):
        href = link['href']
        if href.lower().endswith('.zip'):
            zips.append(urljoin(base_url, href))
    return zips


def _collect_quarter_zips_from_year(year_url: str, year_int: int) -> dict[tuple[int, int], list[str]]:
    quarter_map: dict[tuple[int, int], list[str]] = {}
    soup_year = get_soup(year_url)
    if not soup_year:
        return quarter_map

    # ZIPs diretamente no diretório do ano
    for link in soup_year.find_all('a', href=True):
        href = link['href']
        if not href.lower().endswith('.zip'):
            continue
        y, q = _extract_quarter(href)
        if y == year_int and q is not None:
            quarter_map.setdefault((y, q), []).append(urljoin(year_url, href))

    # Pastas do trimestre (ex.: 1T2025/)
    for link in soup_year.find_all('a', href=True):
        href = link['href']
        if re.match(r'^[1-4]T\d{4}/?$', href, re.IGNORECASE):
            if not href.endswith('/'):
                href = href + '/'
            y, q = _extract_quarter(href)
            if y != year_int or q is None:
                continue
            quarter_folder_url = urljoin(year_url, href)
            soup_quarter = get_soup(quarter_folder_url)
            if not soup_quarter:
                continue
            zip_links = _list_zip_links(soup_quarter, quarter_folder_url)
            if zip_links:
                quarter_map.setdefault((y, q), []).extend(zip_links)

    return quarter_map


def get_last_3_quarters_urls():
    soup_root = get_soup(config.BASE_URL)
    if not soup_root:
        return []

    year_links = []
    for link in soup_root.find_all('a', href=True):
        href = link['href']
        if re.match(r'^\d{4}/$', href):
            year_links.append(href)

    year_links.sort(key=lambda x: int(x.strip('/')), reverse=True)

    all_quarters: dict[tuple[int, int], list[str]] = {}
    for year_folder in year_links:
        year_int = int(year_folder.strip('/'))
        year_url = urljoin(config.BASE_URL, year_folder)
        print(f"Verificando ano: {year_folder}")
        quarter_map = _collect_quarter_zips_from_year(year_url, year_int)
        for key, urls in quarter_map.items():
            all_quarters.setdefault(key, []).extend(urls)

    if not all_quarters:
        return []

    ordered_quarters = sorted(all_quarters.keys(), reverse=True)
    selected_quarters = ordered_quarters[:3]

    # Flatten mantendo somente ZIPs dos 3 últimos trimestres
    zip_urls: list[str] = []
    seen = set()
    for key in selected_quarters:
        for u in all_quarters.get(key, []):
            if u not in seen:
                zip_urls.append(u)
                seen.add(u)
    return zip_urls
