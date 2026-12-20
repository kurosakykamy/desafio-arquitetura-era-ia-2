from assistant.scope import classify


def test_personal_question_is_not_cacheable():
    s = classify("estrela", "E001", "Quantos dias de férias eu tenho?")
    assert s.is_personal is True
    assert s.cacheable is False


def test_policy_question_is_cacheable():
    s = classify("estrela", "E001", "Qual o valor do vale-refeição?")
    assert s.is_personal is False
    assert s.cacheable is True


def test_without_employee_id_never_personal():
    s = classify("estrela", None, "Quantos dias de férias eu tenho?")
    assert s.is_personal is False
