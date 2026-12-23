# Celeno: acompanhamento de pacientes — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** trocar o domínio de partida pelo acompanhamento de pacientes da médica. Ela cadastra pacientes e lança
peso e caneta. O sistema calcula o IMC e mostra o gráfico. A médica convida o paciente pelo WhatsApp, os acessos ficam
registrados e o relatório sai pelo navegador.

**Architecture:** o celeno-api ganha o contexto `clinic` (pacientes, lançamentos, canetas) e o registro de acessos
em `accounts`. A autenticação passa para o Ory Kratos, portado do no-prumo-api, com o mesmo BFF por cookie. O
celeno-app troca as telas de cliente pelas de paciente e usa o ApexCharts no gráfico. O relatório é uma página com CSS
de impressão. O deploy (Cloudflare Pages + Tunnel no i3) é a última tarefa e espera o domínio.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2 async, Alembic, pytest, Ory Kratos v1.3.1 · Vue 3 (Options API),
Vuetify, Pinia, axios, ApexCharts.

**Spec:** `docs/superpowers/specs/2026-12-23-celeno-acompanhamento-design.md` (no celeno-api). Leia junto com este
plano.

## Global Constraints

- **API:** valem todas as convenções do `celeno-api/CLAUDE.MD`.
  - Imports internos por módulo, nunca por classe. Código, docstring, teste e commit em inglês.
  - Comportamento mora em classe em `domain/` e `infrastructure/`, nada de função solta. A instância nasce por
    fábrica `create...`, e método de classe é só para fábrica.
  - Cada erro de negócio é uma classe `BusinessError` com `status` e um `error_code` em kebab-case. A mensagem não
    nomeia o que usamos (Kratos etc.).
  - camelCase só na borda (`api/`). Fluxo `api → reception → services → domain/<ctx> → models`, com a `session` por
    parâmetro.
- **App:** valem todas as convenções do `celeno-app/CLAUDE.md`.
  - Options API, com o `<script>` depois do `<template>`.
  - Parâmetro de arrow com o nome do singular da coleção, early return, nada de ternário aninhado.
  - Lógica sem Vue num `.js` da raiz do `src`, com o `*.check.js` irmão rodado pelo `npm run check`.
  - Cor, fonte, raio e breakpoint só de `_variables.scss`.
  - `api/index.js` nomeia as chamadas pelo que perguntam. A frase de cada `errorCode` fica no `SENTENCES`.
- **Valores fixos:**

  | O quê | Valor |
  |---|---|
  | Validade do convite | 7 dias |
  | Token do convite | `secrets.token_urlsafe(32)`, guardado como sha256 hex |
  | Link do convite | `FRONT_URL + '/convite/' + token` |
  | Senha mínima | 8 caracteres |
  | Altura | 0,50 a 2,50 m, numeric(3,2), obrigatória |
  | Peso | 20 a 400 kg, numeric(5,1) |
  | Dose | maior que 0 e até 50 mg, numeric(5,2) |
  | IMC | peso ÷ altura², uma casa decimal, ROUND_HALF_UP |
  | Fuso de "hoje" | `America/Sao_Paulo` |
  | Tela de acessos | os 200 últimos |
  | Texto base do app | 16 px ou mais |
  | Formatos na tela | datas `dd/mm/aaaa`, números com vírgula |
  | WhatsApp | `https://wa.me/?text=` + mensagem codificada |
- **Dependências:** a API não ganha nenhuma. O app ganha só `apexcharts ^8.10.0` e `vue3-apexcharts ^1.11.3`, as
  versões do no-prumo-app.
- **Sem soft delete:** apagar apaga a linha.
- **Logs:** nenhum dado de saúde em log (peso, doença, medicação). Nome de quem acessou, no registro de acessos, pode.
- **Git:** branch `acompanhamento` em cada repo, um commit por tarefa, com a mensagem terminando em
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Comandos:** os da API rodam na raiz do celeno-api, os do app na raiz do celeno-app.
  - Testes da API: `uv run --env-file .env.test pytest`.
  - App: `npm run check && npm run lint && npm run build`.

## Review Focus

- **Link de convite aberto de novo depois de aceito** (o paciente clica outra vez na conversa do WhatsApp): responde
  `404 invite-not-found`, nunca 500, e a tela diz para pedir um link novo. Testado na Tarefa 6
  (`test_a_used_link_is_not_found_again`).
- **E-mail cadastrado com maiúsculas** (`Maria@Example.com`): o login com `maria@example.com` funciona. Testado na
  Tarefa 6 (`test_accepting_creates_the_access_and_logs_in`).
- **Peso digitado com vírgula** (`94,5`) no formulário: chega à API como `94.5`. Testado na Tarefa 10
  (`parseDecimal`).
- **Paciente com nenhum ou um lançamento:** o gráfico e o relatório mostram "—" na redução, sem quebrar. Testado na
  Tarefa 12 (`reduction`).
- **Caneta do último lançamento apagada do cadastro:** o formulário abre sem caneta escolhida, sem erro. Testado na
  Tarefa 12 (`defaultPen`).

---

## Parte A — celeno-api

### Task 1: Tirar o domínio de partida e o soft delete

**Files:**
- Delete:
  - `app/domain/registry/`, `app/domain/worldwide/`
  - `app/models/customer.py`, `app/models/state.py`, `app/models/unit.py`
  - `app/schemas/customer.py`, `app/schemas/unit.py`
  - `app/api/customers.py`, `app/api/units.py`, `app/api/locations.py`
  - `tests/test_customers.py`
- Modify:
  - `app/main.py`, `app/domain/services.py`, `app/domain/reception.py`, `app/domain/base.py`
  - `app/models/__init__.py`, `app/models/base.py`, `app/models/user.py`, `app/domain/accounts/users.py`
  - `app/schemas/base.py`, `app/schemas/user.py`
  - `app/exceptions.py`, `app/infrastructure/connections.py`, `app/core/config.py`
  - `.env.example`, `.env.test.example`, `tests/conftest.py`

**Interfaces:**
- Produces:
  - `schemas.base.EMAIL` (a regex que hoje mora em `schemas/customer.py`).
  - `BaseEntity.delete(session)` passa a apagar a linha (`await session.delete(self._instance); await session.flush()`).
  - `models.Base.find_by_id` e `find_all` deixam de filtrar `deleted`. `BaseEntity.hidden_fields` passa a ter
    `frozenset()` como padrão.
  - `models.User` perde `deleted`, e o índice `uq_users_email_active` vira o índice único `uq_users_email` em
    `lower(email)`, sem `WHERE`.

- [ ] **Step 0: Criar a branch:** `git switch -c acompanhamento`.
- [ ] **Step 1: Rodar a suíte antes**
  - Comando: `uv run --env-file .env.test pytest -q`.
  - Esperado: tudo PASS. É a linha de base.
- [ ] **Step 2: Apagar o que está em "Delete" e tirar as referências.**
  - Em `main.py`: os routers apagados.
  - Em `services.py`: `RegistryService`, `WorldwideService` e `ConnectionService`.
  - Em `reception.py`: as propriedades `customer`, `unit`, `country` e `state` das `Factories`, e todos os métodos
    de cliente, unidade, lugares e CEP. `sign_up` fica até a Tarefa 2.
  - Em `exceptions.py`: `Customer*`, `Unit*`, `Country*`, `State*`, `City*` e `Cep*`.
  - Em `connections.py`: `ViaCepConnection`.
  - Em `config.py` e nos `.env*.example`: `VIA_CEP_URL`.
  - Em `conftest.py`: `TABLES = 'users'`, e saem `PLACES`, a carga de lugares e o fixture `customer`.
  - `schemas/user.py` passa a importar `EMAIL` de `schemas.base`.
- [ ] **Step 3: Tirar o soft delete** em `models/base.py`, `domain/base.py`, `models/user.py` e
  `accounts/users.py` (`hidden_fields = frozenset({'auth_id', 'created_at', 'updated_at'})`), como descrito em
  Interfaces.
- [ ] **Step 4: Conferir que não sobrou nada**
  - Comando: `grep -rniwE 'customers?|units?|ceps?|viacep|worldwide|registry|deleted' app tests`.
  - Esperado: nenhuma linha.
- [ ] **Step 5: Rodar a suíte:** `uv run --env-file .env.test pytest -q`. Esperado: PASS (arquitetura, exceções,
  services e auth).
- [ ] **Step 6: Commit**
  - `git add -A app tests .env.example .env.test.example`
  - Mensagem: `Remove the starting domain and soft delete: deleting now deletes the row`.

### Task 2: Contas no Kratos, papel do usuário e o comando da médica

**Files:**
- Modify:
  - `app/infrastructure/connections.py`, `app/infrastructure/auth.py` (reescrito), `app/core/config.py`
  - `app/models/user.py`, `app/domain/accounts/users.py`, `app/domain/reception.py`
  - `app/api/users.py`, `app/schemas/user.py`, `app/main.py`
  - `.env.example`, `.env.test.example`, `.gitignore`, `README.md`
  - `tests/conftest.py`, `tests/test_auth.py` (reescrito)
- Create:
  - `kratos/kratos.yml`, `kratos/identity.schema.json`, `kratos/.env.example`
  - `app/cli.py`
  - `tests/kratos.py`, `tests/test_accounts.py`, `tests/test_kratos_integration.py`

**Interfaces:**
- Consumes: o `no-prumo-api` como fonte. Copiar e cortar:
  - `app/infrastructure/connections.py:255-307` (as duas conexões Kratos);
  - `app/infrastructure/auth.py:26-146` (sem `AuthFlowStore`, tiles, verificação e recuperação);
  - `tests/test_auth.py:19-107` (`FakeKratos`).
- Produces:
  - `config.KRATOS_PUBLIC_URL` e `config.KRATOS_ADMIN_URL` (obrigatórias), `config.MIN_PASSWORD_LENGTH = 8`.
  - `KratosAdminConnection`:
    - `create_identity(email, password) -> str`
    - `update_identity(auth_id, email, password) -> None`: `PUT /admin/identities/{auth_id}` com
      `{'schema_id': 'default', 'state': 'active', 'traits': {'email': email}, 'credentials': {'password': {'config': {'password': password}}}}`
    - `delete_identity(auth_id) -> None`
  - `KratosPublicConnection`: `start_flow(kind)`, `continue_flow(kind, flow_id, payload)`, `find_session(token)`,
    `end_session(token)`.
  - `infrastructure.auth.Authentication`:
    - `create_identity(email: str, password: str) -> str`: levanta `InvalidPassword` antes de chamar o Kratos se
      `len(password) < MIN_PASSWORD_LENGTH`, e `EmailAlreadyRegistered` no 409.
    - `set_credentials(auth_id: str, email: str, password: str) -> None`: mesma regra de senha; 404 vira
      `UserNotFound`.
    - `delete_identity(auth_id: str) -> None`
    - `log_in(email, password) -> {'token', 'auth_id', 'expires_at'}`
    - `whoami(token) -> {'auth_id', 'expires_at'}`
    - `log_out(token) -> None`
    - O resto (Kratos fora do ar ou resposta inesperada) vira `AuthUnavailable`, pelo `_translating` do no-prumo.
  - `models.User.role`: `String(10)`, com o check `role IN ('doctor', 'patient')` (`ck_users_role`).
    `UserEntity.columns = ('auth_id', 'name', 'email', 'role')`, e o `__init__` ganha `role: str = 'patient'`.
  - `UserEntity.signing_up(session, password)`: um `contextlib.asynccontextmanager`.
    - Ao entrar: confere o e-mail (`_check`), cria a identidade e salva a linha com flush.
    - Ao sair sem erro: `commit`.
    - Com erro: `rollback`, apaga a identidade (como o `_forget_identity` de hoje) e relança.
  - `UserEntity.sign_up(session, password)` passa a ser `async with self.signing_up(session, password): pass`.
  - `reception.User.role -> str | None` (de `user_dict`).
  - `reception.User.create_doctor(session, name, email, password) -> dict`.
  - `create_local_user` cria com `role='doctor'`.
  - `reception.User.sign_up` sai. `POST /users` e `SignUpInput` saem.
  - Fixtures de `tests/conftest.py`:
    - `kratos` (autouse): `FakeKratos` no transporte padrão do httpx. Não instala o fake nos testes marcados com
      `@pytest.mark.real_kratos` (marcador registrado em `[tool.pytest.ini_options] markers` do `pyproject.toml`).
    - `doctor`: um `models.User` com `role='doctor'`, `name='Dra. Check'`, e-mail `doctor@example.com` e `auth_id`
      criado no fake. Substitui o fixture `user`.
    - `client`: a API logada como `doctor`, por override do `get_me`, como hoje.
    - `log_in_as(user)`: grava no `anonymous_client` o cookie de uma sessão do fake para aquele usuário.
  - `tests/kratos.py`: a classe `FakeKratos`, com `add(email, password, auth_id=None) -> str`,
    `session_for(auth_id) -> str`, `identities`, `calls`, `down` e `next_id`.
    - Também atende `PUT /admin/identities/{id}`: troca o e-mail e a senha, e devolve 404 se o id não existe.
    - O `DELETE` remove a identidade e as sessões dela.

- [ ] **Step 0: Confirmar o update de identidade no Kratos v1.3.1 (o spec pede isso antes do código)**
  - Preparar: `cp ../no-prumo-api/bin/kratos bin/kratos`, `createdb celeno_kratos`, escrever
    `kratos/kratos.yml`, `kratos/identity.schema.json` e `kratos/.env` (abaixo), e rodar
    `(set -a; . kratos/.env; set +a; ./bin/kratos migrate sql -e --yes -c kratos/kratos.yml)`.
  - Subir: `(set -a; . kratos/.env; set +a; ./bin/kratos serve -c kratos/kratos.yml --dev)`.
  - Com `curl`: criar a identidade (`POST :4434/admin/identities`), trocar a senha com o `PUT` de Interfaces e fazer
    login no fluxo api (`GET :4433/self-service/login/api` e depois `POST ...?flow=`) com a senha nova.
  - Esperado: o login com a senha nova dá 200 e com a antiga dá 400.
  - **Se o `PUT` não trocar a senha:** `update_identity` vira apagar e criar, e `set_credentials` passa a devolver o
    `auth_id` novo (`-> str`), que a Tarefa 6 grava em `users.auth_id`. Anote o resultado no commit.
- [ ] **Step 1: Escrever a configuração do Kratos**
  - `kratos.yml`: parte do `../no-prumo-api/kratos/kratos.yml`.
    - `serve.public.host: 127.0.0.1` e `serve.admin.host: 127.0.0.1`.
    - Métodos: só `password` ligado, `code`, `link` e `profile` desligados.
    - Fluxos: `registration`, `verification` e `recovery` com `enabled: false`.
    - Sem `session.whoami.tokenizer`, sem `feature_flags`.
    - `courier.smtp` só porque a configuração exige: nenhum fluxo envia e-mail.
  - `identity.schema.json`: o do no-prumo sem `verification` e `recovery`, com `$id` celeno.
  - `kratos/.env.example`: `DSN` (`celeno_kratos`), `SECRETS_COOKIE`, `SECRETS_CIPHER`,
    `COURIER_SMTP_CONNECTION_URI`.
  - `.gitignore` ganha `kratos/.env`.
  - `.env*.example` ganham `KRATOS_PUBLIC_URL=http://127.0.0.1:4433` e `KRATOS_ADMIN_URL=http://127.0.0.1:4434`.
- [ ] **Step 2: Escrever os testes que falham.**
  - `tests/test_auth.py` (todos com o `FakeKratos`):
    - `test_log_in_sets_an_http_only_strict_cookie_and_identifies_the_user`: `set-cookie` com `HttpOnly` e
      `SameSite=strict`; `/users/me` → `email == 'doctor@example.com'` e `role == 'doctor'`.
    - `test_a_wrong_password_says_the_same_as_an_unknown_email`: os dois 401, com corpos iguais.
    - `test_logging_out_drops_the_session`: 204, e depois `/users/me` dá 401.
    - `test_kratos_down_is_a_502`: `kratos.down = True` no login → 502 `auth-unavailable`.
    - `test_an_identity_without_a_user_cannot_log_in`: `kratos.add('ghost@example.com')` → 401
      `invalid-credentials`.
    - `test_the_service_token_is_not_a_session`: `GET /users/me` com `Bearer SERVICE_TOKEN` → 401.
    - `test_there_is_no_open_sign_up`: `POST /users` → status em `(404, 405)`.
  - `tests/test_accounts.py`:
    - `test_create_doctor_makes_a_doctor_with_an_identity`: `reception.User.create().create_doctor(session, 'Dra. Ana', 'Ana@Example.com', 'segredo123')`
      → linha com `role == 'doctor'` e `email == 'ana@example.com'`; `'ana@example.com' in kratos.identities`.
    - `test_the_local_user_is_a_doctor`: `create_local_user(session, 'local@example.com', 'segredo123')` → `role == 'doctor'`.
    - `test_a_short_password_is_refused_before_kratos`: `Authentication.create_authenticator().create_identity('x@example.com', '1234567')`
      levanta `InvalidPassword`, e `kratos.calls == []`.
    - `test_set_credentials_changes_email_and_password`: depois de `add('a@example.com', 'senha-antiga')`,
      `set_credentials(id, 'b@example.com', 'senha-nova1')` → `log_in('b@example.com', 'senha-nova1')` funciona e
      `log_in('a@example.com', 'senha-antiga')` levanta `InvalidCredentials`.
    - `test_a_failed_save_deletes_the_identity_it_created`: um `kratos.next_id` igual ao `auth_id` do `doctor` faz o
      insert quebrar, e então `('DELETE', f'/admin/identities/{doctor.auth_id}') in kratos.calls`.
  - `tests/test_kratos_integration.py`: o ciclo do Step 0 (criar, logar, `set_credentials`, logar com a senha nova,
    apagar) contra o Kratos real, via `Authentication`.
    - Marcado com `@pytest.mark.real_kratos`.
    - `pytest.skip` quando `GET {KRATOS_PUBLIC_URL}/health/ready` falhar.
- [ ] **Step 3: Rodar e ver falhar:** `uv run --env-file .env.test pytest tests/test_auth.py tests/test_accounts.py -q`.
  Esperado: FAIL (falta conexão, `role`, `create_doctor`).
- [ ] **Step 4: Implementar** o que está em Interfaces.
  - `app/cli.py`: `python -m app.cli create-doctor --name NAME --email EMAIL`. A senha vem por `getpass` duas vezes
    e tem de bater. Roda `create_doctor` numa `database.SessionLocal()`.
  - O README troca "o provedor em memória" pelos passos do Kratos (binário, banco, `.env`, migrate, serve) e pelo
    comando da médica.
- [ ] **Step 5: Rodar a suíte:** `uv run --env-file .env.test pytest -q`. Esperado: PASS. A integração passa com o
  Kratos de pé, ou é pulada.
- [ ] **Step 6: Testar o comando à mão**, com o Kratos de pé e o banco local migrado (ele só fica migrado na Tarefa
  8, então este passo pode esperar até lá).
  - Comando: `uv run --env-file .env python -m app.cli create-doctor --name "Dra. Teste" --email teste@example.com`.
  - Esperado: sem erro, e o login no front funciona.
- [ ] **Step 7: Commit:** `Authentication on Ory Kratos, a role per user and the command that creates the doctor; no open sign-up`.

### Task 3: Pacientes

**Files:**
- Create:
  - `app/models/patient.py`
  - `app/domain/clinic/__init__.py`, `app/domain/clinic/patients.py`
  - `app/schemas/patient.py`, `app/api/patients.py`
  - `tests/test_patients.py`
- Modify:
  - `app/models/__init__.py`, `app/domain/services.py`, `app/domain/reception.py`
  - `app/api/users.py`, `app/api/errors.py`, `app/exceptions.py`, `app/main.py`
  - `tests/conftest.py`

**Interfaces:**
- Produces:
  - `models.Patient` (`patients`):
    - `id: int`, `doctor_id: UUID` (FK `users.id`), `user_id: UUID | None` (FK `users.id` `ON DELETE SET NULL`,
      único), `name: str(255)`, `email: str(255) | None`
    - `height_m: Numeric(3,2)`, `conditions: Text` (padrão `''`), `medications: Text` (padrão `''`)
    - `nutritionist: bool`, `consented_at: DateTime(tz) | None`
    - `invite_token_hash: String(64) | None` (único), `invite_expires_at: DateTime(tz) | None`, timestamps
    - Relacionamento `doctor` (User).
    - Queries: `find_by_id` com `selectinload(doctor)`, `find_by_doctor(session, doctor_id)` ordenado por nome,
      `find_by_user(session, user_id)`.
  - `clinic.patients.PatientEntity`:
    - `columns`: os de cima, menos `id` e os timestamps. `hidden_fields = frozenset({'invite_token_hash'})`.
    - Fábricas: `create_with_id` (`PatientNotFound`), `create_all_of_doctor(session, doctor_id) -> list[Self]`,
      `create_with_user_id(session, user_id) -> Self` (`PatientNotFound`).
    - `check_reader(user_id)`: passa se `user_id` for o `doctor_id` ou o `user_id` do paciente; senão
      `NotAllowed`. `check_writer(user_id)`: passa só para o `doctor_id`; senão `NotAllowed`.
    - `delete_with_everything(session, confirmed: bool) -> None`: sem `confirmed`, `DeletionNeedsConfirmation`;
      com, apaga a linha.
    - `to_dict()` acrescenta `doctor_name`. O e-mail vai em minúsculas.
  - `services.ClinicService` (`_domain = 'app.domain.clinic'`): `get_a_patient_factory()`.
  - `reception.User._check_doctor()`: `NotAllowed` quando `role != 'doctor'`.
  - Métodos do `reception.User`:
    - `list_patients(session)`, `get_patient(session, patient_id)`
    - `register_patient(session, data)`: `doctor_id = self.id`
    - `edit_patient(session, patient_id, data)`
    - `delete_patient(session, patient_id, confirmed)`
    - `get_profile(session) -> dict`, agora async: o paciente ganha `patient_id`.
  - Exceções:
    - `NotAllowed` (403, `not-allowed`), `PatientNotFound` (404, `patient-not-found`).
    - `DeletionNeedsConfirmation` (409) passa a ser sem argumento, com a mensagem
      `'deleting the patient deletes all their data: confirm to go on'`. O ramo `units` sai de `api/errors.py`.
  - `schemas.patient.PatientInput`:
    - `name` (1–255), `email: str | None` (`EMAIL`, ≤255)
    - `height_m: Decimal` (`ge=0.5, le=2.5, decimal_places=2`)
    - `conditions: str = ''` e `medications: str = ''` (≤2000 cada), `nutritionist: bool = False`
  - Rotas:
    - `GET /patients` e `POST /patients` (201)
    - `GET /patients/{patient_id}` e `PUT /patients/{patient_id}`
    - `DELETE /patients/{patient_id}?confirmed=` (204)
  - Fixtures novos:
    - `patient`: id de um `models.Patient` do `doctor`, `name='Maria Souza'`, `email='Maria@Example.com'`,
      `height_m=Decimal('1.65')`.
    - `patient_user`: um `models.User` `role='patient'` com identidade no fake e `patient.user_id` apontando para ele.
    - `TABLES` vira `'patients, users'`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_patients.py`.
  - `test_the_doctor_registers_and_reads_a_patient`:
    - POST com `{name:'Maria Souza', email:'Maria@Example.com', heightM:1.65, conditions:'Hipertensão\nDiabetes tipo 2', medications:'Losartana 50 mg', nutritionist:true}` → 201.
    - O corpo traz `doctorId == str(doctor.id)`, `doctorName == 'Dra. Check'`, `userId is None` e
      `heightM == 1.65`, e `'inviteTokenHash' not in body`.
    - O GET devolve o mesmo.
  - `test_the_list_has_only_her_patients`: o paciente de outra médica (linhas criadas direto) não aparece.
  - `test_another_doctor_cannot_read_or_edit_the_patient`: GET e PUT dão 403 `not-allowed`.
  - `test_the_patient_reads_only_their_own_record`, com `log_in_as(patient_user)`:
    - GET do próprio → 200;
    - GET de outro paciente → 403; PUT do próprio → 403; `GET /patients` → 403.
  - `test_me_of_a_patient_tells_their_patient_id`: `/users/me` → `role == 'patient'` e `patientId == patient`.
  - `test_height_out_of_range_is_a_422`: parametrizado com 0.49 e 2.51.
  - `test_deleting_needs_confirmation`:
    - sem `confirmed` → 409 `deletion-needs-confirmation`;
    - com `confirmed=true` → 204, e o GET seguinte dá 404 `patient-not-found`;
    - `select count(*) from patients` dá 0.
- [ ] **Step 2: Ver falhar:** `uv run --env-file .env.test pytest tests/test_patients.py -q`.
- [ ] **Step 3: Implementar** o que está em Interfaces. A rota de leitura chama `get_patient`, que confere com
  `check_reader(self.id)`. As de escrita usam `check_writer`. A listagem chama `_check_doctor`.
- [ ] **Step 4: Rodar a suíte inteira:** PASS. O `test_architecture.py` cobre o contexto novo, e o
  `test_services.py` o getter novo.
- [ ] **Step 5: Commit:** `Patients: the doctor registers hers, the patient reads only their own record`.

### Task 4: Canetas

**Files:**
- Create: `app/models/pen.py`, `app/domain/clinic/pens.py`, `app/schemas/pen.py`, `app/api/pens.py`, `tests/test_pens.py`
- Modify: `app/models/__init__.py`, `app/domain/clinic/__init__.py`, `app/domain/services.py`,
  `app/domain/reception.py`, `app/exceptions.py`, `app/main.py`, `tests/conftest.py`

**Interfaces:**
- Produces:
  - `models.Pen` (`pens`): `id`, `brand: String(100)` com o índice único `uq_pens_brand` em `lower(brand)`,
    `doses_mg: ARRAY(Numeric(5,2))`, timestamps. Query `find_by_brand(session, brand)` sem diferenciar maiúsculas.
  - `clinic.pens.PenEntity`:
    - `columns = ('brand', 'doses_mg')`.
    - O `__init__` guarda `sorted(set(doses_mg))` e a marca com `.strip()`.
    - `create_with_id` → `PenNotFound`.
    - `_check` → `PenBrandTaken`.
    - `check_dose(dose_mg: Decimal) -> None` → `PenDoseNotFound`.
    - `brand` e `doses_mg` como propriedades.
  - `ClinicService.get_a_pen_factory()`.
  - `reception.User`: `list_pens`, `register_pen`, `edit_pen` e `delete_pen`, todos com `_check_doctor()`.
  - Exceções: `PenNotFound` (404, `pen-not-found`), `PenBrandTaken` (409, `pen-brand-taken`),
    `PenDoseNotFound` (422, `pen-dose-not-found`).
  - `schemas.pen.PenInput`: `brand` (1–100), `doses_mg: list[Decimal]` (`min_length=1`; cada dose `gt=0, le=50,
    decimal_places=2`).
  - Rotas: `GET /pens` e `POST /pens` (201), `PUT /pens/{pen_id}`, `DELETE /pens/{pen_id}` (204).
  - `TABLES` ganha `pens`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_pens.py`.
  - `test_the_doctor_registers_a_pen_with_its_doses_in_order`: `{brand:'Ozempic', dosesMg:[1, 0.25, 0.5, 0.5]}`
    → 201 com `dosesMg == [0.25, 0.5, 1.0]`.
  - `test_a_brand_is_not_registered_twice_ignoring_case`: `'OZEMPIC'` → 409 `pen-brand-taken`.
  - `test_editing_and_deleting_a_pen`: o PUT troca a marca e as doses; o DELETE dá 204; o `GET /pens` volta `[]`.
  - `test_a_pen_needs_a_positive_dose`: parametrizado com `dosesMg` `[]`, `[0]` e `[51]` → 422.
  - `test_a_patient_cannot_see_the_pens`: com `log_in_as(patient_user)`, `GET /pens` → 403.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar** o que está em Interfaces.
- [ ] **Step 4: Rodar a suíte inteira:** PASS.
- [ ] **Step 5: Commit:** `Pens: the doctor's catalog of brands and their doses`.

### Task 5: Lançamentos e IMC

**Files:**
- Create: `app/models/follow_up.py`, `app/domain/clinic/follow_ups.py`, `app/schemas/follow_up.py`,
  `app/api/follow_ups.py`, `tests/test_follow_ups.py`
- Modify: `app/models/__init__.py`, `app/domain/clinic/__init__.py`, `app/domain/clinic/patients.py`,
  `app/domain/services.py`, `app/domain/reception.py`, `app/api/patients.py`, `app/exceptions.py`,
  `app/core/config.py`, `app/main.py`, `tests/conftest.py`

**Interfaces:**
- Consumes: `PenEntity.create_with_id` e `check_dose` (Tarefa 4); `PatientEntity.check_reader` e `check_writer`
  (Tarefa 3).
- Produces:
  - `models.FollowUp` (`follow_ups`):
    - `id`, `patient_id` (FK `patients.id` `ON DELETE CASCADE`), `date: Date`, `weight_kg: Numeric(5,1)`,
      `pen_brand: String(100) | None`, `pen_dose_mg: Numeric(5,2) | None`, timestamps.
    - Constraints: `uq_follow_ups_patient_date` em `(patient_id, date)`, e o check `ck_follow_ups_pen`
      `(pen_brand IS NULL) = (pen_dose_mg IS NULL)`.
    - Queries: `find_by_patient(session, patient_id)` em ordem de data, `find_by_patient_and_date(session, patient_id, date)`.
  - `config.TIMEZONE = 'America/Sao_Paulo'`.
  - `clinic.follow_ups.FollowUpEntity`:
    - `columns = ('patient_id', 'date', 'weight_kg', 'pen_brand', 'pen_dose_mg')`.
    - `create_with_id` → `FollowUpNotFound`.
    - `choose_pen(pen: PenEntity | None, dose_mg: Decimal | None)`: confere a dose na caneta e copia a marca e a
      dose. Com `None`, limpa as duas.
    - `_check`:
      - data depois de hoje em `TIMEZONE` → `FollowUpDateInFuture`;
      - outra linha do paciente na mesma data → `FollowUpDateTaken`;
      - o `IntegrityError` da constraint também vira `FollowUpDateTaken`.
  - Em `PatientEntity`:
    - `bmi_for(weight_kg: Decimal) -> Decimal`: `weight_kg / height_m²`, quantizado em `Decimal('0.1')`
      `ROUND_HALF_UP`.
    - `listing_follow_ups(session) -> list[dict]`: cada `to_dict()` com `bmi`.
    - `add_follow_up(session, data) -> dict`.
    - `edit_follow_up(session, follow_up, data) -> dict`: um lançamento de outro paciente → `FollowUpNotFound`.
    - `data` é `{'date', 'weight_kg', 'pen_id', 'dose_mg'}`; o paciente busca a caneta pelo `pen_id` e chama
      `choose_pen`.
  - `ClinicService.get_a_follow_up_factory()`.
  - Em `reception.User`:
    - `list_follow_ups(session, patient_id)`: leitor.
    - `register_follow_up(session, patient_id, data)`: escritor.
    - `edit_follow_up(session, follow_up_id, data)` e `delete_follow_up(session, follow_up_id)`: acha o lançamento,
      o paciente dele, e confere `check_writer`.
  - Exceções: `FollowUpNotFound` (404, `follow-up-not-found`), `FollowUpDateTaken` (409, `follow-up-date-taken`),
    `FollowUpDateInFuture` (422, `follow-up-date-in-future`).
  - `schemas.follow_up.FollowUpInput`:
    - `date: datetime.date`, `weight_kg: Decimal` (`ge=20, le=400, decimal_places=1`)
    - `pen_id: int | None = None`, `dose_mg: Decimal | None` (`gt=0, le=50, decimal_places=2`)
    - Um `model_validator`: `pen_id` e `dose_mg` vêm juntos ou nenhum.
  - Rotas:
    - `GET /patients/{patient_id}/follow-ups` e `POST /patients/{patient_id}/follow-ups` (201)
    - `PUT /follow-ups/{follow_up_id}` e `DELETE /follow-ups/{follow_up_id}` (204)
    - Cada lançamento sai como `{id, patientId, date, weightKg, penBrand, penDoseMg, bmi, ...}`.
  - `TABLES` ganha `follow_ups`. Fixture `pen`: o id de uma caneta `Ozempic` com `[0.25, 0.5, 1]`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_follow_ups.py` (o paciente tem altura 1,65).
  - `test_a_follow_up_comes_back_with_the_bmi`: `{date:'2026-10-01', weightKg:98}` → 201 com `bmi == 36.0` e
    `weightKg == 98.0`.
  - `test_the_pen_and_dose_are_copied_from_the_catalog`:
    - POST com `penId: pen` e `doseMg: 0.5` → `penBrand == 'Ozempic'` e `penDoseMg == 0.5`.
    - Depois de `DELETE /pens/{pen}`, o lançamento continua com `'Ozempic'` e `0.5`.
  - `test_a_dose_the_pen_does_not_have_is_refused`: `doseMg: 2` → 422 `pen-dose-not-found`.
  - `test_pen_and_dose_come_together`: `penId` sem `doseMg` → 422.
  - `test_one_follow_up_per_day`: a mesma data duas vezes → 409 `follow-up-date-taken`.
  - `test_a_future_date_is_refused_and_a_past_one_is_not`:
    - amanhã (`datetime.now(ZoneInfo('America/Sao_Paulo')).date() + timedelta(days=1)`) → 422
      `follow-up-date-in-future`;
    - `'2025-01-10'` → 201.
  - `test_follow_ups_come_in_date_order`: POST de `2026-11-01` e depois de `2026-10-01` → as datas voltam em ordem
    crescente.
  - `test_editing_the_height_recalculates_the_bmi`: depois de um PUT no paciente com `heightM: 1.70`, o lançamento de
    98 kg volta com `bmi == 33.9`.
  - `test_the_patient_reads_but_does_not_write_follow_ups`: com `log_in_as(patient_user)`, o GET dá 200 e o POST, o
    PUT e o DELETE dão 403.
  - `test_editing_and_deleting_a_follow_up`:
    - um PUT com `penId: null` limpa a caneta;
    - o DELETE dá 204, e a lista fica vazia.
  - `test_deleting_the_patient_takes_the_follow_ups`: depois do delete confirmado, `count(*) from follow_ups` dá 0.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar** o que está em Interfaces.
- [ ] **Step 4: Rodar a suíte inteira:** PASS.
- [ ] **Step 5: Commit:** `Follow-ups: weight and pen per visit, the BMI from the patient's height`.

### Task 6: Convite

**Files:**
- Create: `app/api/invites.py`, `app/schemas/invite.py`, `tests/test_invites.py`
- Modify: `app/domain/clinic/patients.py`, `app/domain/accounts/users.py`, `app/domain/reception.py`,
  `app/api/patients.py`, `app/api/auth.py`, `app/exceptions.py`, `app/core/config.py`, `app/main.py`,
  `.env.example`, `.env.test.example`

**Interfaces:**
- Consumes: `UserEntity.signing_up` e `Authentication.set_credentials` (Tarefa 2).
- Produces:
  - Config: `config.FRONT_URL = os.environ.get('FRONT_URL', 'http://localhost:8099')` e `config.INVITE_DAYS = 7`.
  - Em `PatientEntity`:
    - `create_with_invite(session, token: str) -> Self`: hash desconhecido, ou `invite_expires_at` vencido →
      `InviteNotFound`. A query é `models.Patient.find_by_invite_hash(session, hash)`.
    - `invite() -> dict`: sem e-mail → `PatientEmailMissing`. Gera o token, guarda o hash e a validade e devolve
      `{'link': f'{config.FRONT_URL}/convite/{token}', 'expires_at': ...}`. O hash é
      `hashlib.sha256(token.encode()).hexdigest()`, num `@staticmethod _hash`.
    - `accept(user_id) -> None`: grava `user_id` e `consented_at = now(UTC)` e limpa o hash e a validade.
    - `first_name -> str`: a primeira palavra de `name`.
  - Em `UserEntity`:
    - `change_credentials(session, email, password) -> None`: primeiro `set_credentials` no Kratos, depois o e-mail
      na linha, com save.
    - `delete_with_identity(session) -> None`: apaga a linha, faz commit e apaga a identidade; uma falha do Kratos
      vai para o log como o `_forget_identity` de hoje.
  - Em `reception.User`:
    - `invite_patient(session, patient_id) -> dict`, que é escritor. Recusa com `EmailAlreadyRegistered` se o e-mail
      do paciente já for de outro usuário, isto é, se o usuário com esse e-mail tiver id diferente de
      `patient.user_id`.
    - `get_invite(session, token) -> {'first_name'}`.
    - `accept_invite(session, token, password) -> {'user', 'token', 'expires_at'}`:
      - sem `user_id`: cria um `UserEntity` (`role='patient'`, nome e e-mail do paciente) dentro de
        `signing_up`, e chama `patient.accept` e salva o paciente no mesmo bloco;
      - com `user_id`: chama `change_credentials` com o e-mail atual do paciente e depois `accept`, com commit.
      - Em seguida faz o login (`user.log_in`).
    - `delete_patient` agora também chama `delete_with_identity` do usuário, quando houver.
  - `api/auth.py` ganha a função de borda `set_session_cookie(response, login)`, usada pelo login e pelo aceite.
  - Exceções: `PatientEmailMissing` (422, `patient-email-missing`) e `InviteNotFound` (404, `invite-not-found`, com
    a mensagem `'this link is not valid anymore'`).
  - `schemas.invite.AcceptInviteInput`: `password: str` (`min_length=1`) e `consent: Literal[True]`.
  - Rotas:
    - `POST /patients/{patient_id}/invite` → `{link, expiresAt}`
    - `GET /invites/{token}` → `{firstName}`, e `POST /invites/{token}/accept` → o usuário, com o cookie de sessão.
      As duas são `VisitorDep`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_invites.py`.
  - `test_the_invite_link_goes_to_the_front_and_lasts_7_days`:
    - o `link` começa com `config.FRONT_URL + '/convite/'`;
    - o `expiresAt` cai em 7 dias, com folga de 1 minuto;
    - o `invite_token_hash` no banco é diferente do token.
  - `test_an_invite_needs_an_email`: com o e-mail em `None` → 422 `patient-email-missing`.
  - `test_an_email_of_someone_else_is_refused`: com o e-mail do paciente igual ao do `doctor` → 409
    `email-already-registered`.
  - `test_the_invite_page_shows_only_the_first_name`: o GET devolve exatamente `{'firstName': 'Maria'}`.
  - `test_accepting_creates_the_access_and_logs_in` (Review Focus):
    - o aceite com `{password:'segredo123', consent:true}` dá 200 e grava o cookie;
    - `/users/me` → `role == 'patient'` e `patientId == patient`;
    - `consented_at` fica preenchido e `'maria@example.com' in kratos.identities`;
    - depois do logout, o login com `maria@example.com` e `segredo123` dá 200.
  - `test_a_used_link_is_not_found_again` (Review Focus): o segundo aceite com o mesmo token → 404
    `invite-not-found`.
  - `test_an_expired_or_unknown_link_is_not_found`: com a validade no passado, o GET dá 404; um token qualquer
    também; os dois corpos são iguais.
  - `test_consent_is_required`: `consent:false` e a falta de `consent` → 422.
  - `test_a_short_password_is_refused_and_the_link_still_works`: `'1234567'` → 422 `invalid-password`, e o GET
    seguinte dá 200.
  - `test_a_new_link_changes_the_password_and_the_email`:
    - depois de aceito, o PUT do paciente troca o e-mail para `maria.souza@example.com`;
    - um convite novo é aceito com `'outra-senha-1'`;
    - o login novo funciona e a senha antiga dá 401;
    - `users.email` está atualizado, e o `users.id` é o mesmo.
  - `test_a_new_invite_replaces_the_old_one`: o token do primeiro convite dá 404.
  - `test_deleting_the_patient_deletes_the_user_and_the_identity`: depois do aceite e do delete confirmado, a linha
    em `users` some e `('DELETE', f'/admin/identities/{auth_id}') in kratos.calls`.
  - `test_kratos_down_on_accept_keeps_the_link`: com `kratos.down` o aceite dá 502 `auth-unavailable`; depois,
    `kratos.down = False` e o aceite dá 200.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar** o que está em Interfaces. Se o Step 0 da Tarefa 2 caiu na alternativa (apagar e
  recriar), o `change_credentials` grava também o `auth_id` novo.
- [ ] **Step 4: Rodar a suíte inteira:** PASS.
- [ ] **Step 5: Commit:** `Invites: a one-time link for WhatsApp, consent and password on first access, a new link to change them`.

### Task 7: Registro de acessos

**Files:**
- Create: `app/models/access.py`, `app/domain/accounts/accesses.py`, `app/api/accesses.py`, `tests/test_accesses.py`
- Modify: `app/models/__init__.py`, `app/domain/accounts/__init__.py`, `app/domain/services.py`,
  `app/domain/reception.py`, `app/core/config.py`, `app/main.py`, `tests/conftest.py`

**Interfaces:**
- Produces:
  - `models.Access` (`accesses`):
    - `id`, `user_id` (FK `users.id` `ON DELETE CASCADE`), `action: String(20)` com o check
      `action IN ('login', 'patient-read')`, `patient_id: int | None` (FK `patients.id` `ON DELETE CASCADE`),
      `at: DateTime(tz)` com `server_default now()`.
    - Relacionamentos `user` e `patient`.
    - Query `find_latest(session, limit)`: ordem `at desc, id desc`, com `selectinload` dos dois.
  - `config.ACCESSES_SHOWN = 200`.
  - `accounts.accesses.AccessEntity`:
    - `columns = ('user_id', 'action', 'patient_id')`.
    - Fábrica `create_all_latest(session) -> list[Self]`.
    - `to_dict()` traz `id`, `action`, `at`, `user_name` e `patient_name`, este `None` no login.
  - `AccountsService.get_an_access_factory()`.
  - Em `reception.User`:
    - registra `login` em `log_in` e em `accept_invite`;
    - registra `patient-read` em `get_patient`, com commit;
    - `list_accesses(session)` com `_check_doctor()`.
  - Rota `GET /accesses`. `TABLES` ganha `accesses`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_accesses.py`.
  - `test_a_login_is_recorded`: depois do login real do `doctor` (`POST /auth/login`), `GET /accesses` traz como
    primeira linha `{userName:'Dra. Check', action:'login', patientName:None}` e um `at`.
  - `test_reading_a_patient_is_recorded_with_who_and_whom`: o paciente lê o próprio registro, e aparece uma linha
    `patient-read` com o nome dele em `userName` e em `patientName`.
  - `test_newest_first_and_at_most_200`: com 201 linhas inseridas direto, a resposta tem 200 e a primeira é a mais
    recente.
  - `test_only_the_doctor_sees_the_accesses`: o paciente → 403.
  - `test_deleting_the_patient_deletes_their_accesses`: depois do delete confirmado, nenhuma linha fica com aquele
    `patient_id` ou com o `user_id` dele.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Rodar a suíte inteira:** PASS.
- [ ] **Step 5: Commit:** `Accesses: every login and every patient read, for the doctor to see`.

### Task 8: Migration e documentação

**Files:**
- Modify: `migrations/versions/0001_initial.py` (reescrita), `CLAUDE.MD`, `README.md`

**Interfaces:**
- Consumes: os models das Tarefas 2 a 7.

- [ ] **Step 1: Reescrever a `0001_initial`** com `users`, `patients`, `pens`, `follow_ups` e `accesses`, sem as
  tabelas de lugares: as constraints e índices dos models com os mesmos nomes, e o downgrade na ordem inversa.
- [ ] **Step 2: Recriar o banco local de desenvolvimento.** Ele só tem dados do esqueleto, mas **confirme com o
  usuário antes do `dropdb`**.
  - Comando: `dropdb celeno && createdb celeno && uv run --env-file .env alembic upgrade head`.
  - Esperado: sem erro.
- [ ] **Step 3: Conferir que a migration bate com os models**
  - Comando: `uv run --env-file .env alembic check`.
  - Esperado: `No new upgrade operations detected.`
- [ ] **Step 4: Atualizar o `CLAUDE.MD`.**
  - Seção 1: o propósito, do spec.
  - Seção 3: a árvore com `clinic/` e `accounts/accesses.py`, e o `infrastructure` com o Kratos.
  - Seção 3.1.1: o Kratos, o convite e os papéis.
  - Os exemplos que citam `registry`, `customer` e `worldwide` passam a citar `clinic`, `PatientEntity` e `pens`.
  - Uma linha: sem soft delete.
- [ ] **Step 5: Atualizar o `README.md`:** a fatia de exemplo vira `POST /patients/{id}/follow-ups`, e "O que foi
  deixado de fora" vira o que o spec lista como não objetivo.
- [ ] **Step 6: Rodar a suíte inteira:** PASS. Testar o comando da médica (o Step 6 da Tarefa 2), se ficou para
  agora.
- [ ] **Step 7: Commit:** `Initial migration for the clinic; CLAUDE.MD and README describe it`.

---

## Parte B — celeno-app

Antes de cada verificação manual: API (`uv run --env-file .env uvicorn app.main:app --reload`), Kratos de pé e
`npm run serve`. Login com o `LOCAL_USER` (médica).

### Task 9: Base: cliente HTTP, rotas por papel, moldura e lista de pacientes

**Files:**
- Delete: `src/pages/CustomerPage.vue`, `src/pages/CustomersPage.vue`, `src/pages/UnitPage.vue`,
  `src/components/customer/`
- Create: `src/pages/PatientsPage.vue`
- Modify: `src/api/client.js`, `src/api/client.check.js`, `src/api/index.js`, `src/stores/session.js`,
  `src/router.js`, `src/components/AppShell.vue`, `src/pages/LoginPage.vue`, `src/format.js`,
  `src/format.check.js`, `src/assets/scss/_variables.scss`, `src/assets/scss/style.scss`, `package.json`,
  `.env.sample`

**Interfaces:**
- Produces:
  - `http`:
    - `baseURL: import.meta.env.VITE_API_URL || '/api'` e `withCredentials: true`;
    - `.env.sample` documenta o `VITE_API_URL` de produção (`https://api.<dominio>`).
  - `SENTENCES`:
    - saem os códigos de cliente, unidade, lugar e CEP;
    - entram `not-allowed`, `patient-not-found`, `patient-email-missing`, `invite-not-found`,
      `follow-up-not-found`, `follow-up-date-taken`, `follow-up-date-in-future`, `pen-not-found`, `pen-brand-taken`
      e `pen-dose-not-found`, com frase em português terminada em ponto;
    - `deletion-needs-confirmation` → `'Apagar o paciente apaga todos os dados dele: confirme para seguir.'`;
    - `invalid-password` → `'A senha precisa de 8 caracteres ou mais.'`.
  - `api/index.js`:
    - `users.me()`, `auth.logIn(body)`, `auth.logOut()`
    - `patients.list()`, `patients.get(patientId)`, `patients.create(body)`, `patients.update(patientId, body)`,
      `patients.remove(patientId, confirmed)`, `patients.invite(patientId)`, `patients.followUps(patientId)`,
      `patients.addFollowUp(patientId, body)`
    - `followUps.update(followUpId, body)`, `followUps.remove(followUpId)`
    - `pens.list()`, `pens.create(body)`, `pens.update(penId, body)`, `pens.remove(penId)`
    - `invites.get(token)`, `invites.accept(token, body)`
    - `accesses.list()`
  - `stores/session.js` exporta `homeRoute(me)`: `{ name: 'patients' }` para a médica e
    `{ name: 'patient-detail', params: { patientId: me.patientId } }` para o paciente.
  - `router.js`:
    - Rotas: `login`, `patients` (`/pacientes`) e o redirect de `/` para `homeRoute`. As rotas das próximas tarefas
      entram nelas.
    - `meta.doctor: true` nas rotas da médica.
    - Guard: sem sessão vai para o login; paciente em rota de médica vai para `homeRoute(me)`.
    - Títulos em português.
  - `AppShell`: as seções da médica são Pacientes, Canetas e Acessos. As de Canetas e Acessos ficam fora até as
    Tarefas 11 e 15. O paciente não tem seção, só a marca e o botão de sair. A marca leva a `homeRoute`.
  - `format.js`:
    - saem `formatPhone`, `formatZipCode`, `hasAddress`, `customerPayload`, `unitPayload`, `addressFromCep` e
      `namesLabel`;
    - `matchesFilter(item, typed)` passa a olhar só `item.name`.
  - `_variables.scss`: `$font-size-body: 16px`.
  - `style.scss`: `.btn` e `.in` com `min-height: 44px`, para o alvo de toque do Desenho Universal.
  - `package.json`: a descrição passa a ser "O front do celeno: acompanhamento de pacientes".

- [ ] **Step 0: Criar a branch:** `git switch -c acompanhamento`.
- [ ] **Step 1: Ajustar os checks antes do código.**
  - Em `client.check.js`: os exemplos de `customer-not-found` viram `patient-not-found`
    (`'Paciente não encontrado.'`), e o `ApiError` de exemplo perde o `units`.
  - Em `format.check.js`: saem as asserções das funções removidas, e entra
    `matchesFilter({name:'Maria Souza'}, 'mária')` igual a `true`.
- [ ] **Step 2: Ver falhar:** `npm run check`. Esperado: FAIL na frase de `patient-not-found`.
- [ ] **Step 3: Implementar** o que está em Interfaces e a `PatientsPage`.
  - A lista vem de `patients.list()`, com filtro por nome e o `PageState` como no `CustomersPage` de hoje.
  - Cada linha mostra o nome e "com acesso" quando há `userId`.
  - O botão "+ Novo paciente" só entra na Tarefa 10.
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`. Esperado: tudo sem erro.
- [ ] **Step 5: Verificar à mão:** a médica entra e cai em `/pacientes`, que mostra o estado vazio.
- [ ] **Step 6: Commit:** `Patients list, routes by role and the HTTP client for a separate API origin`.

### Task 10: Cadastro e página do paciente

**Files:**
- Create: `src/pages/PatientPage.vue`, `src/components/patient/PatientForm.vue`, `src/components/patient/PatientRead.vue`
- Modify: `src/format.js`, `src/format.check.js`, `src/router.js`, `src/pages/PatientsPage.vue`

**Interfaces:**
- Produces:
  - `format.js`:
    - `parseDecimal(text) -> number | null`: aceita vírgula ou ponto; vazio ou inválido dá `null`.
    - `formatDecimal(value, digits) -> string`: com `Intl.NumberFormat('pt-BR')` e casas fixas; `null` dá `'—'`.
    - `formatDate('2026-12-23') -> '23/12/2026'`.
    - `patientPayload(form) -> { name, email, heightM, conditions, medications, nutritionist }`: nome com `trim`,
      e-mail vazio vira `null`, altura passa por `parseDecimal`.
  - Rotas: `patient-new` (`/pacientes/novo`), `patient-detail` (`/pacientes/:patientId(\\d+)`) e `patient-edit`
    (`/pacientes/:patientId(\\d+)/editar`). Todas com `meta.mode` (create, read, edit); `patient-new` e
    `patient-edit` com `meta.doctor`.
  - `PatientRead` (props `patient` e `isDoctor`; evento `deleted`):
    - mostra nome, e-mail, altura, doenças e medicações (uma por linha) e "Acompanha com nutricionista: sim/não";
    - para a médica, também: Editar e Apagar. Apagar confirma com `fire`, com `icon: 'warning'`, e chama
      `remove(id, true)`;
    - os lançamentos, o gráfico e o convite entram nas Tarefas 12 e 13, dentro desta página.

- [ ] **Step 1: Escrever os checks que falham** em `format.check.js`.
  - `parseDecimal('94,5') === 94.5` (Review Focus) e `parseDecimal('1.65') === 1.65`.
  - `parseDecimal('') === null` e `parseDecimal('abc') === null`.
  - `formatDecimal(1.65, 2) === '1,65'`, `formatDecimal(36, 1) === '36,0'` e `formatDecimal(null, 1) === '—'`.
  - `formatDate('2026-12-23') === '23/12/2026'`.
  - `deepEqual(patientPayload({name:' Maria ', email:'', heightM:'1,65', conditions:'', medications:'', nutritionist:false}), {name:'Maria', email:null, heightM:1.65, conditions:'', medications:'', nutritionist:false})`.
- [ ] **Step 2: Ver falhar:** `npm run check`.
- [ ] **Step 3: Implementar.**
  - `PatientForm` tem campos com rótulo sempre visível.
  - A altura é um texto com `inputmode="decimal"` e o placeholder `1,65`.
  - Doenças e medicações são `textarea`, com a dica "uma por linha".
  - Nutricionista é um checkbox.
  - O botão "+ Novo paciente" entra na `PatientsPage`.
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão:**
  - cadastrar a Maria com altura `1,65`, editar e ver a leitura;
  - apagar, primeiro cancelando e depois confirmando.
- [ ] **Step 6: Commit:** `Patient form and record page`.

### Task 11: Canetas

**Files:**
- Create: `src/pages/PensPage.vue`
- Modify: `src/format.js`, `src/format.check.js`, `src/router.js`, `src/components/AppShell.vue`

**Interfaces:**
- Produces:
  - `format.js`:
    - `penPayload(form) -> { brand, dosesMg }`: `form.doses` é um texto como `'0,25; 0,5; 1'`, separado por `;`,
      com cada parte passada por `parseDecimal` e os `null` descartados.
    - `formatDoses([0.25, 0.5, 1]) -> '0,25 · 0,5 · 1 mg'`: cada dose sem zero à direita.
  - Rota `pens` (`/canetas`, `meta.doctor`), e a seção "Canetas" no `AppShell`.

- [ ] **Step 1: Escrever os checks que falham.**
  - `deepEqual(penPayload({brand:' Ozempic ', doses:'0,25; 0,5;1;'}), {brand:'Ozempic', dosesMg:[0.25, 0.5, 1]})`.
  - `formatDoses([0.25, 0.5, 1]) === '0,25 · 0,5 · 1 mg'`.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar** a `PensPage`.
  - A lista mostra marca e doses (`formatDoses`), com Editar e Apagar.
  - Apagar confirma com `fire` e diz que os lançamentos antigos guardam a marca e a dose.
  - Um formulário no topo serve para criar e editar, com marca e doses (dica "separe por ponto e vírgula").
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão:** cadastrar Ozempic `0,25; 0,5; 1`; ver o 409 em `ozempic`; editar e apagar.
- [ ] **Step 6: Commit:** `Pens screen`.

### Task 12: Lançamentos e gráfico

**Files:**
- Create: `src/plugins/charts.js`, `src/evolution.js`, `src/evolution.check.js`,
  `src/components/patient/FollowUps.vue`, `src/components/patient/EvolutionChart.vue`
- Modify: `package.json` (dependências e o script `check`), `src/format.js`, `src/format.check.js`,
  `src/components/patient/PatientRead.vue`, `src/pages/PatientPage.vue`, `src/assets/scss/_variables.scss`,
  `src/assets/scss/colors.module.scss`

**Interfaces:**
- Consumes: `formatDecimal`, `formatDate` e `parseDecimal` (Tarefa 10); `pens.list()` e `patients.followUps()`
  (Tarefa 9).
- Produces:
  - Dependências: `npm install apexcharts@^8.10.0 vue3-apexcharts@^1.11.3`.
  - `plugins/charts.js`: cópia de `../no-prumo-app/src/plugins/charts.js` (exporta `Chart`).
  - Cores: `_variables.scss` ganha `$series-weight: $primary-600`, `$series-bmi: $feedback-success` e
    `$series-dose: #8A4B08`; o `colors.module.scss` as exporta como `seriesWeight`, `seriesBmi` e `seriesDose`.
  - `evolution.js`:
    - `chartSeries(followUps) -> [{ name: 'Peso (kg)', data }, { name: 'IMC', data }, { name: 'Dose (mg)', data }]`:
      cada ponto é `{ x: date, y: number | null }`, em ordem de data; a dose é `null` quando não há caneta.
    - `reduction(followUps) -> { weightKg, bmi } | null`: último menos primeiro, por data, com uma casa; com menos de
      2 lançamentos dá `null`.
    - `defaultPen(followUps, pens) -> { penId, doseMg } | null`:
      - pega o último lançamento com caneta e acha a caneta pela marca, sem diferenciar maiúsculas;
      - se a marca sumiu do cadastro, dá `null`;
      - se a dose sumiu, dá `{ penId, doseMg: null }`.
  - `format.js`: `followUpPayload(form) -> { date, weightKg, penId, doseMg }`. O peso passa por `parseDecimal`, e
    sem `penId` vão `penId: null` e `doseMg: null`.
  - `EvolutionChart` (props `followUps` e `animate = true`):
    - três eixos y: peso e IMC à esquerda, dose à direita (`opposite: true`), cada um com título;
    - `stroke.curve: ['straight', 'straight', 'stepline']`;
    - o tooltip da dose mostra `'<dose> mg · <marca>'`;
    - `chart.animations.enabled = animate`.
  - `FollowUps` (props `patient`, `followUps`, `pens` e `isDoctor`; evento `changed`):
    - uma tabela com Data, Peso, IMC e Caneta, mais Editar e Apagar para a médica;
    - o formulário tem data (`type="date"`, padrão hoje), peso (`inputmode="decimal"`), select de marca e select de
      dose daquela marca, e abre com `defaultPen`.
  - `PatientRead`: o resumo com peso e IMC do último lançamento, o `EvolutionChart` e o `FollowUps`.

- [ ] **Step 1: Escrever os checks que falham** em `evolution.check.js`, com dois lançamentos fora de ordem:
  - A = `{date:'2026-11-01', weightKg:94.5, bmi:34.7, penBrand:'Ozempic', penDoseMg:0.5}`;
  - B = `{date:'2026-10-01', weightKg:98, bmi:36.0, penBrand:null, penDoseMg:null}`;
  - as canetas: `[{id:3, brand:'Ozempic', dosesMg:[0.25, 0.5, 1]}]`.
  - Asserções:
    - `chartSeries([A, B])`: as datas dos pontos são `['2026-10-01', '2026-11-01']`, e o `y` da dose é
      `[null, 0.5]`.
    - `reduction([]) === null` e `reduction([A]) === null` (Review Focus).
    - `deepEqual(reduction([A, B]), {weightKg:-3.5, bmi:-1.3})`.
    - `deepEqual(defaultPen([A, B], pens), {penId:3, doseMg:0.5})`.
    - `defaultPen([A, B], []) === null` (Review Focus).
    - `deepEqual(defaultPen([A, B], [{id:3, brand:'OZEMPIC', dosesMg:[1]}]), {penId:3, doseMg:null})`.
  - Em `format.check.js`:
    - `deepEqual(followUpPayload({date:'2026-12-23', weightKg:'94,5', penId:3, doseMg:0.5}), {date:'2026-12-23', weightKg:94.5, penId:3, doseMg:0.5})`;
    - `deepEqual(followUpPayload({date:'2026-12-23', weightKg:'94,5', penId:null, doseMg:0.5}), {date:'2026-12-23', weightKg:94.5, penId:null, doseMg:null})`.
  - O script `check` do `package.json` ganha `&& node src/evolution.check.js`.
- [ ] **Step 2: Ver falhar:** `npm run check`.
- [ ] **Step 3: Implementar** o que está em Interfaces.
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão:**
  - lançar 3 consultas com data passada, uma delas sem caneta;
  - o gráfico mostra as três séries e a dose em degraus;
  - o formulário novo abre com a última caneta.
- [ ] **Step 6: Commit:** `Follow-ups and the evolution chart: weight, BMI and pen dose`.

### Task 13: Convite

**Files:**
- Create: `src/pages/InvitePage.vue`, `src/components/patient/InvitePanel.vue`
- Modify: `src/format.js`, `src/format.check.js`, `src/router.js`, `src/stores/session.js`,
  `src/components/patient/PatientRead.vue`

**Interfaces:**
- Produces:
  - `format.js`:
    - `whatsappLink(link, firstName)` devolve `'https://wa.me/?text=' + encodeURIComponent(`Olá, ${firstName}! Este é o seu link para acompanhar o tratamento no Celeno: ${link}`)`.
    - `formatDateTime(iso) -> 'dd/mm/aaaa hh:mm'` em `America/Sao_Paulo`, pelo `Intl.DateTimeFormat`.
    - `passwordProblem(password, confirmation) -> string`: `'A senha precisa de 8 caracteres ou mais.'`,
      `'As senhas não batem.'` ou `''`.
  - `stores/session.js`: a ação `acceptInvite(token, password)` chama `invites.accept` com
    `{ password, consent: true }` e depois `load()`.
  - Rota pública `invite`: `/convite/:token`.
  - `InvitePanel` (prop `patient`):
    - sem e-mail, o botão "Convidar" fica desabilitado, com a dica "Cadastre o e-mail para convidar";
    - com e-mail, chama `patients.invite` e mostra o link, "vale até <formatDateTime>", "Copiar"
      (`navigator.clipboard.writeText`) e "Enviar pelo WhatsApp" (`<a target="_blank" rel="noopener">`).
  - `InvitePage`:
    - mostra "Olá, <firstName>", o termo de consentimento num `TERM` constante do componente, o checkbox "Li e
      concordo", a senha, a confirmação e o botão "Criar meu acesso";
    - com 404 mostra "Este link não vale mais. Peça um novo à sua médica.".
  - Os tópicos do `TERM`:
    - os dados guardados (nome, e-mail, altura, peso, doenças, medicações, caneta e dose, acompanhamento com
      nutricionista) e para quê: acompanhar o tratamento;
    - quem vê: a médica e o próprio paciente;
    - que os acessos ficam registrados;
    - que ele pode pedir à médica a correção ou a exclusão de tudo.

- [ ] **Step 1: Escrever os checks que falham.**
  - `whatsappLink('https://x/convite/abc', 'Maria')` é igual à string de Interfaces.
  - `formatDateTime('2026-12-23T13:05:00Z') === '23/12/2026 10:05'`.
  - `passwordProblem('1234567', '1234567') === 'A senha precisa de 8 caracteres ou mais.'`.
  - `passwordProblem('segredo123', 'segredo124') === 'As senhas não batem.'`.
  - `passwordProblem('segredo123', 'segredo123') === ''`.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão**, com a Maria cadastrada com e-mail:
  - Convidar e abrir o link numa janela anônima.
  - Aceitar, e a paciente cai na própria página sem botões de edição.
  - `/pacientes` leva a paciente de volta para a página dela.
  - Abrir o mesmo link de novo mostra a frase do link vencido.
- [ ] **Step 6: Commit:** `Invite: link with copy and WhatsApp for the doctor, consent and password for the patient`.

### Task 14: Relatório de evolução

**Files:**
- Create: `src/pages/ReportPage.vue`
- Modify: `src/evolution.js`, `src/evolution.check.js`, `src/router.js`, `src/components/AppShell.vue`,
  `src/components/patient/PatientRead.vue`, `src/assets/scss/style.scss`

**Interfaces:**
- Consumes: `EvolutionChart` (`animate=false`), `reduction`, `formatDecimal` e `formatDate`.
- Produces:
  - `evolution.js`: `period(followUps) -> { from, to } | null`, a primeira e a última data; sem lançamento, `null`.
  - Rota `patient-report` (`/pacientes/:patientId(\\d+)/relatorio`), para os dois papéis.
  - `ReportPage`:
    - cabeçalho com `UNIT_NAME = 'Unidade de Saúde e Atenção de Saltinho'` (constante do componente), "Médica:
      <doctorName>", o paciente e o período;
    - os dados do cadastro;
    - a redução de peso e IMC no período, com "—" quando `reduction` dá `null`;
    - o gráfico e a tabela de lançamentos;
    - o botão "Imprimir ou salvar PDF" chama `window.print()`.
  - `style.scss`:
    - `@media print { .no-print { display: none !important; } }`;
    - `@page { size: A4 portrait; margin: 15mm; }`;
    - o cabeçalho do `AppShell` e os botões do relatório ganham `no-print`.
  - `PatientRead` ganha o link "Relatório".

- [ ] **Step 1: Escrever os checks que falham:** `period([]) === null` e
  `deepEqual(period([A, B]), {from:'2026-10-01', to:'2026-11-01'})`, com o A e o B da Tarefa 12.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão:**
  - na visualização de impressão do navegador cabe em A4, sem o cabeçalho do app e sem botões;
  - o gráfico aparece completo;
  - o mesmo vale para a paciente logada.
- [ ] **Step 6: Commit:** `Evolution report, printable or saved as PDF from the browser`.

### Task 15: Acessos

**Files:**
- Create: `src/pages/AccessesPage.vue`
- Modify: `src/format.js`, `src/format.check.js`, `src/router.js`, `src/components/AppShell.vue`

**Interfaces:**
- Consumes: `formatDateTime` (Tarefa 13).
- Produces:
  - `format.js`: `accessLabel(access)` devolve `'Entrou no sistema'` no `login` e
    `` `Abriu os dados de ${access.patientName}` `` no `patient-read`.
  - Rota `accesses` (`/acessos`, `meta.doctor`), e a seção "Acessos" no `AppShell`.
  - `AccessesPage`: uma tabela com Data e hora, Pessoa e O que fez. A frase do topo diz "Os 200 acessos mais
    recentes".

- [ ] **Step 1: Escrever os checks que falham.**
  - `accessLabel({action:'login'}) === 'Entrou no sistema'`.
  - `accessLabel({action:'patient-read', patientName:'Maria Souza'}) === 'Abriu os dados de Maria Souza'`.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build`.
- [ ] **Step 5: Verificar à mão:** os logins da médica e da Maria e as leituras da ficha aparecem, a mais recente
  primeiro.
- [ ] **Step 6: Commit:** `Accesses screen`.

### Task 16: Passeio de ponta a ponta

**Files:** nenhum, a não ser que o passeio ache um defeito. Nesse caso, o defeito volta à tarefa dona dele, com o
teste que o pega.

- [ ] **Step 1: Subir tudo do zero.**
  - Banco migrado (Tarefa 8), Kratos, API (`ENVIRONMENT=local`, com o `LOCAL_USER` da médica) e front.
  - Esperado: o login da médica funciona.
- [ ] **Step 2: Fazer o fluxo da médica.**
  - Cadastrar a caneta Ozempic com `0,25; 0,5; 1`.
  - Cadastrar a Maria (`1,65`, Hipertensão, nutricionista sim).
  - Lançar 3 consultas: `01/10/2026` 98,0 sem caneta; `01/11/2026` 96,2 com 0,25; `01/12/2026` 94,5 com 0,5.
  - Esperado:
    - o IMC sai 36,0, 35,3 e 34,7;
    - o gráfico mostra a dose subindo em degraus;
    - o relatório mostra a redução −3,5 kg e −1,3 de IMC.
- [ ] **Step 3: Fazer o fluxo da paciente.**
  - A médica convida a Maria e copia o link.
  - Numa janela anônima, aceitar o termo e criar a senha.
  - Esperado:
    - a paciente vê o gráfico e o relatório e não vê botões de edição;
    - `/canetas` e `/acessos` a levam de volta para a página dela;
    - no celular (ou no DevTools a 360 px), a página dela se lê sem rolagem horizontal e o gráfico cabe.
- [ ] **Step 4: Conferir os acessos.** Esperado: a médica vê os logins das duas e as leituras da ficha.
- [ ] **Step 5: Apagar a Maria com confirmação.**
  - Esperado: a sessão da paciente cai (o próximo request dá 401) e a lista fica vazia.
- [ ] **Step 6: Registrar** o resultado de cada passo na entrega: o que passou, o que não passou e o que não foi
  testado.

---

## Parte C — Pôr no ar (só quando o domínio existir)

### Task 17: Deploy no i3 e no Cloudflare

Não começar antes de o usuário comprar o domínio e ter o i3 pronto com nobreak.

**Files:**
- Create no celeno-api:
  - `deploy/celeno-kratos.service`, `deploy/celeno-api.service`
  - `deploy/celeno-backup.service`, `deploy/celeno-backup.timer`, `deploy/backup.sh`
  - `deploy/cloudflared.yml.example`
- Modify: `README.md` (seção "Pôr no ar").

**Interfaces:**
- Produces:
  - Unidades systemd com `Restart=always` e `WantedBy=multi-user.target`.
    - API: `uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-server-header`, com
      `EnvironmentFile=/etc/celeno/api.env`. Nesse arquivo: `ENVIRONMENT=prod`, `SHOW_DOCS=false`,
      `SESSION_COOKIE_SECURE=true`, `CORS_ORIGINS=https://celeno.<dominio>` e `FRONT_URL=https://celeno.<dominio>`.
    - Kratos: `serve -c kratos/kratos.yml`, sem `--dev`.
  - `backup.sh`:
    - `pg_dump -Fc` do `celeno` e do `celeno_kratos`;
    - `age -r <chave pública>` para cifrar;
    - `rclone copy` para `r2:celeno-backups/<data>/`;
    - apaga as pastas do remoto além das 30 mais novas;
    - `set -euo pipefail`.
  - O `celeno-backup.timer` roda `OnCalendar=*-*-* 03:00`, com `Persistent=true`.
  - `cloudflared.yml.example`: a regra `api.<dominio>` → `http://127.0.0.1:8000`, e o catch-all `http_status:404`.

- [ ] **Step 1: Escrever os arquivos.** Verificar com `systemd-analyze verify deploy/*.service deploy/*.timer` e
  `bash -n deploy/backup.sh`. Esperado: sem erro.
- [ ] **Step 2: Escrever a seção "Pôr no ar" do README**, com os passos:
  - instalar Postgres, Kratos, uv, cloudflared, age e rclone;
  - migrar os dois bancos e criar a médica pelo comando;
  - BIOS em "ligar ao voltar a energia";
  - Cloudflare Pages: projeto pelo GitHub do celeno-app, `npm run build`, pasta `dist`, `VITE_API_URL`, domínio
    próprio e nunca o `*.pages.dev`;
  - o túnel;
  - a regra de rate limiting em `/auth/login`, se o plano grátis permitir;
  - o teste de restauração.
- [ ] **Step 3: Testar a restauração** em local.
  - Comandos: `deploy/backup.sh`, depois `createdb celeno_restore && age -d ... | pg_restore -d celeno_restore`, e
    contar os pacientes.
  - Esperado: a mesma contagem do banco de origem.
- [ ] **Step 4: Commit:** `Deploy on the i3: systemd units, encrypted daily backup to R2 and the tunnel`.
