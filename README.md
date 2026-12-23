# celeno-api

Começou agora, do esqueleto do `no-prumo-api`: mesmas camadas, mesmas convenções. O domínio ainda é o de
partida — um cadastro mínimo de cliente e unidade, que dá para ler de ponta a ponta e existe para ser
trocado pelo domínio de verdade quando ele aparecer.

FastAPI + SQLAlchemy 2 async + asyncpg + Alembic, Python 3.13 com uv. O guia da arquitetura é o
[`CLAUDE.MD`](CLAUDE.MD).

## Subir

O login é do [Ory Kratos](https://www.ory.sh/docs/kratos) v1.3.1, com banco próprio (`celeno_kratos`). A
configuração está em `kratos/` e o binário fica em `bin/`, fora do git: baixe o
`kratos_1.3.1-linux_64bit.tar.gz` das releases do GitHub e extraia o `kratos` em `bin/`. Ele escuta em
`127.0.0.1`: o público na 4443 e o admin na 4444.

```bash
createdb celeno_kratos
cp kratos/.env.example kratos/.env   # ajuste o DSN e gere os segredos
(set -a; . kratos/.env; set +a; ./bin/kratos migrate sql -e --yes -c kratos/kratos.yml)
(set -a; . kratos/.env; set +a; ./bin/kratos serve -c kratos/kratos.yml --dev)   # deixe rodando
```

A API, em outro terminal:

```bash
uv sync
cp .env.example .env            # ajuste DATABASE_URL e gere o SERVICE_TOKEN
createdb celeno
uv run --env-file .env alembic upgrade head
uv run --env-file .env uvicorn app.main:app --reload   # 127.0.0.1:8000, /docs
```

Não há cadastro aberto. A conta da médica nasce por um comando, que pede a senha (8 caracteres ou mais) no
terminal:

```bash
uv run --env-file .env python -m app.cli create-doctor --name "Dra. Fulana" --email fulana@example.com
```

Com `ENVIRONMENT=local` e `LOCAL_USER_EMAIL`/`LOCAL_USER_PWD` no `.env`, o primeiro start já cria essa
médica: dá para logar no front na hora.

## Testar

```bash
cp .env.test.example .env.test
createdb celeno_test
uv run --env-file .env.test pytest
```

O conftest recusa um `DATABASE_URL` que não termine em `_test`, porque a suíte limpa as tabelas.

Os testes falam com um Kratos falso (`tests/kratos.py`), no transporte do httpx. Só o
`test_kratos_integration.py` fala com o de verdade, e é pulado quando ele não está no ar.

Três arquivos de teste não encostam no banco e valem por si: `test_architecture.py` (as regras de camada
da seção 3.2 do CLAUDE.MD, lidas no AST), `test_exceptions.py` (todo erro declara código e status, sem
repetir código) e `test_services.py` (todo `get_...` de todo service entrega o que o nome diz).

## As camadas, em uma linha cada

```
api/              borda HTTP: valida entrada, chama o `me`, devolve camelCase
schemas/          Pydantic, só entrada
domain/reception  o `me`: a porta de todo caso de uso
domain/services   as portas para outro contexto e para a infrastructure
domain/<ctx>/     as entidades e a regra de negócio
models/           SQLAlchemy e as queries (repositório)
infrastructure/   conexões HTTP e o provedor de identidade
core/             config e a session do banco
```

Fluxo: `api → reception (me) → services → domain/<contexto> → models`, com a `session` descendo por
parâmetro. `domain` não conhece `api` nem `infrastructure`, e um contexto não importa outro.

## Fatia de exemplo: `POST /customers`

1. `api/customers.py` valida o corpo com `schemas/customer.py` e chama `me.register_customer`.
2. `domain/reception.py` pede a fábrica ao `RegistryService` e manda a entidade se salvar.
3. `domain/registry/customer.py` confere o que é dela no `_check`: o código não repete, e o estado e a
   cidade do endereço existem — perguntando ao contexto `worldwide` **pelo service**, nunca por import.
4. `models/customer.py` grava a linha; `api/camel.py` devolve tudo em camelCase.

Um erro de negócio pelo caminho (`CustomerCodeTaken`, `StateNotFound`) vira
`{errorCode, message}` com o status que a própria exceção declara.

## O que foi deixado de fora de propósito

- **Redis, fila (RQ), storage (pasta/S3) e geoprocessamento**, que o no-prumo-api tem. Entram em
  `infrastructure/` quando o primeiro caso de uso precisar.
- **Paginação** nas listagens (`models/base.py`, `find_all`), marcada com `ponytail:`.
