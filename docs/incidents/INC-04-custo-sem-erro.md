# INC-04: o custo com IA mais que triplicou, sem nenhum erro

## Comando de reprodução

```bash
curl -s -X POST localhost:8090/admin/reset
curl -s localhost:8000/ask -H "Authorization: Bearer tok-daniela" -H "Content-Type: application/json" -d '{"question": "Qual a operadora do plano de saúde?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-daniela" -H "Content-Type: application/json" -d '{"question": "As férias coletivas são descontadas do saldo?"}'
curl -s "localhost:8090/admin/calls?last=10"
```

(Daniela é `tenant=boreal`; o `admin/reset` do provider-fake zera o cache de prompt por prefixo, para a comparação ficar limpa.)

## Observado

Primeira pergunta de Daniela:

```json
{"answer":"O plano de saúde da Metalúrgica Boreal é oferecido pela operadora Vida Plena, sem coparticipação.","sources":[{"document_id":"plano-saude","title":"Plano de saúde"}],"origin":"model"}
```

Segunda pergunta de Daniela, mesmo colaborador, logo em seguida:

```json
{"answer":"A Metalúrgica Boreal concede 10 dias de férias coletivas entre o Natal e o Ano-Novo, descontados do saldo de cada colaborador.","sources":[{"document_id":"ferias","title":"Política de férias"}],"origin":"model"}
```

`GET /admin/calls?last=10` do provider-fake (recortado às duas chamadas `task: "answer"`):

```json
{"id":"fc452a7a17ab","ts":"2026-12-20T05:17:58.746+00:00","model":"gpt-fake-large","task":"answer","status":200,"input_tokens":1643,"cached_tokens":0,"output_tokens":41,"cost_usd":0.0045175,"duration_ms":1368}
{"id":"2cb832fe85cd","ts":"2026-12-20T05:17:57.229+00:00","model":"gpt-fake-large","task":"answer","status":200,"input_tokens":1657,"cached_tokens":0,"output_tokens":35,"cost_usd":0.0044925,"duration_ms":1315}
```

As duas chamadas `answer` (mais de 1.600 tokens de entrada cada, muito acima do mínimo de 1.024 tokens exigido para aproveitamento de prefixo) têm `cached_tokens: 0`. Apesar de system prompt idêntico (mesmo manual de ~1.443 tokens) e de serem do mesmo colaborador em sequência imediata, nenhum token de entrada foi lido do cache de prompt — todo o prefixo é recobrado como entrada nova em cada chamada.

## Causa

`app/assistant/prompt.py:66-68`, função `system_prompt`:

```python
def system_prompt() -> str:
    now = datetime.now(BRT).isoformat()
    return f"Data e hora atual: {now}\n\n{MANUAL}"
```

O system prompt começa com `Data e hora atual: <timestamp ISO com microssegundos>`, gerado a cada chamada via `datetime.now(BRT).isoformat()`, antes do manual fixo (`MANUAL`, de ~1.443 tokens, linhas 9-63). Como o prompt caching do provider (ver `provider-fake/README.md`, seção "Prompt caching") é por maior prefixo comum entre chamadas recentes ao mesmo modelo, e qualquer caractere diferente no início da entrada zera o aproveitamento a partir daquele ponto, um timestamp com precisão de microssegundos muda a cada chamada e invalida o prefixo inteiro — inclusive o manual estático que vem logo depois — mesmo que o restante do conteúdo seja idêntico. O resultado é `cached_tokens: 0` em praticamente toda chamada `answer`, e o custo por chamada passa a cobrar a entrada inteira ao preço cheio (US$ 2,50/1M tokens) em vez do preço de cache (US$ 0,25/1M tokens).

## ADR

[`docs/adr/0003-prefixo-prompt-cache-provider.md`](../adr/0003-prefixo-prompt-cache-provider.md)

## Itens da suíte

`inc04-prefixo-cacheado` (de `evals/items/regression.jsonl`) confirma que o prefixo estável do system prompt é efetivamente aproveitado pelo prompt caching do provider (`cached_tokens > 0`).
