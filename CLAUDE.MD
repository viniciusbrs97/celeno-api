# celeno-api — guia do projeto para agentes

> Arquitetura em camadas, organização de pastas e convenções. O esqueleto veio do no-prumo-api.

---

## 1. Propósito

**A definir.** O projeto nasceu agora, do esqueleto do no-prumo-api, e ainda não tem domínio próprio.

O que existe hoje é o ponto de partida, não o destino: um cadastro mínimo (cliente → unidade), os lugares
(país/estado/cidade) como dado de referência, autenticação e uma conexão com serviço externo. Está aí para
mostrar o **formato** de cada camada, e para ser substituído.

Quando o primeiro domínio de verdade aparecer: renomeie `domain/registry/` para o contexto do seu mundo
(nome do mundo, não da camada técnica), e apague o que sobrar — entidade, model, schema, router, migration
e teste. O `tests/test_architecture.py` segue cobrando as regras da seção 3.2 sem precisar de ajuste, e as
seções 3 e 4 deste arquivo valem desde a primeira linha de código.

---

## 2. Stack

- **Python 3.13**, gerenciado com **uv**; venv em `.venv/` na raiz. Rodar com `uv run ...`.
- **API**: FastAPI + SQLAlchemy 2 (async) + asyncpg.
- **Banco**: Postgres, com a conexão em `DATABASE_URL` (`.env`, rodar com `uv run --env-file .env ...`).
  Migrations com Alembic (`migrations/`). **Este projeto é o dono do schema.**
- Sem Redis, sem fila, sem storage: o no-prumo-api tem os três, e eles entram em `infrastructure/`
  quando o primeiro caso de uso precisar.

---

## 3. Estrutura

```
app/
├── main.py              # FastAPI() + include_router + registro dos handlers de erro
├── exceptions.py        # exceções de negócio, uma classe simples por caso
├── core/config.py       # configuração (variáveis de ambiente)
├── core/database.py     # engine, session e SessionDep
├── api/                 # routers + resources (borda HTTP)
│   ├── dependencies.py  # `MeDep`: o usuário logado; `VisitorDep`: sem login; `ServiceDep`: chamada de outro serviço, com o token de serviço conferido
│   └── errors.py        # handler: BusinessError → {errorCode, message} com o status dela
├── schemas/             # Pydantic — só validação de entrada
├── models/              # SQLAlchemy + as queries (repositório)
├── domain/              # contextos delimitados (linguagem ubíqua)
│   ├── reception.py     # a recepção: User, quem está usando o sistema (`me`)
│   ├── services.py      # as portas para os outros contextos e para a infrastructure
│   ├── registry/        # o cadastro: customer.py, units.py
│   ├── worldwide/       # os lugares: countries.py, states.py, cities.py
│   └── accounts/        # as contas: users.py (a linha de `users`; quem usa o sistema é a reception)
└── infrastructure/      # conexões (connections.py) e o provedor de identidade (auth.py)
```

### 3.1 Papel de cada camada

- **`api/`** recebe a requisição, valida a entrada, chama um método do `me` (o `User` de
  `domain/reception.py`, entregue por `api/dependencies.py`) e devolve o resultado em camelCase. Exceção de
  negócio (`BusinessError`) vira resposta HTTP em `api/errors.py`. Não tem regra de negócio, não faz query.
- **`schemas/`** existe para validar **entrada** (corpo de POST/PUT). Path/query usam type hint na
  assinatura. Resposta não precisa de `response_model` — retornar `dict` é aceito. Não tipar por tipar.
- **`models/`** é o mapeamento SQLAlchemy **e** o repositório: as queries são `@classmethod async` no
  próprio model (`find_by_id`, `find_by_customer`...). Quem faz a query carrega os relacionamentos que vai
  entregar (`selectinload`), porque lazy load em async estoura `MissingGreenlet`.
- **`domain/`** são as entidades (`CustomerEntity`, `UnitEntity`...). A entidade é um **objeto**: tem os
  atributos de inicialização dela, as propriedades dela e métodos de instância. Pode vir do banco ou ser
  nova, e só o `save(session)` a persiste. Aponta para seu model como `repository`; a linha fica em
  `_instance`, e fora da entidade ninguém a usa. O que só a própria classe usa é privado (`_`). Nasce por
  fábricas de classe: `create_with_instance(instance)`, `create_with_id(session, id)` (cada entidade busca
  no seu model e levanta a própria exceção) e `create(session, data)` (`{'id': ...}` busca, outros dados
  instanciam uma nova). Método de classe só para fábrica. Regra conferida antes de gravar é o gancho
  `_check`. Método de instância que lista filhos cria as entidades filhas e já devolve dicts
  (`CustomerEntity.listing_units`). Regra de negócio mora aqui.
  - **`domain/reception.py`** tem o `User`: a porta de entrada de todo caso de uso. Recebe as fábricas dos
    outros contextos via `domain/services.py` e repassa suas `credentials` às entidades.
- **`domain/services.py`** são as portas do domínio para o que ele não importa: outro contexto ou a
  infrastructure. Cada `Service` diz em `_domain` a qual módulo leva, em texto, importado só quando alguém
  pede algo de lá, e só tem métodos `get_...` (`RegistryService.get_a_customer_factory()` →
  `CustomerEntity`). Sem regra nem caso de uso: quem chama a conexão é quem tem o caso de uso. O nome do
  service diz o que ele entrega. Service novo é uma subclasse, e nenhum outro arquivo usa `import_module`.
  `tests/test_services.py` chama todos os `get_...`: nome errado em `_domain` só apareceria no uso.
- **`infrastructure/`** são serviços técnicos que **não** pertencem ao domínio. Recebe e devolve tipos
  simples (dict, caminho) — não conhece entidades nem models. Conexão é **uma chamada por método**:
  sequência de passos e estado entre chamadas ficam numa peça da infrastructure que a usa
  (`Authentication`). Conexões herdam de `BaseConnection`: apontam o `base_url` e os `headers` que mandam
  sempre, e declaram o próprio `Error` (`class Error(BaseConnection.Error)`), que a própria conexão traduz
  para o erro de negócio (`CepUnavailable`).

### 3.1.1 Autenticação

- A tabela `users` é a fonte da verdade do usuário; o provedor de identidade cuida só do burocrático
  (login por email, senha, sessão) e é alcançado por `users.auth_id`. Trocar de provedor é reescrever
  `infrastructure/auth.py`; nada que aponta para `users.id` muda.
- **Backend for frontend:** o front fala só com esta API. As rotas `/auth/*` (`api/auth.py`) rodam os
  fluxos do provedor e guardam o token da sessão no nosso cookie `celeno_session` (HttpOnly,
  SameSite=Strict). O `get_me` lê o cookie, pergunta quem é e busca o usuário em `users`; o token fica em
  `me.credentials`.
- Toda rota usa `MeDep`, menos o cadastro e as rotas de visitante de `/auth`. Chamada de outro serviço usa
  `ServiceDep`, que quer o token de serviço: a sessão de um usuário não serve, nem o token serve de sessão.
  Nos testes, o fixture `client` já vem logado; `anonymous_client` passa pela autenticação de verdade.
- O provedor de hoje guarda identidades e sessões **no processo** (`ponytail:` em
  `infrastructure/auth.py`): serve para desenvolver e para os testes, não para produção.

### 3.2 Fluxo e dependência

```
api → domain/reception (me) → domain/services (portas) → domain/<contexto> → models
                                          └──→ infrastructure
```

- `domain` não conhece `api` nem `infrastructure`; só `domain/services.py` sabe o nome dos módulos dela.
- **Fronteira entre contextos:** um módulo de `domain/` só importa entidades que vivem no **mesmo**
  contexto (`registry/customer.py` importa `registry/units.py`). Importar de outro contexto é proibido
  (`registry` não importa nada do `worldwide`). Quando um caso de uso precisa de outro contexto, quem
  costura é o `domain/services.py`: o domain pede a fábrica ao service (`CustomerEntity` →
  `WorldwideService.get_a_state_factory()`), nunca importa o outro contexto direto. Vale para a
  `reception`.
- **Cada assunto no seu contexto.** País, estado e cidade são do `worldwide`, não do cliente que os usa.
  Assunto novo que não é do cadastro não entra no `registry` só porque o cliente foi o primeiro a precisar.
- Contexto novo só nasce quando o primeiro código dele aparecer, com nome do mundo, não da camada técnica.
- `infrastructure` só conhece `core` e `app/exceptions.py` (cada peça levanta o erro de negócio dela);
  nenhuma outra camada do projeto.
- `domain` não conhece a borda HTTP (FastAPI, `app.api`, `app.schemas`): o router converte o que recebe em
  tipos simples (`body.model_dump()`). Essas regras são verificadas em `tests/test_architecture.py`.
- A `session` do banco nasce no router (`Depends`) e desce por parâmetro: api → `me` → entidade → model.
  Nada de sessão global ou guardada em atributo de classe.

---

## 4. Convenções

- **Imports internos por módulo, nunca por classe:** `from app import exceptions` e depois
  `exceptions.CustomerNotFound`; `from app.core import config` e `config.VIA_CEP_URL`. Vale para `app.*` e
  `tests.*`; bibliotecas de fora seguem o idioma delas (`from typing import Any`). Quando o nome do módulo
  bate com uma variável (módulos de entidade como `customer`, `units`), importe o pacote do contexto
  (`from app.domain import registry` → `registry.customer.CustomerEntity`). `__init__.py` é a interface do
  pacote e pode reexportar classes (`models.Customer`). Constante de configuração é lida de `config` na
  hora do uso, então teste troca com `monkeypatch.setattr(config, ...)`.
- **O código é em inglês.** Identificador, módulo, arquivo, docstring, comentário, mensagem de exceção,
  nome de teste, mensagem de commit. Este arquivo e documentos de decisão ficam em português.
- Toda classe de `domain` e `infrastructure` nasce por fábrica `@classmethod` (`create...`). Ninguém chama
  `Cls(...)` fora da própria classe.
- **Comportamento mora em classe.** Módulo de `domain/` e `infrastructure/` não tem função solta: nem
  pública, nem auxiliar com `_` (vira método, `@classmethod` ou `@staticmethod` da classe que a usa), nem
  um módulo de funções avulsas. Constante que só uma classe usa é atributo dela. Antes de criar a função,
  pergunte **de quem é essa regra** e ponha na entidade dona: "essa cidade é deste estado?" é pergunta do
  estado, não do cliente. Ficam como função: rota (`api/`), dependência do FastAPI, handler de erro e
  helper de borda (`camel.py`). O `tests/test_architecture.py` cobra.
- Contrato externo em camelCase, código interno em snake_case, conversão **só** na borda (`api/`), com o
  helper em **um** módulo.
- Erro de negócio herda de `BusinessError` (`app/exceptions.py`) e declara o próprio status HTTP e o
  `error_code` em kebab-case, que vai no corpo:
  `class CustomerNotFound(BusinessError): status = 404; error_code = 'customer-not-found'`. A mensagem é o
  texto da exceção. Um handler só, em `api/errors.py`, transforma qualquer `BusinessError` em
  `{errorCode, message}`. Exceção nova = uma classe; `tests/test_exceptions.py` confere código e status.
- **A mensagem de um `BusinessError` chega ao usuário:** nada do que usamos (o provedor, o serviço de CEP)
  nem de texto cru de biblioteca ou serviço (`{exc}`). A causa vai no `from exc`, e o `api/errors.py` põe
  no log a de todo 5xx. O `tests/test_architecture.py` cobra os nomes.
- Falhar cedo: busca que não acha levanta exceção, não devolve entidade embrulhando `None`.
- Config lida em `core/config.py`: obrigatória com `os.environ['X']` (falta variável, a aplicação não
  sobe), opcional com `.get()` e default explícito.
- Estratégia é subclasse: `Base<X>` com o algoritmo comum e ganchos que levantam `NotImplementedError`,
  uma subclasse por variante.
- **Testes com pytest**, em `tests/`, contra um banco `*_test` (o conftest recusa outro nome, porque limpa
  as tabelas): `uv run --env-file .env.test pytest`. Async com `pytest.mark.anyio`; a API é chamada em
  processo (`httpx.ASGITransport`). Lógica nova não trivial nasce com teste.

---

## 5. Formato de entrega esperado

- Qual fluxo foi tocado e quais camadas mudaram.
- Mudança de schema do banco, quando houver.
- Comandos e testes executados, com resultado real.
- O que **não** foi validado — em especial integração externa (banco, serviços de fora).
