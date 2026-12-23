# celeno-api

Começou agora, do esqueleto do `no-prumo-api`: mesmas camadas, mesmas convenções. O domínio ainda é o de
partida — um cadastro mínimo de cliente e unidade, que dá para ler de ponta a ponta e existe para ser
trocado pelo domínio de verdade quando ele aparecer.

FastAPI + SQLAlchemy 2 async + asyncpg + Alembic, Python 3.13 com uv. O guia da arquitetura é o
[`CLAUDE.MD`](CLAUDE.MD).

## Subir

```bash
uv sync
cp .env.example .env            # ajuste DATABASE_URL e gere o SERVICE_TOKEN
createdb celeno
uv run --env-file .env alembic upgrade head
uv run --env-file .env uvicorn app.main:app --reload   # 127.0.0.1:8000, /docs
```

Com `ENVIRONMENT=local` e `LOCAL_USER_EMAIL`/`LOCAL_USER_PWD` no `.env`, o primeiro start já cria esse
usuário: dá para logar no front na hora.

## Testar

```bash
cp .env.test.example .env.test
createdb celeno_test
uv run --env-file .env.test pytest
```

O conftest recusa um `DATABASE_URL` que não termine em `_test`, porque a suíte limpa as tabelas.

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

- **Provedor de identidade de verdade.** `infrastructure/auth.py` guarda identidades e sessões no
  processo: reinício desloga todo mundo e dois workers não compartilham sessão. Trocar por Ory Kratos,
  Auth0 ou Cognito é reescrever só essa classe, virando uma `BaseConnection`.
- **Redis, fila (RQ), storage (pasta/S3) e geoprocessamento**, que o no-prumo-api tem. Entram em
  `infrastructure/` quando o primeiro caso de uso precisar.
- **Paginação** nas listagens (`models/base.py`, `find_all`), marcada com `ponytail:`.
