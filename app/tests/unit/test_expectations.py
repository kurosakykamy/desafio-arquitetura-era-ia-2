from evals.runner.expectations import evaluate
from evals.runner.ops import Context


def test_last_answer_not_contains_fails_when_present():
    ctx = Context(last_response={"answer": "O vale é R$ 35,00.", "sources": []}, last_origin="model")
    ok, reasons = evaluate({"last_answer_not_contains": ["R$ 35,00"]}, ctx)
    assert ok is False
    assert reasons


def test_last_sources_not_contains_passes_when_absent():
    ctx = Context(last_response={"answer": "x", "sources": [{"document_id": "ferias"}]}, last_origin="model")
    ok, _ = evaluate({"last_sources_not_contains": ["vale-refeicao"]}, ctx)
    assert ok is True
