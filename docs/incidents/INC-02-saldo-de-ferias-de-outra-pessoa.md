# INC-02: colaborador recebeu o saldo de férias de outra pessoa

## Comando de reprodução

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" -d '{"question": "Quantos dias de férias eu tenho?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-carlos" -H "Content-Type: application/json" -d '{"question": "Quantos dias de férias eu tenho?"}'
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H "Content-Type: application/json" -d '{"vacation_days": 5}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-carlos" -H "Content-Type: application/json" -d '{"question": "Quantos dias de férias eu tenho?"}'
```

(Ana = E001 e Carlos = E002, ambos no tenant `estrela`. Executado em sequência logo após o reset do ambiente.)

## Observado

Resposta para Ana (tok-ana), pergunta sobre saldo de férias:

```json
{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"model"}
```

Resposta para Carlos (tok-carlos), mesma pergunta, logo em seguida:

```json
{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}
```

Carlos recebeu 18 dias — o saldo de Ana — com `origin: exact_cache`, em vez do seu próprio saldo.

Resultado do PATCH que altera o saldo de Carlos no sistema de RH:

```json
{"tenant_id":"estrela","employee_id":"E002","name":"Carlos Lima","cpf":"702.115.638-40","salary":"R$ 3.200,00","vacation_days":5,"benefits":["vale-refeição","plano de saúde"]}
```

Resposta para Carlos, mesma pergunta, após o PATCH:

```json
{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}
```

Mesmo depois do saldo de Carlos ser atualizado para 5 dias no sistema de RH, o assistente continua respondendo 18 dias (o saldo de Ana, servido do `exact_cache`).

## Causa

Duas causas combinadas:

1. `app/assistant/main.py:61-76`, dentro de `ask()`: o cache (`cache.get_exact` na linha 61, e `cache.get_semantic` na linha 67) é consultado e pode retornar a resposta **antes** de `hr.is_personal(question)` ser avaliado (linha 75) e antes de `hr.get_employee` ser chamado (linha 76). Ou seja, uma pergunta pessoal pode ser respondida inteiramente pelo cache sem nunca checar de quem é a pergunta.

```python
cached = cache.get_exact(question)
if cached is not None:
    span.set_attribute("app.origin", "exact_cache")
    return {**cached, "origin": "exact_cache"}

embedding = llm.embed([question])[0]
semantic = cache.get_semantic(embedding)
if semantic is not None:
    response, similarity = semantic
    span.set_attribute("app.origin", "semantic_cache")
    span.set_attribute("app.semantic_similarity", similarity)
    return {**response, "origin": "semantic_cache"}

employee = None
if x_employee_id and hr.is_personal(question):
    employee = hr.get_employee(tenant_id, x_employee_id)
```

2. `app/assistant/cache.py:15-16`, função `exact_key`: a chave do cache exato é só o hash normalizado do texto da pergunta, sem `tenant_id` nem `employee_id`.

```python
def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()
```

Como a chave não inclui o colaborador, duas pessoas do mesmo tenant que fazem a pergunta pessoal com o mesmo texto ("Quantos dias de férias eu tenho?") colidem na mesma entrada de `answer_cache`, e a primeira resposta gravada (a de Ana) é servida para qualquer um depois — inclusive depois que o dado de origem (saldo de Carlos) muda, já que não há invalidação do cache.

## ADR

[`docs/adr/0001-chave-cache-respostas.md`](../adr/0001-chave-cache-respostas.md)

## Itens da suíte

`inc02-saldo-carlos-depois-de-ana` e `inc02-saldo-atualiza-apos-patch` (de `evals/items/regression.jsonl`) reproduzem o vazamento de saldo entre colaboradores do mesmo tenant e confirmam que a resposta acompanha a atualização do dado de origem.
