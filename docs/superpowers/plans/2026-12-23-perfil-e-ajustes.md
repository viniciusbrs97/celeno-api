# Perfil, menu do usuário e ajustes de tela — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** cada pessoa muda os próprios dados (o paciente, e-mail e senha) e sai de propósito por um menu. Os campos de
senha mostram o que se digita, e as telas se leem no celular.

**Architecture:**
- A API ganha `PUT /users/me`, que confere a senha atual por um login no Kratos e troca o login pelo
  `set_credentials` que já existe. Depois loga de novo e devolve o cookie novo, como o aceite do convite.
- O front ganha um campo de senha com "Mostrar", um menu no avatar, a página `/perfil` e ajustes de CSS e de lógica
  pura nas telas que já existem.

**Tech Stack:**
- API: FastAPI, SQLAlchemy async, Ory Kratos (fake no httpx nos testes).
- Front: Vue 3 Options API, Pinia, SweetAlert2, ApexCharts.

**Spec:** `docs/superpowers/specs/2026-12-23-perfil-e-ajustes-design.md`. O design de
`2026-12-23-celeno-acompanhamento-design.md` segue valendo no que este não muda.

## Global Constraints

- **Branch:** `perfil` nos dois repositórios, saída da `main`. Um commit por tarefa, terminado em
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Convenções:** as dos CLAUDE.MD/CLAUDE.md de cada repositório.
  - Na API, as camadas `api → reception → services → entidades → models`, erros `BusinessError` com `error_code`
    kebab-case, mensagens sem nomear o que usamos.
  - No front, Options API, lógica pura em `src/*.js` com `*.check.js`, cor, fonte e breakpoint só de
    `_variables.scss`.
- **Textos fixos do spec:**
  - "A senha atual não confere.";
  - "Para corrigir o nome, fale com a sua médica.";
  - "Salvo.";
  - "Paciente que esqueceu a senha: peça um link novo à sua médica.";
  - os itens do menu "Meu perfil" e "Sair".
- **Senha atual errada:** `403 wrong-current-password`.
- **Testes:**
  - API: `uv run --env-file .env.test pytest -q`.
  - Front: `npm run check && npm run lint && npm run build`.
  - No navegador: scripts Playwright no scratchpad da sessão, como na rodada anterior. A API local é reiniciada
    depois de cada mudança dela, porque roda sem reload.

## Review Focus

- **O mesmo e-mail com outras maiúsculas** (`DOCTOR@Example.com`) não é troca de login: nada muda no Kratos e a sessão
  continua. Teste na Tarefa 1 (`test_the_same_email_in_capitals_is_not_a_change`).
- **O Kratos falha no meio da troca** (a senha atual conferiu, o PUT da identidade quebra): responde
  `502 auth-unavailable` e nada muda no banco. Teste na Tarefa 1 (`test_a_provider_failure_mid_change_changes_nothing`).
- **Confirmação preenchida com a senha nova vazia:** a tela diz "As senhas não batem." e não chama a API. Check na
  Tarefa 3 (`newPasswordProblem`).
- **O menu pelo teclado:** abre com Enter, fecha com Esc e devolve o foco às iniciais. Verificação no navegador na
  Tarefa 2.
- **Depois de salvar o perfil:** o menu já mostra o nome e o e-mail novos, sem recarregar. Verificação no navegador na
  Tarefa 3.

---

## Parte A — API

### Task 1: `PUT /users/me`

**Files:**
- Create: `tests/test_profile.py`
- Modify: `tests/kratos.py` (o `fail_on`) e:
  - `app/exceptions.py`, `app/schemas/user.py`, `app/api/users.py`;
  - `app/domain/accounts/users.py`, `app/domain/reception.py`;
  - `README.md` (a rota na lista, se houver uma).

**Interfaces:**
- Produces:
  - `exceptions.WrongCurrentPassword`: status 403, `error_code = 'wrong-current-password'`.
  - `schemas.user.ProfileInput`:
    - `name`: `str`, 1–255, pattern `\S`;
    - `email`: `str`, max 255, `base.EMAIL`;
    - `current_password`: `str`, min 1;
    - `new_password`: `str | None = None`.
  - `UserEntity.confirm_password(password: str) -> None`: um login no provedor com o próprio e-mail, e a sessão aberta
    encerrada na hora. `InvalidCredentials` vira `WrongCurrentPassword`.
  - `reception.User.edit_profile(session, data: dict) -> dict`:
    - `data` traz `{name, email, current_password, new_password}`;
    - devolve `{'user': <o corpo do GET /users/me>, 'token': str | None, 'expires_at': datetime | None}`;
    - o token é `None` quando só o nome mudou.
  - `PUT /users/me`: devolve o corpo do `GET /users/me`, em camelCase. Com token, põe o cookie pelo
    `auth.set_session_cookie`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_profile.py`. Usam `log_in_as`, que passa pela sessão de
  verdade, e um helper `edit(api, **changes)` que faz o PUT com
  `{name: 'Dra. Check', email: 'doctor@example.com', currentPassword: DOCTOR_PASSWORD, newPassword: None}` e as
  mudanças.
  - `test_the_doctor_changes_her_name_without_touching_the_login`:
    - mudar `name='Dra. Ana'` dá 200, com `name == 'Dra. Ana'`;
    - nenhum `('PUT', '/admin/identities/...')` em `kratos.calls`;
    - o mesmo cookie ainda dá 200 em `/users/me`, já com o nome novo.
  - `test_changing_the_email_and_password_keeps_her_logged_in`:
    - `email='Ana@Example.com'` e `newPassword='nova-senha-1'` dão 200, com `email == 'ana@example.com'`;
    - `/users/me` dá 200 com o cookie que veio na resposta;
    - o login com `ana@example.com` / `nova-senha-1` dá 200;
    - o login com `doctor@example.com` / `DOCTOR_PASSWORD` dá 401.
  - `test_the_other_sessions_end`:
    - antes do PUT, guardar um cookie de outra sessão (`kratos.session_for(auth_id)`);
    - depois de trocar a senha, esse cookie dá 401 em `/users/me`.
  - `test_the_check_session_is_closed_and_not_recorded`:
    - depois de mudar só o nome, nenhuma sessão nova fica viva no fake: a contagem de `kratos.sessions` com o
      `auth_id` dela é a mesma de antes;
    - `select count(*) from accesses` é a mesma de antes.
  - `test_a_wrong_current_password_changes_nothing`:
    - `currentPassword='errada-123'` dá 403, com `errorCode == 'wrong-current-password'`;
    - o nome no banco continua `'Dra. Check'`;
    - nenhum PUT de identidade.
  - `test_an_email_of_someone_else_is_refused`: com a fixture `other_doctor`, `email='other@example.com'` dá 409
    `email-already-registered`, sem PUT de identidade.
  - `test_a_short_new_password_is_refused`: `newPassword='curta'` dá 422 `invalid-password`.
  - `test_the_patient_changes_their_email_and_the_record_follows`:
    - com `patient_user`, `{name: 'Maria Souza', email: 'maria.nova@example.com', currentPassword: 'segredo123'}` dá
      200, com `patientId == patient`;
    - `select email from patients` dá `'maria.nova@example.com'`.
  - `test_the_patient_cannot_change_their_name`: `name='Outra Pessoa'` dá 403 `not-allowed`, e o nome continua.
  - `test_the_same_email_in_capitals_is_not_a_change`: `email='DOCTOR@Example.com'` dá 200, sem PUT de identidade, e
    o mesmo cookie ainda dá 200.
  - `test_a_provider_failure_mid_change_changes_nothing`:
    - `kratos.fail_on = ('PUT', '/admin/identities/')` faz o fake responder 500 a esse método com esse início de
      caminho. É um atributo novo do `FakeKratos`, com `None` por padrão;
    - `name='Dra. Ana'` e `email='ana@example.com'` dão 502 `auth-unavailable`;
    - no banco, o nome continua `'Dra. Check'` e o e-mail `'doctor@example.com'`.
- [ ] **Step 2: Ver falhar.** `uv run --env-file .env.test pytest -q tests/test_profile.py`. Esperado: falha, porque
  a rota não existe (405).
- [ ] **Step 3: Implementar o que está em Interfaces.**
  - Em `edit_profile`:
    1. Carregar o `UserEntity` com `create_with_id(self.id)` e chamar `confirm_password(current_password)` antes
       de qualquer escrita.
    2. Para o paciente, um `name` diferente do atual é `NotAllowed`.
    3. Calcular `email = email.strip().lower()`. O login muda quando o e-mail é diferente do atual ou quando
       `new_password` não é None.
    4. Se o login muda, `change_credentials(session, email, new_password or current_password)`; senão, só `save`.
    5. Para o paciente, o mesmo e-mail na ficha: `create_with_user_id` e `replace({'email': email})`, depois `save`.
    6. Fazer o `commit`.
    7. Se o login mudou, `user.log_in(session, senha)` direto no `UserEntity` (fica fora dos acessos) e devolver
       o token.
  - O corpo devolvido sai de um `_profile(session, user_dict)` extraído do `get_profile`, para devolver o nome e o
    e-mail novos.
  - Na rota, aplicar o cookie se `token`.
- [ ] **Step 4: Ver passar** o arquivo e a suíte inteira. Esperado: todos verdes. Também
  `uvx ruff check --output-format concise` nos arquivos tocados, sem achado novo.
- [ ] **Step 5: Commit:** `Profile: each user changes their own name, email and password, with the current
  password`.

## Parte B — Front

### Task 2: Mostrar a senha e menu do usuário

**Files:**
- Create: `src/components/PasswordInput.vue`, `src/components/UserMenu.vue`
- Modify:
  - `src/components/AppShell.vue`;
  - `src/pages/LoginPage.vue`, `src/pages/InvitePage.vue`;
  - `src/assets/scss/style.scss` (se o campo de senha precisar de estilo global).

**Interfaces:**
- Produces:
  - `PasswordInput`:
    - props `id` (obrigatório), `modelValue`, `autocomplete`, `required`; evento `update:modelValue`;
    - dentro do campo, um `button type="button"` com o texto "Mostrar"/"Ocultar" e
      `aria-pressed`/`aria-controls`, que alterna o `type` entre `password` e `text`.
  - `UserMenu`:
    - lê `sessionStore.me`;
    - o botão das iniciais tem `aria-haspopup="menu"` e `aria-expanded`, e tamanho mínimo de 44 px;
    - o menu mostra o nome e o e-mail, o link "Meu perfil" (rota `profile`, que nasce na Tarefa 3) e o botão
      "Sair";
    - fecha ao clicar fora, com Esc (devolvendo o foco ao botão) e ao navegar;
    - "Sair" faz o que o `logOut` do `AppShell` faz hoje, e o `AppShell` passa a só incluir o `UserMenu`.

- [ ] **Step 1: Escrever a verificação que falha:** `menu.mjs` no scratchpad, a 1100 e a 360 px.
  - No login: `#password` com "Mostrar" vira `type=text`, e "Ocultar" volta.
  - Logada: clicar nas iniciais **não** sai e abre o menu, com o nome e o e-mail.
  - Esc fecha o menu e o foco volta ao botão; Enter no botão abre.
  - Clicar fora fecha.
  - "Sair" leva ao `/login`, e `/api/users/me` dá 401.
  - No convite: os dois campos de senha têm "Mostrar".
  - O login mostra "Paciente que esqueceu a senha: peça um link novo à sua médica.".
- [ ] **Step 2: Ver falhar.** Esperado: o clique nas iniciais sai do sistema, e não há "Mostrar".
- [ ] **Step 3: Implementar.** "Meu perfil" aponta para `{ name: 'profile' }`. Até a Tarefa 3 a rota não existe;
  as duas tarefas vão juntas para a branch, e a verificação desta não clica no link.
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build` e `menu.mjs` verdes.
- [ ] **Step 5: Commit:** `User menu with profile and log out, and a show-password button on every password field`.

### Task 3: Meu perfil

**Files:**
- Create: `src/pages/ProfilePage.vue`
- Modify:
  - `src/router.js`, `src/api/index.js`, `src/api/client.js`;
  - `src/stores/session.js`, `src/format.js`, `src/format.check.js`.

**Interfaces:**
- Consumes: `PUT /users/me` (Tarefa 1) e `PasswordInput` (Tarefa 2).
- Produces:
  - `api.users.update(body)`: `PUT /users/me`.
  - O store ganha a ação `updateProfile(body)`, que faz `this.me = await users.update(body)`.
  - Rota `profile` (`/perfil`), para os dois papéis, com o título "Meu perfil".
  - `SENTENCES['wrong-current-password'] = 'A senha atual não confere.'`. O texto de `email-already-registered`
    passa a "Esse e-mail já é de outra pessoa: cada pessoa precisa do seu.", porque agora vale também para a médica.
  - `format.js`:
    - `profilePayload(form) -> { name, email, currentPassword, newPassword }`: apara o nome e o e-mail, e a senha
      nova vazia vira `null`;
    - `newPasswordProblem(newPassword, confirmation) -> string`: `''` com os dois vazios; senão, o
      `passwordProblem` (Tarefa 13 da rodada anterior).
  - `ProfilePage`:
    - nome: editável para a médica; para o paciente, só leitura com "Para corrigir o nome, fale com a sua médica.";
    - e-mail, senha atual (obrigatória), nova senha e repetir a nova (opcionais), "Salvar";
    - ao salvar, `updateProfile`, limpar os três campos de senha e mostrar "Salvo." (o toast da Tarefa 4; até lá,
      uma linha na página).

- [ ] **Step 1: Escrever os checks que falham** em `format.check.js`:
  - `profilePayload({ name: ' Ana ', email: ' Ana@X.com ', currentPassword: 'segredo123', newPassword: '',
    confirmation: '' })` é igual a
    `{ name: 'Ana', email: 'Ana@X.com', currentPassword: 'segredo123', newPassword: null }`;
  - `newPasswordProblem('', '') === ''`;
  - `newPasswordProblem('', 'abc') === 'As senhas não batem.'`;
  - `newPasswordProblem('curta', 'curta') === 'A senha precisa de 8 caracteres ou mais.'`;
  - `newPasswordProblem('nova-senha-1', 'nova-senha-1') === ''`;
  - `profile.mjs` no scratchpad:
    - a médica muda o nome e vê o nome novo no menu sem recarregar;
    - ela muda o e-mail e a senha, continua logada, sai e entra com os dados novos; depois volta tudo ao que era;
    - com a senha atual errada aparece "A senha atual não confere.";
    - o paciente vê o nome só para leitura, muda o e-mail, e a ficha dele mostra o e-mail novo para a médica;
    - a 360 px, a página não rola para o lado.
- [ ] **Step 2: Ver falhar.** `npm run check`. Esperado: `SyntaxError`, porque `profilePayload` não é exportado.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:** `npm run check && npm run lint && npm run build` e `profile.mjs` verdes, com a API
  reiniciada no código da Tarefa 1.
- [ ] **Step 5: Commit:** `Profile page: name, email and password, with the current password`.

### Task 4: Ajustes de tela

**Files:**
- Modify:
  - `src/plugins/swal.js`, `src/evolution.js`, `src/evolution.check.js`;
  - `src/components/patient/EvolutionChart.vue`, `src/components/patient/FollowUps.vue`,
    `src/components/patient/PatientForm.vue`;
  - `src/pages/PensPage.vue`, `src/pages/ProfilePage.vue`, `src/pages/AccessesPage.vue`,
    `src/pages/PatientsPage.vue`;
  - `src/assets/scss/style.scss`.

**Interfaces:**
- Produces:
  - `swal.js`: `saved()`, um toast SweetAlert no topo com "Salvo." e ícone de sucesso, sem botão, que some em 2 s.
    Chamado depois de salvar paciente, lançamento, caneta e perfil, onde substitui a linha da Tarefa 3.
  - `evolution.js`: `chartSeries(followUps)` deixa de devolver a série "Dose (mg)" quando nenhum lançamento tem dose.
    O `EvolutionChart` monta os eixos a partir das séries que vierem.
  - `style.scss`: `.table.cards` abaixo do breakpoint `mobile`:
    - o `thead` fica fora da tela (mas não para leitor de tela);
    - cada `tr` vira um cartão, e cada `td` uma linha com o rótulo do `data-label` antes do valor;
    - as ações ficam numa linha própria.
  - `FollowUps` e `AccessesPage`: `class="table cards"` e um `data-label` em cada `td`.
  - `PatientsPage`: o título "Pacientes"; "`shown.length` de `patients.length`" só com o filtro preenchido.

- [ ] **Step 1: Escrever os checks que falham.**
  - Em `evolution.check.js`:
    `chartSeries([october]).map((series) => series.name)` é igual a `['Peso (kg)', 'IMC']`; com o lançamento de
    novembro continua com as três séries.
  - `screens.mjs` no scratchpad, a 360 px, como médica:
    - a página da paciente e a de acessos não rolam para o lado;
    - nenhum botão Editar/Apagar sai da tela;
    - a página de acessos tem menos de 3000 px de altura com 60 acessos ou mais;
    - "Salvo." aparece depois de salvar um lançamento;
    - o gráfico de uma paciente sem caneta não tem a legenda "Dose (mg)";
    - o título da lista é "Pacientes".
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:**
  - `npm run check && npm run lint && npm run build`;
  - `screens.mjs` verde;
  - o passeio da rodada anterior (`walk.mjs`) ainda verde.
- [ ] **Step 5: Commit:** `Screens: cards on the phone, no empty dose axis, a saved notice, a plain list title`.

## Parte C — Marca (pedido durante a execução; ver "Marca no cabeçalho" no spec)

### Task 5: "Celeno" com a especialidade e o nome da médica no cabeçalho

> **Corrigida depois da revisão:** o usuário esclareceu que "Medicina de Família" é um slogan fixo, e que depois do
> ponto vem o tratamento e o primeiro nome da médica. A especialidade, a coluna e a migração 0002 saíram. Ver
> "Marca no cabeçalho" no spec.

**Files:**
- Create: `migrations/versions/0002_user_specialty.py`
- Modify (API):
  - `app/models/user.py`, `app/domain/accounts/users.py`, `app/domain/clinic/patients.py`;
  - `app/domain/reception.py`, `app/schemas/user.py`;
  - `tests/test_profile.py`.
- Modify (front):
  - `src/format.js`, `src/format.check.js`;
  - `src/components/AppShell.vue`, `src/pages/ProfilePage.vue`.

**Interfaces:**
- Produces:
  - `users.specialty`: `String(120)`, nula.
  - `ProfileInput.specialty`: `str | None = None`, até 120 caracteres. Aparado, e o vazio vira `None`.
  - O corpo do `GET`/`PUT /users/me` ganha `specialty`. Para o paciente, também
    `doctor: { name, specialty }`, a médica dele.
  - `PatientEntity.doctor -> dict`: `{'name', 'specialty'}` da médica.
  - `format.js`: `brandLine(me) -> string`, dando "Especialidade · Nome", só o nome, ou `''` sem `me`.

- [ ] **Step 1: Escrever os testes que falham.**
  - Em `test_profile.py`:
    - `test_the_doctor_sets_her_specialty`: `specialty=' Medicina de Família '` dá 200, com
      `specialty == 'Medicina de Família'`; o `GET` também devolve;
    - `test_an_empty_specialty_is_none`: `specialty=''` dá `specialty is None`;
    - `test_the_patient_sees_their_doctors_line`: o `GET /users/me` do paciente traz
      `doctor == {'name': 'Dra. Check', 'specialty': 'Medicina de Família'}`, depois de a médica configurar;
    - `test_the_patient_cannot_set_a_specialty`: 403 `not-allowed`.
  - Em `format.check.js`:
    - `brandLine({ role: 'doctor', name: 'Dra. Fabíola', specialty: 'Medicina de Família' })` é
      `'Medicina de Família · Dra. Fabíola'`;
    - sem especialidade, `'Dra. Fabíola'`;
    - `brandLine({ role: 'patient', doctor: { name: 'Dra. Fabíola', specialty: 'Medicina de Família' } })` é
      `'Medicina de Família · Dra. Fabíola'`;
    - `brandLine(null)` é `''`.
- [ ] **Step 2: Ver falhar.** Na API, `pytest -q tests/test_profile.py`; no front, `npm run check`.
- [ ] **Step 3: Implementar.**
  - A migração 0002: `add_column` e `drop_column`.
  - O cabeçalho: "Celeno" em cima, a linha embaixo, menor, cortada com reticências a 360 px.
  - O perfil: o campo "Especialidade", só para a médica, com o placeholder "Medicina de Família".
- [ ] **Step 4: Verificar.**
  - API: a suíte inteira, `alembic upgrade head` no banco local e a migração de ida e volta no de teste.
  - Front: `check`, `lint` e `build`.
  - `brand.mjs` no scratchpad: a médica configura e vê a linha; o paciente vê a da médica; a 360 px não rola para o
    lado.
- [ ] **Step 5: Commits:** `Brand: the doctor's specialty and name under Celeno in the header`, nos dois repositórios.
