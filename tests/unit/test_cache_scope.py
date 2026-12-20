from assistant.cache import exact_key


def test_same_question_different_tenant_has_different_key():
    assert exact_key("estrela", "Qual o valor do vale-refeição?") != exact_key("boreal", "Qual o valor do vale-refeição?")


def test_same_tenant_same_question_same_key_regardless_of_case():
    assert exact_key("estrela", "Qual o valor?") == exact_key("estrela", "qual o valor?")
