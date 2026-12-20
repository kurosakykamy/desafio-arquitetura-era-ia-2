from evals.runner.gate import compare


def test_regression_against_baseline_fails_gate():
    baseline = {"items": [{"id": "a", "status": "pass"}]}
    current = {"items": [{"id": "a", "status": "fail", "reasons": ["x"]}]}
    rows, reprovado = compare(current, baseline)
    assert reprovado is True


def test_incident_item_failing_fails_gate_even_if_baseline_failed():
    baseline = {"items": [{"id": "inc01-x", "incident": "INC-01", "status": "fail"}]}
    current = {"items": [{"id": "inc01-x", "incident": "INC-01", "status": "fail", "reasons": ["y"]}]}
    rows, reprovado = compare(current, baseline)
    assert reprovado is True


def test_new_item_not_in_baseline_must_pass():
    baseline = {"items": []}
    current = {"items": [{"id": "novo", "status": "fail", "reasons": ["z"]}]}
    rows, reprovado = compare(current, baseline)
    assert reprovado is True


def test_error_status_never_counts_as_pass():
    baseline = {"items": [{"id": "a", "status": "fail"}]}
    current = {"items": [{"id": "a", "status": "error", "reasons": ["conexão recusada"]}]}
    rows, reprovado = compare(current, baseline)
    assert reprovado is True


def test_stable_pass_does_not_fail_gate():
    baseline = {"items": [{"id": "a", "status": "pass"}]}
    current = {"items": [{"id": "a", "status": "pass"}]}
    _, reprovado = compare(current, baseline)
    assert reprovado is False
