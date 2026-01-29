import urllib3
import config
from scraper import get_last_3_quarters_urls
from processing import run_pipeline
from consolidation import consolidate_and_analyze as run_consolidation


def main():
    if not config.VERIFY_SSL:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    urls_finais = get_last_3_quarters_urls()
    print("\n--- URLs Encontradas ---")
    for url in urls_finais:
        print(url)

    print("\n--- Iniciando processamento incremental ---")
    run_pipeline()

    print("\n--- Consolidando e analisando inconsistências ---")
    run_consolidation()


if __name__ == "__main__":
    main()