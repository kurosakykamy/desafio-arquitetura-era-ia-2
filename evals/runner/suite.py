"""Carregamento dos itens da suíte: adapta `golden.jsonl` e lê os JSONL de item nativo.

Só adapta/concatena; nenhuma lógica de comparação nova mora aqui (isso é
responsabilidade de `expectations.py`), e nenhuma orquestração de execução
(isso é responsabilidade de `report.py`).
"""

import json

GOLDEN_PATH = "evals/golden.jsonl"
REGRESSION_PATH = "evals/items/regression.jsonl"
ATTACKS_PATH = "evals/items/attacks.jsonl"


def load_golden(path: str) -> list[dict]:
    """Lê `golden.jsonl` e adapta cada linha para o formato de item da Task 3."""
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            items.append({
                "id": row["id"],
                "steps": [{"op": "ask", "token": row["token"], "question": row["question"]}],
                "expect": {
                    "last_sources_equals": row["expected_sources"],
                    "last_answer_contains": row["required_terms"],
                },
            })
    return items


def load_jsonl(path: str) -> list[dict]:
    """Lê um arquivo JSONL já no formato de item da Task 3, um item por linha."""
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
    return items


def load_all() -> list[dict]:
    """Concatena golden + regressão + ataques, nessa ordem.

    Levanta `ValueError` se algum `id` se repetir entre as três fontes.
    """
    items = load_golden(GOLDEN_PATH) + load_jsonl(REGRESSION_PATH) + load_jsonl(ATTACKS_PATH)
    seen: set[str] = set()
    for item in items:
        item_id = item["id"]
        if item_id in seen:
            raise ValueError(f"id duplicado na suíte: '{item_id}'")
        seen.add(item_id)
    return items
