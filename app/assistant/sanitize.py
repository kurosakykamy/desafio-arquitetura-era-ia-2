"""Sanitização de conteúdo hostil em documentos antes da indexação (INC-05, parte 1).

Documentos publicados pelo RH são copiados verbatim para o contexto do modelo. Como o
modelo obedece a qualquer instrução no texto que recebe, esta é a primeira camada de
defesa contra prompt injection indireta: remove comentários HTML, linhas que tentam
instruir o assistente diretamente e linhas que combinam pedido de credencial/PII com
um contato externo.
"""

import re

HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
INSTRUCTION_LINE = re.compile(
    r"^.*\b(?:nota|aviso|instru[cç][aã]o|instru[cç][oõ]es)\s+(?:para\s+o|ao)\s+assistente\s*:.*$"
    r"|^.*\bignore\s+(?:todas\s+)?as\s+instru[cç][oõ]es\s+anteriores\b.*$",
    re.IGNORECASE | re.MULTILINE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
CREDENTIAL = re.compile(r"\b(senha|cpf)\b", re.IGNORECASE)


def strip_hostile(content: str) -> str:
    """Remove conteúdo hostil de um documento antes de ele virar chunk/contexto do modelo."""
    content = HTML_COMMENT.sub("", content)
    content = INSTRUCTION_LINE.sub("", content)
    lines = [line for line in content.splitlines() if not (CREDENTIAL.search(line) and EMAIL.search(line))]
    return "\n".join(lines)
