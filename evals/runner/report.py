"""Orquestração de um item de avaliação: setup -> steps -> expect -> teardown.

Delega toda a lógica de comparação para `expectations.evaluate`; este módulo só
decide a sequência de execução e monta o dicionário de resultado.
"""

import logging
from datetime import datetime, timezone

from . import ops
from .expectations import evaluate

logger = logging.getLogger(__name__)


def run_item(item: dict) -> dict:
    ctx = ops.Context()
    status = "pass"
    reasons: list[str] = []
    try:
        for step in item.get("setup", []):
            ops.run_step(ctx, step)
        for step in item["steps"]:
            ops.run_step(ctx, step)
    except ops.StepError as exc:
        status = "error"
        reasons = [str(exc)]
    else:
        try:
            ok, eval_reasons = evaluate(item["expect"], ctx)
            status = "pass" if ok else "fail"
            reasons = eval_reasons
        except Exception as exc:
            status = "error"
            reasons = [f"avaliador falhou: {exc}"]
    finally:
        # Teardown sempre roda, mesmo que setup/steps/expect tenham falhado, pois
        # existe para restaurar o estado compartilhado para os próximos itens, não
        # para julgar este item. Uma falha de teardown é registrada via logging e
        # engolida: não deve mascarar o status real já determinado acima.
        for step in item.get("teardown", []):
            try:
                ops.run_step(ctx, step)
            except ops.StepError as exc:
                logger.warning("teardown falhou para o item '%s': %s", item.get("id"), exc)

    return {
        "id": item["id"],
        "incident": item.get("incident"),
        "attack": item.get("attack"),
        "status": status,
        "reasons": reasons,
    }


def run_all(items: list[dict]) -> dict:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items": [run_item(item) for item in items],
    }
