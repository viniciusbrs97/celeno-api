# O admin e os médicos — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** um perfil admin, criado pelo comando no servidor, cadastra os médicos por link de convite, e o sistema fica
pronto para vários médicos.

**Architecture:**
- **Banco:** `users` aceita o papel `admin`, o `auth_id` nulo (médico convidado que ainda não aceitou) e as colunas do
  convite.
- **API:** rotas `/doctors`, só do admin, e `/doctor-invites/{token}`, públicas. O convite do médico mora no
  `UserEntity`, no contexto `accounts`.
- **Acessos:** `Access.find_latest` recebe o médico e filtra no SQL.
- **Front:** a página Médicos do admin. A página do convite atende os dois convites, escolhendo pelo `meta.invite` da
  rota.

**Tech Stack:**
- API: FastAPI, SQLAlchemy 2 async, Alembic.
- Front: Vue 3 Options API, Pinia, SweetAlert2.

**Spec:** `docs/superpowers/specs/2026-12-25-admin-e-medicos-design.md`. Os designs anteriores seguem valendo no que
este não muda.

## Global Constraints

- **Branch e commits:** branch `admin` nos dois repositórios, saída da `main`. Um commit por tarefa, terminado em
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Convenções:** as dos CLAUDE.MD/CLAUDE.md de cada repositório.
  - Na API, as camadas `api → reception → services → entidades → models`, e os erros `BusinessError` com `error_code`
    kebab-case e único. `tests/test_architecture.py` vigia as camadas: o contexto `accounts` não cita `models.Patient`
    (quem cruza com pacientes é o model ou o `reception`, pelas factories).
  - No front, Options API, lógica pura em `src/*.js` com `*.check.js`, e cor, fonte e breakpoint só de
    `_variables.scss`.
- **Papéis:** `admin`, `doctor` e `patient`.
- **Convite do médico:** link `{FRONT_URL}/convite-medico/{token}`, `INVITE_DAYS` (7) dias, só o hash SHA-256 do token
  guardado, um link novo substitui o anterior.
- **Textos fixos do spec:**
  - dica do nome: "Como vai aparecer no sistema, com Dr. ou Dra.: Dra. Fabíola Souza";
  - WhatsApp: "Olá, Dra. Fabíola! Este é o seu link para entrar no Celeno: <link>";
  - situação: "Convite pendente", "Convite vencido", "Ativo";
  - confirmação: "O link novo troca a senha de Dra. Fabíola. Seguir?";
  - página do convite: "Olá, Dra. Fabíola", "Crie sua senha para entrar no Celeno." e o botão "Criar meu acesso";
  - painel: "Copiar", "Mandar pelo WhatsApp", "Vale até dd/mm/aaaa hh:mm";
  - formulário "Cadastrar médico", com Nome e E-mail; ações "Novo link" e "Remover";
  - linha da marca do admin: "Medicina de Família".
- **Textos meus (não estão no spec):**
  - `doctor-not-found`: "Esse médico não está mais na lista.";
  - `doctor-has-patients`: "Esse médico tem N pacientes: não dá para remover." (no singular, "tem 1 paciente");
  - link de médico inválido: "Este link não vale mais. Peça um novo a quem cadastrou você.".
- **Migração:** a tarefa que muda o banco termina com estas verificações:
  - o banco de teste `celeno_test` é refeito pelas migrações: `DROP SCHEMA public CASCADE; CREATE SCHEMA public` só
    nele, depois `alembic upgrade head` → `downgrade -1` → `upgrade head`;
  - `alembic check`: sem diferença;
  - o banco local `celeno` sobe para o `head`, e a API local é reiniciada.
- **Testes:**
  - API: `uv run --env-file .env.test pytest -q`. Antes, o Kratos do Celeno (porta 4443) precisa estar no ar, ou o
    teste de integração é pulado.
  - Front: `npm run check && npm run lint && npm run build`.
  - No navegador: scripts Playwright no scratchpad da sessão. Os da rodada anterior se perderam com o reboot: a Tarefa
    5 escreve um novo, com o `playwright-core` instalado no scratchpad e o `/usr/bin/google-chrome`.

## Review Focus

- **E-mail com maiúsculas e espaços no cadastro do médico** (`' Ana@Example.com '`): grava `ana@example.com`, e o
  e-mail de qualquer usuário, com outra caixa, é recusado com 409. Teste na Tarefa 2
  (`test_registering_a_doctor_trims_the_email_and_refuses_a_taken_one`).
- **Médico pendente tentando entrar:** 401 `invalid-credentials`, nunca 500 por causa do `auth_id` nulo. Teste na Tarefa 2
  (`test_a_pending_doctor_cannot_log_in`).
- **Remover um médico pendente** não chama o Kratos com identidade nula. Teste na Tarefa 2
  (`test_removing_a_pending_doctor_needs_no_identity`).
- **O admin apontando um id que não é de médico** (um admin, um paciente, um id inventado): 404 `doctor-not-found` em
  "Novo link" e em "Remover". Assim o admin não troca a senha de um paciente nem apaga outro admin. Teste na Tarefa 2
  (`test_an_id_that_is_not_a_doctor_is_not_found`).
- **Link novo depois de outro:** o link anterior deixa de valer. Teste na Tarefa 2
  (`test_a_new_doctor_link_replaces_the_old_one`).

---

### Task 1: O perfil admin

**Files:**
- Create: `migrations/versions/0005_admin.py`
- Modify:
  - `app/models/user.py`
  - `app/domain/reception.py`
  - `app/cli.py`
  - `README.md`
- Test:
  - `tests/test_accounts.py`
  - `tests/test_admin.py` (novo)
  - `tests/conftest.py`

**Interfaces:**
- Produces:
  - `models.User`:
    - `role` aceita `'admin'`, com a check `ck_users_role` = `role IN ('admin', 'doctor', 'patient')`;
    - `auth_id: Mapped[uuid.UUID | None]`, que continua único;
    - `invite_token_hash: Mapped[str | None]` (`String(64)`, único);
    - `invite_expires_at: Mapped[datetime | None]` (`DateTime(timezone=True)`).
  - `reception.User.create_admin(session, name, email, password) -> dict`, no lugar do `create_doctor`.
  - O fixture `admin` em `tests/conftest.py`: um `models.User` com papel `admin`, e-mail `admin@example.com`, nome
    `Admin`, com identidade no `FakeKratos`.
  - `python -m app.cli create-admin --name NOME --email EMAIL`, que pede a senha duas vezes.

- [ ] **Step 1: Escrever os testes que falham.**

  Em `tests/test_accounts.py`, trocar `test_create_doctor_makes_a_doctor_with_an_identity` por:

  ```python
  async def test_create_admin_makes_an_admin_with_an_identity(session, kratos):
      admin = await reception.User.create().create_admin(session, 'Vinicius', 'Vini@Example.com', 'segredo123')
      assert admin['role'] == 'admin' and admin['email'] == 'vini@example.com'
      assert (await models.User.find_by_email(session, 'vini@example.com')).role == 'admin'
      assert 'vini@example.com' in kratos.identities
  ```

  Em `tests/test_admin.py`:

  ```python
  async def test_the_admin_logs_in_and_sees_their_profile(log_in_as, admin):
      me = (await log_in_as(admin).get('/users/me')).json()
      assert me['role'] == 'admin' and me['name'] == 'Admin'

  @pytest.mark.parametrize('path', ['/patients', '/medications', '/diseases', '/accesses'])
  async def test_the_admin_sees_nothing_clinical(log_in_as, admin, path):
      answer = await log_in_as(admin).get(path)
      assert answer.status_code == 403 and answer.json()['errorCode'] == 'not-allowed'

  async def test_the_admin_cannot_read_a_patient(log_in_as, admin, patient):
      assert (await log_in_as(admin).get(f'/patients/{patient}')).status_code == 403
  ```

- [ ] **Step 2: Rodar e ver falhar.**

  Run: `uv run --env-file .env.test pytest -q tests/test_accounts.py tests/test_admin.py`
  Expected: FAIL. O `create_admin` não existe, e o fixture `admin` viola a `ck_users_role`.

- [ ] **Step 3: Implementar.**
  - **Model:** as colunas e a check acima. Atualizar o comentário do `role`.
  - **Migração 0005:**
    - `upgrade`: troca a check, deixa o `auth_id` aceitar nulo e cria as duas colunas. O índice único do hash segue o
      mesmo nome que o `create_all` daria, para o `alembic check` não acusar diferença.
    - `downgrade`: apaga os usuários com `role = 'admin'` ou `auth_id IS NULL`, que antes não podiam existir, e
      desfaz o resto.
  - **Reception:** `create_admin` substitui o `create_doctor`, com o mesmo corpo e `role: 'admin'`. A docstring do
    `role` passa a citar os três papéis.
  - **CLI:** `create-admin` no lugar de `create-doctor`, com a docstring do módulo e as mensagens.
  - **README:** o passo de instalação vira `uv run --env-file .env python -m app.cli create-admin --name "..." --email
    ...`, seguido da frase "o admin cadastra os médicos pela tela, na aba Médicos". As linhas que falam do
    `create-doctor` (por volta das 42 e 103) mudam junto.
- [ ] **Step 4: Rodar a suíte inteira.**

  Run: `uv run --env-file .env.test pytest -q`
  Expected: PASS, todos.
- [ ] **Step 5: Verificar a migração** como manda o Global Constraints.

  Expected: upgrade → downgrade → upgrade sem erro, `alembic check` limpo, `celeno` no `0005`.
- [ ] **Step 6: Commit:** `Admin: a third profile, created by the command, that sees nothing clinical`.

### Task 2: Os médicos do admin e o convite do médico

**Files:**
- Create:
  - `app/api/doctors.py`
  - `app/api/doctor_invites.py`
  - `app/schemas/doctor.py`
  - `tests/test_doctors.py`
- Modify:
  - `app/models/user.py`
  - `app/domain/accounts/users.py`
  - `app/domain/reception.py`
  - `app/exceptions.py`
  - `app/main.py`

**Interfaces:**
- Consumes: o Task 1 (as colunas e o fixture `admin`).
- Produces (HTTP):
  - `GET /doctors` → `[{id, name, email, status, inviteExpiresAt}]`, em ordem de `lower(name)` e depois `id`.
    `status` é `'pending'`, `'expired'` ou `'active'`; `inviteExpiresAt` é `null` quando ativo.
  - `POST /doctors {name, email}` → `201 {doctor: {...como acima}, link, expiresAt}`.
  - `POST /doctors/{id}/invite` → `200 {link, expiresAt}`.
  - `DELETE /doctors/{id}` → `204`. Com pacientes, `409 doctor-has-patients` e `patients: N` no corpo, como o
    `in-use`.
  - `404 doctor-not-found` para um id que não é de médico. As quatro rotas acima são só do admin; outro perfil recebe
    `403 not-allowed`.
  - `GET /doctor-invites/{token}` → `{shortName}` (por exemplo `"Dra. Ana"`).
  - `POST /doctor-invites/{token} {password}` → o perfil, com o cookie de sessão.
  - Link desconhecido, usado ou vencido: `404 invite-not-found`.
- Produces (domínio):
  - em `models.User`: `find_by_invite_hash(session, hash)` e `find_doctors(session)`;
  - em `UserEntity`:
    - `create_doctor_with_id(session, id)`, que levanta `DoctorNotFound`;
    - `create_all_doctors(session)`;
    - `create_with_invite(session, token)`, que levanta `InviteNotFound`, aceita só papel `doctor` e o link dentro da
      validade;
    - `invite() -> {'link', 'expires_at'}`;
    - `accept_invite(session, password)`, que faz o commit: o médico pendente ganha a identidade; o ativo troca a
      senha, o que encerra as sessões. Nos dois casos o convite é apagado;
    - as propriedades `status` e `short_name`, e `to_doctor_dict()`;
    - `delete_with_identity`, que pula o provedor quando o `auth_id` é nulo.
  - em `reception.User`: `list_doctors`, `register_doctor`, `invite_doctor`, `delete_doctor`, `get_doctor_invite` e
    `accept_doctor_invite`. As quatro primeiras chamam `_check_admin()`. O `delete_doctor` conta os pacientes por
    `factories.patient.create_all_of_doctor`. O `accept_doctor_invite` termina em `self.log_in`, que grava o login.
  - `DoctorNotFound` (404) e `DoctorHasPatients` (409, `details = {'patients': n}`).
  - `short_name`: `"Dra. Ana Souza"` vira `"Dra. Ana"`, e `"Ana Souza"` vira `"Ana"`. O tratamento é
    `^dra?\.?$`, sem diferença de caixa: a mesma regra do `shortName` do front.

- [ ] **Step 1: Escrever os testes que falham**, em `tests/test_doctors.py`.

  Helpers do arquivo:
  - `ANA = {'name': 'Dra. Ana Souza', 'email': 'ana@example.com'}`;
  - `register(api, **changes)` faz o `POST /doctors` e devolve o JSON;
  - `token_of(link)` devolve `link.rsplit('/', 1)[-1]`;
  - `accept(api, token, password='segredo123')` limpa os cookies e faz o `POST /doctor-invites/{token}`.

  Testes, com o admin logado por `log_in_as(admin)` salvo dito outro:
  - `test_registering_a_doctor_gives_a_link_for_7_days`:
    - 201;
    - `link` começa com `f'{config.FRONT_URL}/convite-medico/'`;
    - `expiresAt` cai entre 7 dias menos 1 minuto e 7 dias a partir de agora;
    - `doctor` é igual a `{'id': ..., 'name': 'Dra. Ana Souza', 'email': 'ana@example.com', 'status': 'pending',
      'inviteExpiresAt': expiresAt}`;
    - no banco, `invite_token_hash` é diferente do token.
  - `test_registering_a_doctor_trims_the_email_and_refuses_a_taken_one`:
    - `' Ana@Example.com '` grava `ana@example.com`;
    - repetir com `'ANA@example.com'` dá 409 `email-already-registered`;
    - `'admin@example.com'` também dá 409.
  - `test_the_list_shows_pending_expired_and_active`:
    - três médicos: "Bia Lima" pendente; "Caio Reis" com `invite_expires_at` mudado no banco para o passado; o fixture
      `doctor` ("Dra. Check"), que é ativo;
    - a lista, em ordem de nome, tem `status` `['pending', 'expired', 'active']`;
    - nem o admin nem pacientes aparecem.
  - `test_accepting_creates_the_access_and_logs_in`:
    - `GET /doctor-invites/{token}` dá `{'shortName': 'Dra. Ana'}`;
    - o accept dá 200, com o cookie;
    - `GET /users/me` dá `role == 'doctor'`;
    - `ana@example.com` está em `kratos.identities`;
    - a lista do admin mostra `active`, com `inviteExpiresAt` nulo;
    - o mesmo token de novo dá 404 `invite-not-found`.
  - `test_a_pending_doctor_cannot_log_in`: `POST /auth/login` de `ana@example.com` antes do aceite dá 401
    `invalid-credentials`.
  - `test_a_new_doctor_link_replaces_the_old_one`: o primeiro token dá 404; o segundo, 200.
  - `test_a_new_link_for_an_active_doctor_changes_the_password_and_ends_the_sessions`:
    - o fixture `doctor` tem uma sessão aberta;
    - o admin gera o link, e o médico aceita com `'senha-nova-1'`;
    - a sessão antiga dá 401 em `/users/me`;
    - o login com `'senha-nova-1'` dá 200, e com `conftest.DOCTOR_PASSWORD` dá 401.
  - `test_a_short_password_is_refused_and_the_link_still_works`:
    - com `'curta'`, dá 422 `invalid-password`;
    - em seguida, com `'segredo123'`, dá 200.
  - `test_kratos_down_on_accept_keeps_the_link`: o mesmo padrão do teste homônimo em `tests/test_invites.py`. Depois, o
    médico continua `pending` e o token ainda vale.
  - `test_removing_a_doctor_without_patients`:
    - o fixture `other_doctor` (ativo) dá 204;
    - a identidade some do `kratos.identities`;
    - o médico some da lista.
  - `test_removing_a_pending_doctor_needs_no_identity`: dá 204, sem erro, e o e-mail fica livre para cadastrar de novo.
  - `test_a_doctor_with_patients_cannot_be_removed`: o fixture `doctor` com o fixture `patient` dá 409
    `doctor-has-patients`, com `patients == 1`.
  - `test_an_id_that_is_not_a_doctor_is_not_found`:
    - para o id do admin, o id de `patient_user` e um `uuid4()`, o `POST /doctors/{id}/invite` e o `DELETE` dão os dois
      404 `doctor-not-found`.
  - `test_only_the_admin_manages_doctors`: com `log_in_as(doctor)` e `log_in_as(patient_user)`, `GET /doctors` dá 403
    `not-allowed`.
  - `test_an_unknown_or_expired_doctor_link_is_not_found`: um token inventado, e um válido cujo `invite_expires_at` foi
    para o passado, dão 404 no GET e no POST.

- [ ] **Step 2: Rodar e ver falhar.**

  Run: `uv run --env-file .env.test pytest -q tests/test_doctors.py`
  Expected: FAIL com 404 nas rotas, que ainda não existem.

- [ ] **Step 3: Implementar.**
  - **Schemas:** `DoctorInput` (`name` de 1 a 255 caracteres com `\S`; `email` com `base.EMAIL` e no máximo 255) e
    `AcceptDoctorInviteInput` (`password`, `min_length=1`; quem decide o tamanho é a política do provedor, como no
    convite do paciente).
  - **Rotas:** registrar os dois routers no `main.py`, em ordem alfabética.
  - **Entidade:**
    - o hash do token é um `_hash` estático próprio do `UserEntity`, igual ao do `PatientEntity`;
    - o médico pendente nasce pelo `factories.user.create(session, {'name', 'email', 'role': 'doctor'})`, seguido de
      `invite()` e `save`;
    - o e-mail tomado vira `EmailAlreadyRegistered` antes do `save`, conferido como no `_check`.
- [ ] **Step 4: Rodar a suíte inteira.**

  Run: `uv run --env-file .env.test pytest -q`
  Expected: PASS, todos, com `test_exceptions` aceitando os dois erros novos.
- [ ] **Step 5: Commit:** `Doctors: the admin registers them by invite link, and a new link resets a password`.

### Task 3: Acessos de cada médico

**Files:**
- Modify:
  - `app/models/access.py`
  - `app/domain/accounts/accesses.py`
  - `app/domain/reception.py`
- Test: `tests/test_accesses.py`

**Interfaces:**
- Produces:
  - `models.Access.find_latest(session, limit, doctor_id)`: as linhas em que ao menos uma destas vale:
    - `user_id == doctor_id`;
    - `user_id` está entre os `Patient.user_id` do médico;
    - `patient_id` está entre os `Patient.id` do médico.

    A ordem e o limite não mudam.
  - `AccessEntity.create_all_latest(session, doctor_id)`.
  - `reception.list_accesses` passa o `self.id`.

- [ ] **Step 1: Escrever o teste que falha.**

  ```python
  async def test_a_doctor_sees_only_what_concerns_them(log_in_as, session, doctor, other_doctor, patient,
                                                       patient_user):
      session.add(models.Patient(doctor_id=other_doctor.id, name='João Lima', height_m=Decimal('1.80')))
      await session.commit()
      session.add_all([models.Access(user_id=other_doctor.id, action='login'),
                       models.Access(user_id=doctor.id, action='login'),
                       models.Access(user_id=patient_user.id, action='login'),
                       models.Access(user_id=patient_user.id, action='patient-read', patient_id=patient)])
      await session.commit()
      mine = (await log_in_as(doctor).get('/accesses')).json()
      assert sorted((found['userName'], found['action']) for found in mine) == \
          [('Dra. Check', 'login'), ('Maria Souza', 'login'), ('Maria Souza', 'patient-read')]
      theirs = (await log_in_as(other_doctor).get('/accesses')).json()
      assert [(found['userName'], found['action']) for found in theirs] == [('Dra. Outra', 'login')]
  ```

  O arquivo passa a importar `Decimal`. Os testes que já existem em `tests/test_accesses.py` continuam valendo sem
  mudança.

- [ ] **Step 2: Rodar e ver falhar.**

  Run: `uv run --env-file .env.test pytest -q tests/test_accesses.py`
  Expected: FAIL, porque `theirs` traz as linhas da Dra. Check.

- [ ] **Step 3: Implementar** o filtro no model, com duas subconsultas sobre `patients`.
- [ ] **Step 4: Rodar a suíte inteira.**

  Run: `uv run --env-file .env.test pytest -q`
  Expected: PASS, todos.
- [ ] **Step 5: Commit:** `Accesses: each doctor sees only their own and their patients'`.

### Task 4: A página Médicos (front)

**Files:**
- Create: `src/pages/DoctorsPage.vue`
- Modify:
  - `src/format.js`, `src/format.check.js`
  - `src/api/index.js`, `src/api/client.js`, `src/api/client.check.js`
  - `src/stores/session.js`
  - `src/router.js`
  - `src/components/AppShell.vue`
  - `src/pages/ProfilePage.vue`

**Interfaces:**
- Consumes: as rotas HTTP do Task 2.
- Produces:
  - em `format.js`:
    - `shortName(name)`, que passa a ser exportado;
    - `brandLine({role: 'admin'})` → `'Medicina de Família'`;
    - `doctorWhatsappLink(link, name)`, com a mensagem do spec e `shortName(name)` no lugar de "Dra. Fabíola";
    - `doctorStatusLabel(status)`: `'pending'` vira `'Convite pendente'`, `'expired'` vira `'Convite vencido'` e
      `'active'` vira `'Ativo'`;
    - `doctorPayload(form)` → `{name, email}` aparados.
  - em `api/index.js`: `doctors = {list, create, invite, remove}` e `doctorInvites = {get, accept}`, com as docstrings
    no padrão do arquivo.
  - em `client.js`, `SENTENCES` ganha `'doctor-not-found'` e `'doctor-has-patients'`, esta como função dos dados, com
    os textos do Global Constraints.
  - `homeRoute(admin)` → `{ name: 'doctors' }`.
  - a rota `/medicos`, de nome `doctors`, com `meta: { title: 'Médicos', admin: true }`.
  - o guard:
    - o admin só entra em rotas `meta.admin` e na de perfil; qualquer outra o leva para `homeRoute`;
    - quem não é admin numa rota `meta.admin` também vai para `homeRoute`;
    - as regras de hoje continuam valendo.
  - `AppShell`: para o admin, a única seção é `{ label: 'Médicos', to: { name: 'doctors' }, root: '/medicos' }`.
  - `ProfilePage`: o nome é editável para quem não é paciente. A dica do "Dra." só aparece para o médico.

- [ ] **Step 1: Escrever os checks que falham.**

  Em `format.check.js`:

  ```js
  assert.equal(brandLine({ role: 'admin', name: 'Vinicius' }), 'Medicina de Família');
  assert.equal(shortName('Dra. Fabíola Souza'), 'Dra. Fabíola');
  assert.equal(decodeURIComponent(doctorWhatsappLink('https://x/convite-medico/abc', 'Dra. Fabíola Souza')
    .split('text=')[1]), 'Olá, Dra. Fabíola! Este é o seu link para entrar no Celeno: https://x/convite-medico/abc');
  assert.deepEqual(['pending', 'expired', 'active'].map(doctorStatusLabel),
    ['Convite pendente', 'Convite vencido', 'Ativo']);
  assert.deepEqual(doctorPayload({ name: ' Dra. Ana ', email: ' ana@example.com ' }),
    { name: 'Dra. Ana', email: 'ana@example.com' });
  ```

  Em `client.check.js`:
  - a resposta 409 `doctor-has-patients` com `{ patients: 2 }` vira "Esse médico tem 2 pacientes: não dá para
    remover.";
  - com `{ patients: 1 }`, vira "Esse médico tem 1 paciente: não dá para remover.".

- [ ] **Step 2: Rodar e ver falhar.**

  Run: `npm run check`
  Expected: FAIL, porque as funções não existem.
- [ ] **Step 3: Implementar.**
  - **Lógica pura:** as funções do Interfaces.
  - **Página Médicos:** o formulário "Cadastrar médico", o painel do link e a tabela (`class="table cards"`, como as
    outras listas).
    - O painel segue o `InvitePanel.vue`: o campo do link só de leitura, "Copiar", "Mandar pelo WhatsApp" e "Vale até
      …".
    - "Novo link" de um médico ativo pede a confirmação do spec pelo SweetAlert2, como as outras confirmações do
      projeto.
    - "Remover" pede confirmação, e a recusa aparece com o texto do `SENTENCES`.
    - Lista vazia: "Nenhum médico cadastrado ainda.".
  - **Plumbing:** rotas, guard, `AppShell`, `homeRoute` e `ProfilePage`.
- [ ] **Step 4: Rodar.**

  Run: `npm run check && npm run lint && npm run build`
  Expected: exit 0.
- [ ] **Step 5: Commit:** `Doctors page: the admin registers doctors and hands them the link`.

### Task 5: O convite do médico (front) e o caminho inteiro no navegador

**Files:**
- Modify:
  - `src/pages/InvitePage.vue`
  - `src/stores/session.js`
  - `src/router.js`
- Test: `/tmp/claude-1000/s/093919821387/scratchpad/e2e/doctors.mjs` (novo)

**Interfaces:**
- Consumes: `doctorInvites` (Task 4) e as rotas do Task 2.
- Produces:
  - a rota `/convite-medico/:token`, de nome `doctor-invite`, com
    `meta: { title: 'Convite', public: true, invite: 'doctor' }`; a do paciente ganha `invite: 'patient'`;
  - `session.acceptDoctorInvite(token, password)`;
  - `InvitePage`, conforme `meta.invite`:
    - no do médico, "Olá, {shortName}", "Crie sua senha para entrar no Celeno.", sem o termo e sem o "Li e concordo";
    - o 404 dele mostra o texto de link de médico inválido do Global Constraints;
    - o do paciente fica como está.

- [ ] **Step 1: Preparar o ambiente local.**
  - O banco `celeno` já está no `0005` (Task 1), e a API local foi reiniciada com o código da Task 3.
  - Criar o admin local `admin@example.com` / `segredo123`, nome `Admin`, por um `python -c` que chama
    `reception.User.create().create_admin`. O comando interativo não serve aqui, porque pede a senha no terminal.
  - Instalar o `playwright-core` em `scratchpad/e2e/`.
- [ ] **Step 2: Escrever o script do navegador**, que roda a 1100 e a 360 px e confere, em ordem:
  1. o admin entra e cai em `/medicos`; a única aba é "Médicos", e a linha da marca é "Medicina de Família";
  2. o admin abre `/pacientes` e volta para `/medicos`;
  3. cadastrar "Dra. Teste {sufixo}", com um e-mail único: o painel mostra o link e "Vale até"; a linha aparece com
     "Convite pendente";
  4. o link abre numa sessão limpa e mostra "Olá, Dra. Teste", sem o termo de consentimento;
  5. a senha curta é recusada; com uma válida, o médico entra e cai em `/pacientes`, com as quatro abas, e a linha da
     marca termina em "Dra. Teste";
  6. o médico abre `/medicos` e volta para `/pacientes`;
  7. o mesmo link de novo mostra "Este link não vale mais. Peça um novo a quem cadastrou você.";
  8. para o admin, a linha mostra "Ativo"; "Novo link" pede "O link novo troca a senha de Dra. Teste. Seguir?";
  9. "Remover" seguido de confirmar tira a linha;
  10. a 360 px, nada passa da largura da tela: o `scrollWidth` do `documentElement` cabe no `clientWidth`.
- [ ] **Step 3: Rodar e ver falhar.**

  Run: `node scratchpad/e2e/doctors.mjs`
  Expected: FAIL no passo 4, porque `/convite-medico` ainda não existe.
- [ ] **Step 4: Implementar** a rota, a ação do store e o `InvitePage` com `meta.invite`.
- [ ] **Step 5: Rodar tudo.**

  Run: `npm run check && npm run lint && npm run build && node scratchpad/e2e/doctors.mjs`
  Expected: exit 0, com todos os passos PASS.
- [ ] **Step 6: Commit:** `Doctor invite page: the doctor sets a password and goes straight to the patients`.
