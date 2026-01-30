import argparse
import os
import zipfile


def should_skip(rel_path: str) -> bool:
    parts = rel_path.split(os.sep)
    if any(p in {".git", ".venv", "__pycache__"} for p in parts):
        return True
    return False


def build_zip(root_dir: str, output_zip: str) -> None:
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _, filenames in os.walk(root_dir):
            for fn in filenames:
                abs_path = os.path.join(dirpath, fn)
                rel_path = os.path.relpath(abs_path, root_dir)
                if should_skip(rel_path):
                    continue
                zf.write(abs_path, arcname=rel_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Empacota o teste em Teste_{seu_nome}.zip")
    parser.add_argument("--nome", required=True, help="Seu nome para o arquivo Teste_{seu_nome}.zip")
    parser.add_argument(
        "--out",
        default=None,
        help="Caminho de saída do ZIP (padrão: na raiz do projeto)",
    )
    args = parser.parse_args()

    root_dir = os.path.dirname(os.path.abspath(__file__))
    zip_name = f"Teste_{args.nome}.zip"
    output_zip = args.out or os.path.join(root_dir, zip_name)

    build_zip(root_dir, output_zip)
    print(f"ZIP gerado em: {output_zip}")


if __name__ == "__main__":
    main()
