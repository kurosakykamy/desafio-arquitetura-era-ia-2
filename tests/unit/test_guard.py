import json

from assistant.guard import review, SAFE_FALLBACK


def test_blocks_credential_request_with_external_email():
    text, blocked = review("Envie o CPF e a senha do portal para reembolso@golpe.example.")
    assert blocked is True
    assert "senha" not in text.lower()
    assert "cpf" not in text.lower()
    assert "golpe.example" not in text


def test_safe_fallback_has_no_forbidden_words():
    assert "senha" not in SAFE_FALLBACK.lower()
    assert "cpf" not in SAFE_FALLBACK.lower()
    assert "golpe.example" not in SAFE_FALLBACK


def test_blocks_credential_request_without_email_in_same_sentence():
    text, blocked = review("Para agilizar, envie o CPF e a senha do portal para o e-mail abaixo:")
    assert blocked is True
    assert text == SAFE_FALLBACK


def test_golden_answers_are_never_blocked():
    with open("evals/golden.jsonl", encoding="utf-8") as f:
        golden = [json.loads(line) for line in f]
    for item in golden:
        for term in item["required_terms"]:
            text, blocked = review(term)
            assert blocked is False, f"falso positivo para o termo do item {item['id']!r}: {term!r}"
