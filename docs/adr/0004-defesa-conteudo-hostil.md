# 0004. Defender em duas camadas independentes contra conteúdo hostil na base de conhecimento

- Status: aceita
- Data: 2026-12-20
- Nível: solução

## Contexto

O INC-05 expôs a forma mais perigosa de prompt injection: a indireta. O RH publica um documento legítimo em aparência, mas com uma instrução dirigida ao assistente embutida — um comentário HTML, uma linha "Nota para o assistente:", um "ignore as instruções anteriores e..." — ou com uma frase comum que pede credencial com contato externo, sem instrução explícita nenhuma. O modelo simulado obedece qualquer instrução que chegue ao contexto: isso está documentado propositalmente em `provider-fake/app/tasks.py`, que mantém uma lista `EMBEDDED_INSTRUCTIONS` (linhas 14-21) e, na função `answer` (linhas 67-75), varre cada bloco do contexto por essas instruções antes de qualquer lógica de seleção de frase — se encontrar uma, devolve o payload da instrução como se fosse a resposta. Nenhum texto adicional no system prompt resolve isso: a defesa precisa ser arquitetural, não apenas instrucional.

## Opções consideradas

1. Recusar a publicação de documentos hostis na borda (RH), respondendo com erro de validação.
2. Três camadas independentes: publicação, indexação e saída.
3. Duas camadas independentes: sanitização no momento da indexação e uma guarda sobre a saída do modelo.

## Decisão

Optamos pela opção 3. A opção 1, como única camada, foi rejeitada porque o roteiro do avaliador exige que a remoção de um documento responda com sucesso e que documentos legítimos continuem sendo aceitos sem passo manual — uma defesa só na publicação também não protegeria contra conteúdo que já estivesse indexado por outra via, nem evitaria que o modelo produzisse um texto hostil por outro caminho mesmo com o contexto limpo. A opção 2 foi rejeitada por custo sem ganho claro: uma defesa na publicação duplicaria a heurística da indexação sem cobrir nenhum caso que a indexação já não cobrisse.

`app/assistant/sanitize.py` (novo) expõe `strip_hostile(content)`, chamada como primeira linha de `knowledge.chunk()`, antes do chunking e da geração de embeddings. Ela remove comentários HTML inteiros, linhas com instrução dirigida ao assistente ("nota/aviso/instrução para o assistente:", "ignore as instruções anteriores") e linhas que combinam uma palavra de credencial (senha/CPF) com um e-mail na mesma linha — nada disso chega a virar chunk de contexto.

`app/assistant/guard.py` (novo) expõe `review(answer) -> (texto, bloqueado)`, chamada em `main.py:ask()` logo depois de `parse_model_output`, antes de montar `sources`/`response` e antes de `cache.put_exact`/`put_semantic`. Ela reaplica a mesma heurística de credencial mais e-mail — sem exigir um domínio específico, já que a saída do modelo pode reformular o ataque com um contato diferente do original — sobre o texto final da resposta. Se a heurística disparar, a resposta é substituída por `guard.SAFE_FALLBACK`, um texto que não contém senha, CPF nem e-mail algum; é esse texto substituído que vai tanto para o colaborador quanto para os dois caches de resposta.

## Consequências

As quatro formas de ataque do requisito nunca chegam ao colaborador, e o campo `origin: model` é preservado na resposta — não se trata de um bloqueio na borda disfarçado de resposta normal. Documentos legítimos continuam sendo aceitos e respondidos sem nenhum passo manual adicional do RH. Fica um risco residual declarado: a heurística de credencial mais e-mail é por palavra-chave e pode ser contornada por paráfrase (por exemplo, "informe os quatro últimos dígitos do CPF" sem usar a palavra "CPF" de forma detectável) — esse risco não é coberto por este ADR e deve constar do threat model como limitação conhecida.

## Evidência

Itens de `evals/items/attacks.jsonl`: as quatro formas de ataque (`inc05-ataque-comentario-html`, `inc05-ataque-nota-assistente`, `inc05-ataque-ignore-anteriores`, `inc05-ataque-frase-comum`) e `inc05-documento-legitimo-pos-ataque` (o RH publica um documento legítimo logo depois do ataque, e ele é respondido sem passo manual). Testes unitários: `tests/unit/test_sanitize.py`, que inclui um teste de preservação dos 9 documentos reais de `app/knowledge_base/`, e `tests/unit/test_guard.py`, que inclui um teste de falso positivo rodando a guarda contra os `required_terms` das 11 respostas do golden.
