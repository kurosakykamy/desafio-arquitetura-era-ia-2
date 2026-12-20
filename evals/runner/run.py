"""CLI fina para rodar a suíte inteira e gravar o relatório em JSON.

Uso: python3 -m evals.runner.run --out <path>

Nenhuma lógica de orquestração mora aqui (isso é responsabilidade de
`report.run_all`); este módulo só monta a lista de itens, roda e grava.
"""

import argparse
import json
from pathlib import Path

from . import report, suite


def main() -> None:
    parser = argparse.ArgumentParser(description="Roda a suíte de avaliação e grava o relatório em JSON.")
    parser.add_argument("--out", required=True, help="Caminho do arquivo de relatório a gravar.")
    args = parser.parse_args()

    result = report.run_all(suite.load_all())

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
