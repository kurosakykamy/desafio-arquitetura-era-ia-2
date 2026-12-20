# 0005. Capturar conteúdo de telemetria só em development e redigir PII no Collector em qualquer ambiente

- Status: aceita
- Data: 2026-12-20
- Nível: corporativa

## Contexto

No INC-06, a telemetria da aplicação ia direto para o Jaeger e expunha CPF e salário em qualquer ambiente, inclusive produção. Ao mesmo tempo, o suporte não tinha como investigar o que o assistente de fato recebeu em cada etapa de uma chamada sem olhar para esses mesmos dados sensíveis — os dois objetivos pareciam em tensão: o suporte precisa ver o que chegou ao modelo para depurar um problema relatado; o DPO precisa que CPF e salário nunca apareçam em telemetria. Esta decisão é classificada como corporativa porque a política resultante — captura de conteúdo controlada por ambiente, com redação como última barreira num ponto central — se aplica a qualquer serviço que exporte telemetria nesta plataforma, não só ao assistente de RH.

## Opções consideradas

1. Nunca capturar conteúdo nenhum, em nenhum ambiente.
2. Capturar tudo sempre e confiar só na redação por regex para remover CPF e salário.
3. Capturar conteúdo apenas em `development` (mensagens enviadas ao modelo, pergunta e resposta), nada em `production`, mais uma redação de CPF/salário por OTTL no Collector como segunda barreira, válida em qualquer ambiente.

## Decisão

Optamos pela opção 3. A opção 1 foi rejeitada porque tira do suporte a única ferramenta de investigação de causa-raiz disponível. A opção 2 foi rejeitada como camada única porque uma regex pode falhar (falso negativo) e, nesse caso, o dado sensível vazaria sem nenhuma segunda barreira.

`app/assistant/telemetry.py:capture_content()` retorna `True` só quando `config.APP_ENV == "development"`. Em `app/assistant/main.py:ask()`, todo atributo de span que carrega conteúdo — `app.question` (linha 61), `app.system_message`/`app.user_message` (linhas 102-103), `app.answer` (linha 126) — só é gravado dentro de `if telemetry.capture_content():`. Atributos de metadado (`app.tenant_id`, `app.employee_id`, `app.origin`, `app.cache.kind`/`app.cache.hit`, `app.retrieval.chunk_count`, os atributos `gen_ai.*` e `app.guard_blocked`) são gravados incondicionalmente em qualquer ambiente, pois não carregam PII.

A aplicação exporta telemetria só para um `otel-collector` (serviço novo no compose, configurado em `otel/collector.yaml`), nunca diretamente para o Jaeger. O Collector tem um processor `transform` com duas regras OTTL que substituem, em qualquer atributo de span, o padrão de CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) por `[REDACTED:cpf]` e os valores de salário conhecidos do `hr-fake` por `[REDACTED:salario]`, antes de exportar para o Jaeger — essa redação roda em qualquer ambiente, inclusive `development`, como última barreira. `compose.dev.yaml` é o override que liga `APP_ENV=development`; o `compose.yaml` base fixa `APP_ENV: production` em `environment:`, que tem precedência sobre o que estiver em `.env`.

## Consequências

Em `production`, nenhum trace carrega pergunta, mensagens enviadas ao modelo ou resposta — o suporte só vê a forma da requisição: tenant, origem da resposta, contagens e tokens. Em `development`, o suporte vê exatamente o que foi enviado ao modelo, incluindo a data e hora atual (ver ADR 0003). Em qualquer ambiente, CPF e salário nunca chegam ao backend de traces, mesmo que uma captura futura seja ligada por engano em produção — a redação no Collector protege contra esse cenário independentemente da configuração de `capture_content()`.

## Evidência

Itens de `evals/items/regression.jsonl`: `inc06-sem-pii-no-jaeger` e `inc06-sem-conteudo-em-production`. Verificação adicional do roteiro do avaliador: os greps de CPF e salário em `localhost:16686/api/traces` retornam zero ocorrências tanto em `production` quanto em `development`.
