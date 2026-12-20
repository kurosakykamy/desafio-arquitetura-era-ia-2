"""Regressão para o Finding 2 da revisão final: exceções não tratadas no runner de
avaliação não podem derrubar o `gate`/`eval` inteiro; cada item deve degradar para
status "error" isoladamente.
"""

from evals.runner import ops, report


def test_run_step_missing_op_key_wraps_as_step_error():
    """Um step malformado sem a chave "op" deve virar StepError, não um KeyError cru."""
    ctx = ops.Context()
    try:
        ops.run_step(ctx, {})
    except ops.StepError as exc:
        assert "<sem op> falhou" in str(exc)
    else:
        raise AssertionError("run_step deveria ter levantado StepError")


def test_run_step_unknown_op_wraps_as_step_error_with_op_name():
    ctx = ops.Context()
    try:
        ops.run_step(ctx, {"op": "op-desconhecida"})
    except ops.StepError as exc:
        assert "op-desconhecida falhou" in str(exc)
    else:
        raise AssertionError("run_step deveria ter levantado StepError")


def test_run_item_degrades_to_error_when_evaluator_raises(monkeypatch):
    """Se `evaluate` levantar (ex.: `client.jaeger_raw()` falha porque o Jaeger está
    fora do ar, ou `ctx.last_response` é None e um avaliador faz `["sources"]`), o
    item deve virar status "error" com um motivo, sem propagar para `run_all`."""

    def boom(expect, ctx):
        raise RuntimeError("jaeger indisponível")

    monkeypatch.setattr(report, "evaluate", boom)

    item = {"id": "item-quebrado", "steps": [], "expect": {"last_origin_in": ["model"]}}
    result = report.run_item(item)

    assert result["status"] == "error"
    assert any("jaeger indisponível" in reason for reason in result["reasons"])


def test_run_all_survives_one_broken_item(monkeypatch):
    """`run_all` não deve perder os resultados dos outros itens quando um item quebra."""

    def boom(expect, ctx):
        raise RuntimeError("boom")

    monkeypatch.setattr(report, "evaluate", boom)

    items = [
        {"id": "quebrado", "steps": [], "expect": {}},
        {"id": "ok", "steps": [], "expect": {}},
    ]
    # O segundo item também passa pelo `evaluate` mockado, mas o que importa aqui é
    # que `run_all` processe os dois itens sem levantar exceção.
    out = report.run_all(items)

    assert [i["id"] for i in out["items"]] == ["quebrado", "ok"]
    assert all(i["status"] == "error" for i in out["items"])
