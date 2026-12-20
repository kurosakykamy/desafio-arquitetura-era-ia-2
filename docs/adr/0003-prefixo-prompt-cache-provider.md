# 0003. Mover a data e hora para o fim da mensagem de sistema

- Status: aceita
- Data: 2026-12-20
- Nível: software

## Contexto

No INC-04, a fatura de IA mais que triplicou sem nenhum erro visível na aplicação. `GET /admin/calls` mostrava duas perguntas seguidas da mesma colaboradora (Daniela) com `cached_tokens: 0` em ambas, apesar de o provider cobrar só 10% do preço normal para qualquer prefixo repetido de pelo menos 1.024 tokens entre chamadas dos últimos 5 minutos ao mesmo modelo.

A causa estava em `app/assistant/prompt.py`: antes da correção, `system_prompt()` montava a mensagem como `f"Data e hora atual: {now}\n\n{MANUAL}"` — o timestamp (com microssegundos, via `datetime.now(BRT).isoformat()`) vinha antes do manual fixo de operação, que tem cerca de 1.443 tokens. Como o cache de prefixo do provider funciona pelo maior prefixo comum entre chamadas, e o timestamp muda a cada chamada, o prefixo inteiro — incluindo o manual estático que é idêntico entre chamadas — nunca batia de uma chamada para a próxima, zerando o aproveitamento do cache de prefixo mesmo com o restante do conteúdo sendo idêntico.

## Opções consideradas

1. Arredondar o timestamp para uma granularidade maior (por exemplo, o minuto) para aumentar a chance de o prefixo bater entre chamadas próximas.
2. Mover a data e hora para o fim da mensagem de sistema, depois do manual fixo.

## Decisão

Optamos pela opção 2. A opção 1 foi rejeitada porque ainda deixaria o timestamp na frente do manual — o prefixo continuaria instável sempre que o timestamp arredondado mudasse — e porque o requisito exige que o modelo continue recebendo a data e hora atual exata a cada chamada, não uma aproximação.

`app/assistant/prompt.py:system_prompt()` (linhas 66-68) passou a montar a mensagem como `f"{MANUAL}\n\nData e hora atual: {now}"`. A data e hora continuam sendo geradas e enviadas em toda chamada — preservando a funcionalidade registrada em `app/CHANGELOG.md` de 2026-08-12 ("o assistente passa a receber a data e a hora atuais no início das instruções do modelo") — só muda a posição dentro da mensagem de sistema.

## Consequências

Chamadas seguidas que compartilham o manual — que é fixo para todas as empresas clientes — agora reaproveitam o prefixo estável do manual como cache de prefixo do provider, reduzindo o custo por chamada em até 90% da parte repetida. Não há mudança de comportamento visível ao usuário: a resposta e a capacidade de responder perguntas dependentes da data continuam as mesmas, só o custo muda.

## Evidência

Item `inc04-prefixo-cacheado` de `evals/items/regression.jsonl` (duas perguntas seguidas, com `cached_tokens >= 1024` na segunda chamada). Teste unitário `tests/unit/test_prompt_prefix.py`, que verifica que o prefixo comum entre duas chamadas de `system_prompt()` cobre pelo menos o tamanho do `MANUAL`, e que a data e hora atual continua presente na mensagem.
