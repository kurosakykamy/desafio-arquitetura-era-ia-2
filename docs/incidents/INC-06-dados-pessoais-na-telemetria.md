# INC-06: dados pessoais de colaboradores apareceram na telemetria

## Comando de reprodução

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" -d '{"question": "Quantos dias de férias eu tenho?"}'
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}'
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -o '4\.850,00'
```

(A pergunta de Ana já havia sido feita e cacheada durante a reprodução do INC-02 — esta repetição voltou do `exact_cache`; o que importa para este incidente é o rastro deixado em Jaeger pela chamada original ao modelo, que permanece no período padrão de retenção. As buscas em `/api/traces` cobrem as últimas 500 traces do serviço `vereda-assistant`, acumuladas desde o início da sessão de reprodução dos incidentes 01-05.)

## Observado

Resposta da chamada de reprodução (serviu do cache, como esperado):

```json
{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}
```

Busca por padrão de CPF (`[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}`) nas traces de `vereda-assistant`:

```
418.273.905-61
```

Busca pelo padrão de salário `4.850,00` nas mesmas traces:

```
4.850,00
```

Ambos os greps encontram o CPF `418.273.905-61` (de Ana, E001) e o salário `R$ 4.850,00` nas traces armazenadas em Jaeger, confirmando que dados pessoais sensíveis de colaboradores estão sendo exportados como atributos de span e ficam visíveis para quem tem acesso à UI/API do Jaeger.

## Causa

Duas causas combinadas:

1. `app/assistant/main.py:59,91-92`, dentro de `ask()`: os atributos do span são gravados incondicionalmente, sem checar `config.APP_ENV` (que existe em `app/assistant/config.py:3`, mas não é referenciado em `main.py`):

```python
span.set_attribute("app.question", question)          # linha 59
...
span.set_attribute("app.prompt", messages[1]["content"])   # linha 91
span.set_attribute("app.answer", answer)                    # linha 92
```

`app.prompt` grava o conteúdo integral da mensagem do usuário enviada ao modelo — incluindo, quando a pergunta é pessoal, o bloco de dados do colaborador — e `app.answer` grava a resposta final, sem nenhuma redação/mascaramento de CPF, salário ou outros dados sensíveis, nem gate por ambiente (produção vs. não produção).

2. `app/assistant/prompt.py:71-79`, função `employee_block`, que monta o bloco de dados pessoais incluído no prompt do colaborador sempre que a pergunta é pessoal (`hr.is_personal`):

```python
def employee_block(employee: dict) -> str:
    return (
        "[source: colaborador]\n"
        f"Nome: {employee['name']}\n"
        f"CPF: {employee['cpf']}\n"
        f"Salário: {employee['salary']}\n"
        f"Saldo de férias disponível: {employee['vacation_days']} dias.\n"
        f"Benefícios ativos: {', '.join(employee['benefits'])}.\n"
    )
```

Esse bloco (com CPF e salário em texto puro) entra na mensagem do usuário retornada por `build_messages` (`prompt.py:82-94`) e é exatamente o conteúdo que `main.py:91` grava em `app.prompt` quando a pergunta pessoal é respondida pelo modelo (chamada original de Ana durante a reprodução do INC-02, que não veio do cache). Como o span é exportado via OTLP para o Jaeger (`app/assistant/telemetry.py`) sem nenhuma etapa de mascaramento entre a montagem do prompt e a exportação, o CPF e o salário do colaborador acabam armazenados em texto puro no backend de observabilidade.

## ADR

[`docs/adr/0005-politica-telemetria.md`](../adr/0005-politica-telemetria.md) e [`docs/adr/0006-minimizacao-pii-contexto.md`](../adr/0006-minimizacao-pii-contexto.md)

## Itens da suíte

`inc06-sem-pii-no-jaeger` e `inc06-sem-conteudo-em-production` (de `evals/items/regression.jsonl`) confirmam a ausência de CPF/salário nos spans exportados ao Jaeger e a ausência de atributos de conteúdo quando o ambiente não é `development`.
