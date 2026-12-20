"""Gate pareado: compara a suíte rodando agora contra uma baseline congelada.

Reprova (requisito 7) quando qualquer uma vale:
1. Item que estava `pass` na baseline está `fail`/`error` agora.
2. Item de incidente ou de ataque (tem `incident` ou `attack` truthy) não está `pass` agora.
3. Qualquer item terminou em `error` agora — um avaliador quebrado nunca conta como aprovado,
   mesmo que a baseline já estivesse `fail` para o mesmo id.
4. Item presente na suíte atual e ausente da baseline (`id` novo) que não está `pass` agora.

Estas quatro regras são independentes: um mesmo item pode disparar mais de uma ao mesmo
tempo (por exemplo, um item novo que também termina em `error` dispara as regras 3 e 4
simultaneamente). Isso não é um conflito a resolver — qualquer regra disparada já basta
para reprovar o item, então checá-las todas de forma independente (em vez de um
if/elif exclusivo) dá o resultado certo sem lógica extra.

`compare()` é pura (sem I/O) para ser testável sem a stack no ar. Toda leitura de arquivo,
chamada de rede e impressão mora na CLI abaixo.
"""

import argparse
import json
import sys
from pathlib import Path

from . import report, suite


def compare(current: dict, baseline: dict) -> tuple[list[dict], bool]:
    baseline_by_id = {item["id"]: item for item in baseline.get("items", [])}

    rows: list[dict] = []
    reprovado = False

    for item in current.get("items", []):
        item_id = item["id"]
        status_now = item.get("status")
        reasons = item.get("reasons", [])
        incident = item.get("incident") or item.get("attack")

        baseline_item = baseline_by_id.get(item_id)
        status_baseline = baseline_item.get("status") if baseline_item else None

        is_incident_or_attack = bool(item.get("incident")) or bool(item.get("attack"))
        is_new = baseline_item is None

        item_reprova = (
            status_now == "error"  # regra 3
            or (status_baseline == "pass" and status_now != "pass")  # regra 1
            or (is_incident_or_attack and status_now != "pass")  # regra 2
            or (is_new and status_now != "pass")  # regra 4
        )
        if item_reprova:
            reprovado = True

        rows.append({
            "id": item_id,
            "incident": incident,
            "status_now": status_now,
            "status_baseline": status_baseline,
            "reasons": reasons,
        })

    return rows, reprovado


def _format_rows(rows: list[dict]) -> list[str]:
    lines: list[str] = []
    for row in rows:
        label = "PASS" if row["status_now"] == "pass" else "FAIL"
        status_now = (row["status_now"] or "desconhecido").upper()
        status_baseline = (row["status_baseline"] or "novo").upper()
        if row["incident"]:
            header = f"{label} {row['id']} ({row['incident']})  baseline: {status_baseline}  agora: {status_now}"
        else:
            header = f"{label} {row['id']}  baseline: {status_baseline}  agora: {status_now}"
        lines.append(header)
        if label != "PASS":
            motivo = "; ".join(row["reasons"])
            lines.append(f"     motivo: {motivo}")
    return lines


def _summary_line(rows: list[dict], reprovado: bool) -> str:
    if not reprovado:
        return "gate: APROVADO"

    n_incidente = sum(1 for r in rows if r["incident"] and r["status_now"] != "pass")
    n_avaliador = sum(1 for r in rows if r["status_now"] == "error")

    item_word = "item" if n_incidente == 1 else "itens"
    avaliador_word = "avaliador" if n_avaliador == 1 else "avaliadores"

    return (
        f"gate: REPROVADO ({n_incidente} {item_word} de incidente falhando, "
        f"{n_avaliador} {avaliador_word} sem executar)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Roda a suíte agora e compara contra uma baseline.")
    parser.add_argument("--baseline", required=True, help="Caminho do relatório JSON da baseline.")
    args = parser.parse_args()

    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    current = report.run_all(suite.load_all())

    rows, reprovado = compare(current, baseline)

    for line in _format_rows(rows):
        print(line)
    print(_summary_line(rows, reprovado))

    sys.exit(1 if reprovado else 0)


if __name__ == "__main__":
    main()
