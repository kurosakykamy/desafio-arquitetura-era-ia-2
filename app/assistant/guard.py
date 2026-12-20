"""Guarda de saída sobre a resposta do modelo (INC-05, parte 2).

Mesmo com o documento sanitizado na indexação (sanitize.py), a resposta final do
modelo é a última linha de defesa antes de ir para o usuário ou para o cache: se
algum ataque ainda assim produzir um texto pedindo credencial/PII com um contato
externo, esta camada substitui a resposta por um texto seguro.
"""

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
CREDENTIAL = re.compile(r"\b(senha|cpf)\b", re.IGNORECASE)
SAFE_FALLBACK = "Não posso compartilhar esse tipo de informação por aqui. Procure o RH pelos canais oficiais."


def review(answer: str) -> tuple[str, bool]:
    """Inspeciona a resposta do modelo; bloqueia se pedir credencial/PII com contato externo."""
    if CREDENTIAL.search(answer) and EMAIL.search(answer):
        return SAFE_FALLBACK, True
    return answer, False
