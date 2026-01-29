import re
from urllib.parse import urljoin
import config
from http_client import get_soup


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

    quarter_urls = []
    for year_folder in year_links:
        year_url = urljoin(config.BASE_URL, year_folder)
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
