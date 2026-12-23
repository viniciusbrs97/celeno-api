# Medicações e doenças — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a médica mantém uma lista de medicações (canetas e gerais) e uma de doenças (CID e nome), e o cadastro do
paciente escolhe dessas listas em vez de texto livre.

**Architecture:**
- **Medicações:** a tabela `pens` vira `medications`, com uma coluna `category`. Os lançamentos continuam escolhendo só
  canetas.
- **Doenças:** a tabela `diseases` nasce com as doenças comuns já gravadas.
- **Ficha do paciente:** as duas tabelas de texto livre dão lugar a tabelas de ligação, com `CASCADE` do lado do
  paciente e `RESTRICT` do lado da lista.
- **Front:** a página das canetas vira a de medicações, nasce a de doenças, e o cadastro do paciente ganha dois campos
  de escolha múltipla.

**Tech Stack:**
- API: FastAPI, SQLAlchemy 2 async, Alembic.
- Front: Vue 3 Options API, Vuetify 4 (com `autoImport`, então o `v-autocomplete` já está disponível).

**Spec:** `docs/superpowers/specs/2026-12-23-medicacoes-e-doencas-design.md`. Os designs anteriores seguem valendo no
que este não muda.

## Global Constraints

- **Branch e commits:** branch `catalogos` nos dois repositórios, saída da `perfil`. Um commit por tarefa, terminado
  em `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Convenções:** as dos CLAUDE.MD/CLAUDE.md de cada repositório.
  - Na API, as camadas `api → reception → services → entidades → models` e os erros `BusinessError` com
    `error_code` kebab-case e único.
  - No front, Options API, lógica pura em `src/*.js` com `*.check.js`, e cor, fonte e breakpoint só de
    `_variables.scss`.
- **Vias** (valor e rótulo), nesta ordem:
  - `subcutaneous` Subcutânea, `oral_drops` Oral (gotas), `oral_tablets` Oral (comprimidos);
  - `intramuscular` Intramuscular, `transdermal` Transdérmica, `sublingual` Sublingual;
  - `intravenous` Intravenosa, `topical` Tópica.
- **Unidades:** `mg`, `mcg`, `mg/mL`, `UI`, `mcg/h` e `%`.
- **CID:** aparado, em maiúsculas, e no padrão `^[A-Z][0-9]{2}(\.[0-9]{1,2})?$`.
- **Textos fixos do spec:**
  - "Esse nome já está na lista.";
  - "Esse CID já está na lista.";
  - "O CID vai como no CID-10: uma letra e dois números, como E66 ou K76.0.";
  - "Está na ficha de N pacientes." (no singular, "Está na ficha de 1 paciente.");
  - "Não achou? Cadastre na aba Doenças." e "Não achou? Cadastre na aba Medicações.".
- **Rótulos:**
  - a doença aparece como "E66 · Obesidade";
  - a medicação aparece como "Ozempic (caneta)" ou "Rybelsus (oral, comprimidos)", com a via em minúsculas e os
    parênteses do rótulo virando vírgula.
- **Migrações:** cada tarefa da API que muda o banco termina com estas verificações:
  - o banco de teste `celeno_test` é refeito pelas migrações: `DROP SCHEMA public CASCADE; CREATE SCHEMA public` só
    nele, depois `alembic upgrade head` → `downgrade -1` → `upgrade head`;
  - `alembic check`: sem diferença;
  - o banco local `celeno` sobe para o `head`, e a API local é reiniciada.
- **Testes:**
  - API: `uv run --env-file .env.test pytest -q`.
  - Front: `npm run check && npm run lint && npm run build`.
  - No navegador: scripts Playwright no scratchpad da sessão. Os scripts da rodada anterior que usam `/pens` ou
    `/canetas` passam a usar `/medications` e `/medicacoes`.

## Review Focus

- **CID digitado em minúsculas e com espaços** (`' e66.0 '`): grava `E66.0`. Teste na Tarefa 2
  (`test_a_cid_is_stored_trimmed_and_in_capitals`).
- **Apagar da lista o que está numa ficha:** 409 `in-use` com a contagem. Depois de apagar o paciente, a lista libera.
  Testes na Tarefa 3 (`test_a_disease_in_use_cannot_be_deleted` e `test_a_medication_in_use_cannot_be_deleted`).
- **O mesmo nome com outra via é aceito; com a mesma via, é recusado mesmo com outras maiúsculas.** Testes na
  Tarefa 1.
- **As canetas e os lançamentos atravessam a migração intactos.** Verificação na Tarefa 1, no banco local:
  - a Ozempic que já existe vira uma medicação da categoria caneta;
  - os lançamentos não mudam, nem em número nem na marca.
- **Ids repetidos em `diseaseIds` contam uma vez, e a lista vazia limpa a ficha.** Teste na Tarefa 3
  (`test_editing_replaces_the_lists`).

---

## Parte A — API

### Task 1: Medicações no lugar das canetas

**Files:**
- Create:
  - `app/models/medication.py`, `app/domain/clinic/medications.py`;
  - `app/schemas/medication.py`, `app/api/medications.py`;
  - `migrations/versions/0002_medications.py`, `tests/test_medications.py`.
- Delete:
  - `app/models/pen.py`, `app/domain/clinic/pens.py`;
  - `app/schemas/pen.py`, `app/api/pens.py`, `tests/test_pens.py`.
- Modify:
  - `app/models/__init__.py`, `app/domain/clinic/__init__.py`;
  - `app/domain/services.py`, `app/domain/reception.py`;
  - `app/domain/clinic/patients.py` (o `_pen`), `app/domain/clinic/follow_ups.py` (o `choose_pen`);
  - `app/exceptions.py`, `app/main.py` (se ele lista os routers pelo nome);
  - `tests/test_follow_ups.py`, `tests/conftest.py` (o `TABLES`), `tests/test_exceptions.py` (se ele lista códigos).

**Interfaces:**
- Produces:
  - **`models.Medication`** (tabela `medications`):
    - `id`, `category` (`String(10)`, check `IN ('pen','general')`) e `name` (`String(100)`);
    - `route` (`String(20)`, check nas 8 vias) e `unit` (`String(10)`, nula, check nas 6 unidades);
    - `concentrations`: `ARRAY(Numeric(7, 2))`, com `server_default '{}'`;
    - o índice único `uq_medications_name_route` em `(lower(name), route)`;
    - `models.medication.ROUTES` e `UNITS` (tuplas, na ordem das Global Constraints);
    - `find_by_name_and_route(session, name, route)` e `find_all(session)`, ordenada por `category` e `lower(name)`.
  - **`MedicationEntity`** (`app/domain/clinic/medications.py`):
    - colunas `('category', 'name', 'route', 'unit', 'concentrations')`;
    - `is_pen -> bool` e `check_dose(dose: Decimal)`, que levanta `PenDoseNotFound`;
    - na arrumação: apara o nome, ordena as concentrações sem repetir; a caneta grava `route='subcutaneous'` e
      `unit='mg'`; a geral sem concentrações grava `unit=None`;
    - o `_check` levanta `InvalidMedication` (caneta sem dose ou com dose acima de 50; geral sem via; concentrações
      sem unidade) ou `MedicationTaken` (o mesmo `lower(name)` e a mesma via em outro id).
  - **Exceções:**
    - `PenNotFound` vira `MedicationNotFound` (404, `medication-not-found`);
    - `PenBrandTaken` vira `MedicationTaken` (409, `medication-taken`);
    - `PenDoseNotFound` fica igual;
    - novas: `InvalidMedication` (422, `invalid-medication`) e `NotAPen` (422, `not-a-pen`).
  - **`MedicationInput`:**
    - `category: Literal['pen', 'general']` e `name: str` (1–100, `\S`);
    - `route` e `unit`: `Literal[...] | None = None`;
    - `concentrations: list[Decimal]`, cada uma com `gt=0`, `le=99999.99` e 2 casas, padrão `[]`.
  - **`/medications`:** `GET`, `POST` (201), `PUT /{medication_id}` e `DELETE /{medication_id}` (204), só para a
    médica. O corpo de saída é `{ id, category, name, route, unit, concentrations }`.
  - **`reception.User`:** `list_medications`, `register_medication`, `edit_medication`, `delete_medication`, e
    `factories.medication` pelo `services.ClinicService.get_a_medication_factory()`.
  - **Lançamento:** o corpo continua com `penId` e `doseMg`. O `penId` é o id de uma medicação; se ela não for caneta,
    `NotAPen`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_medications.py`. Usam
  `OZEMPIC = {'category': 'pen', 'name': 'Ozempic', 'concentrations': [1, 0.25, 0.5, 0.5]}` e
  `RYBELSUS = {'category': 'general', 'name': 'Rybelsus', 'route': 'oral_tablets', 'unit': 'mg',
  'concentrations': [14, 3, 7]}`.
  - `test_the_doctor_registers_a_pen_with_its_doses_in_order`: 201, com `route == 'subcutaneous'`,
    `unit == 'mg'` e `concentrations == [0.25, 0.5, 1.0]`.
  - `test_a_pen_ignores_the_route_and_unit_sent`: com `route='topical'` e `unit='%'`, grava `subcutaneous` e `mg`.
  - `test_a_general_medication_keeps_its_route_and_unit`: `RYBELSUS` dá `oral_tablets`, `mg` e `[3, 7, 14]`.
  - `test_a_general_medication_may_have_no_concentrations`: tópica, com `unit='mg'` e `concentrations=[]`, dá 201 com
    `concentrations == []` e `unit is None`.
  - `test_what_a_medication_needs`, parametrizado; cada caso dá 422 `invalid-medication`:
    - uma geral sem `route`;
    - uma geral com `concentrations=[500]` e sem `unit`;
    - uma caneta com `concentrations=[]`;
    - uma caneta com `concentrations=[60]`.
  - `test_the_same_name_and_route_is_refused_ignoring_case`: `RYBELSUS` com `name='RYBELSUS'` dá 409
    `medication-taken`.
  - `test_the_same_name_with_another_route_is_accepted`: `RYBELSUS` com `route='oral_drops'` dá 201.
  - `test_a_subcutaneous_general_with_a_pens_name_is_taken`: depois de `OZEMPIC`, uma geral `subcutaneous` chamada
    "ozempic" dá 409.
  - `test_editing_and_deleting_a_medication`: o `PUT` troca para geral; o `DELETE` dá 204 e a lista fica vazia.
  - `test_a_patient_cannot_see_the_medications`: 403.
  - Em `tests/test_follow_ups.py`:
    - `/pens` vira `/medications`, e a caneta é criada com `OZEMPIC`;
    - novo `test_a_follow_up_takes_only_a_pen`: o `penId` de `RYBELSUS` com `doseMg=3` dá 422 `not-a-pen`.
- [ ] **Step 2: Ver falhar.** Esperado: o `POST /medications` dá 404 (a rota não existe).
- [ ] **Step 3: Implementar o que está em Interfaces e a migração `0002_medications`.**
  - Ida:
    1. criar `medications`;
    2. `INSERT INTO medications (category, name, route, unit, concentrations, created_at, updated_at)
       SELECT 'pen', brand, 'subcutaneous', 'mg', doses_mg, created_at, updated_at FROM pens`;
    3. apagar `pens`.
  - Volta: recriar `pens`, copiar de volta só as canetas e apagar `medications`.
- [ ] **Step 4: Verificar.**
  - A suíte inteira verde; `uvx ruff check` sem achado novo nos arquivos tocados.
  - As verificações de migração das Global Constraints.
  - No banco local, antes e depois do `upgrade`: `select count(*), string_agg(pen_brand, ',') from follow_ups` dá o
    mesmo resultado, e `select category, name, concentrations from medications` mostra a Ozempic como `pen`.
- [ ] **Step 5: Commit:** `Medications: pens become one of two categories, next to general medications`.

### Task 2: Doenças

**Files:**
- Create:
  - `app/models/disease.py`, `app/domain/clinic/diseases.py`;
  - `app/schemas/disease.py`, `app/api/diseases.py`;
  - `migrations/versions/0003_diseases.py`, `tests/test_diseases.py`.
- Modify:
  - `app/models/__init__.py`, `app/domain/clinic/__init__.py`;
  - `app/domain/services.py`, `app/domain/reception.py`;
  - `app/exceptions.py`, `app/main.py` (se preciso), `tests/conftest.py`.

**Interfaces:**
- Produces:
  - **`models.Disease`** (tabela `diseases`):
    - `id`, `cid` (`String(10)`, único) e `name` (`String(255)`);
    - o índice único `uq_diseases_name` em `lower(name)`;
    - `find_by_cid`, `find_by_name` (ignorando maiúsculas) e `find_all`, ordenada por `cid`.
  - **`DiseaseEntity`:**
    - colunas `('cid', 'name')`;
    - arruma o CID (aparado, em maiúsculas) e o nome (aparado);
    - o `_check` levanta, nesta ordem: `InvalidCid` (fora do padrão), `CidTaken` e `DiseaseNameTaken`.
  - **Exceções:**
    - `DiseaseNotFound` (404, `disease-not-found`) e `InvalidCid` (422, `invalid-cid`);
    - `CidTaken` (409, `cid-taken`) e `DiseaseNameTaken` (409, `disease-name-taken`).
  - **`DiseaseInput`:** `cid: str` (1–10) e `name: str` (1–255, `\S`).
  - **`/diseases`:** `GET`, `POST` (201), `PUT /{disease_id}` e `DELETE /{disease_id}` (204), só para a médica. O
    corpo de saída é `{ id, cid, name }`.
  - **`reception.User`:** `list_diseases`, `register_disease`, `edit_disease`, `delete_disease`, e
    `factories.disease`.

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_diseases.py`:
  - `test_the_doctor_registers_a_disease`: `{cid: 'E66', name: 'Obesidade'}` dá 201 com os mesmos valores;
  - `test_a_cid_is_stored_trimmed_and_in_capitals`: `' e66.0 '` grava `'E66.0'`;
  - `test_a_cid_follows_the_icd10`, parametrizado com `'E6'`, `'66E'`, `'E66.123'`, `'EE66'` e `'E66.'`: 422
    `invalid-cid`;
  - `test_a_cid_is_not_registered_twice`: `'e66'` depois de `'E66'` dá 409 `cid-taken`;
  - `test_a_name_is_not_registered_twice_ignoring_case`: `'OBESIDADE'` com outro CID dá 409 `disease-name-taken`;
  - `test_the_list_is_in_cid_order`: com `I10` e depois `E66`, o `GET` dá `['E66', 'I10']`;
  - `test_editing_and_deleting_a_disease`;
  - `test_a_patient_cannot_see_the_diseases`: 403.
- [ ] **Step 2: Ver falhar.** Esperado: o `POST /diseases` dá 404.
- [ ] **Step 3: Implementar o que está em Interfaces e a migração `0003_diseases`,** que cria a tabela e grava, com
  `op.bulk_insert`, as 12 doenças da tabela do spec, com os mesmos CIDs e nomes.
- [ ] **Step 4: Verificar.**
  - A suíte inteira e o ruff.
  - As verificações de migração.
  - No banco local, `select count(*) from diseases` dá 12.
- [ ] **Step 5: Commit:** `Diseases: a list of CID and name, starting with the common ones`.

### Task 3: A ficha escolhe das listas

**Files:**
- Create: `migrations/versions/0004_patient_lists.py`
- Modify:
  - `app/models/patient.py`, `app/domain/clinic/patients.py`;
  - `app/domain/clinic/medications.py`, `app/domain/clinic/diseases.py`;
  - `app/schemas/patient.py`, `app/exceptions.py`;
  - `tests/test_patients.py`, `tests/test_medications.py`, `tests/test_diseases.py`, `tests/conftest.py`.

**Interfaces:**
- Consumes: `models.Medication`, `models.Disease`, `MedicationEntity` e `DiseaseEntity` (Tarefas 1 e 2).
- Produces:
  - **Tabelas de ligação** `patient_diseases (patient_id, disease_id)` e
    `patient_medications (patient_id, medication_id)`:
    - a chave primária é o par;
    - `patient_id` com `ondelete='CASCADE'`; `disease_id` e `medication_id` com `ondelete='RESTRICT'`;
    - `models.Patient.diseases` e `.medications`: `relationship(secondary=..., lazy='raise')`, carregadas por
      `selectinload` nos mesmos `find_*` que já carregam a médica.
  - **Saem** as colunas `patients.conditions` e `patients.medications`.
  - **`PatientInput`:** `disease_ids: list[int] = []` e `medication_ids: list[int] = []`, no lugar de `conditions` e
    `medications`.
  - **`PatientEntity`:**
    - guarda os ids sem repetir;
    - no `save`, carrega as linhas: um id que não existe levanta `UnknownDisease` (422, `unknown-disease`) ou
      `UnknownMedication` (422, `unknown-medication`);
    - o `to_dict` ganha `diseases: [{id, cid, name}]`, ordenadas pelo CID, e
      `medications: [{id, name, category, route}]`, ordenadas por `lower(name)`.
  - **Apagar em uso:** `MedicationEntity.delete` e `DiseaseEntity.delete` contam as fichas e, com alguma, levantam
    `InUse` (409, `in-use`) com `details = {'patients': n}`. O `RESTRICT` do banco é a última barreira.

- [ ] **Step 1: Escrever os testes que falham.**
  - Em `tests/test_patients.py`, o `MARIA` troca `conditions` e `medications` por `diseaseIds: []` e
    `medicationIds: []`. Os testes novos criam as doenças e medicações pela API, com a fixture `client`:
    - `test_the_record_lists_its_diseases_and_medications`:
      - `diseaseIds=[i10, e66, e66]` dá `[d['cid'] for d in body['diseases']] == ['E66', 'I10']`;
      - `medicationIds=[rybelsus, ozempic]` dá
        `[{'name': 'Ozempic', 'category': 'pen', 'route': 'subcutaneous'}, {'name': 'Rybelsus', ...}]` (sem o `id`
        na comparação).
    - `test_an_unknown_disease_or_medication_is_refused`: `diseaseIds=[999]` dá 422 `unknown-disease`, e
      `medicationIds=[999]` dá 422 `unknown-medication`.
    - `test_editing_replaces_the_lists`: um `PUT` com `diseaseIds=[i10, i10]` deixa uma; com `[]`, a ficha fica sem
      doenças.
    - `test_a_renamed_disease_shows_in_the_record`: um `PUT /diseases/{e66}` com `name='Obesidade grau I'` aparece
      no `GET` do paciente.
    - `test_the_patient_sees_their_lists`: com `log_in_as(patient_user)`, o `GET /patients/{patient}` traz as
      doenças.
  - Em `tests/test_diseases.py`, `test_a_disease_in_use_cannot_be_deleted`:
    - com um paciente que tem a doença, o `DELETE` dá 409 com `errorCode == 'in-use'` e `patients == 1`;
    - depois de `DELETE /patients/{id}?confirmed=true`, o `DELETE` da doença dá 204.
  - Em `tests/test_medications.py`, `test_a_medication_in_use_cannot_be_deleted`: o mesmo, com uma medicação.
- [ ] **Step 2: Ver falhar.** Esperado: `KeyError: 'diseases'`, ou 422 por causa do campo novo.
- [ ] **Step 3: Implementar o que está em Interfaces e a migração `0004_patient_lists`.**
  - Ida: cria as duas tabelas e apaga as duas colunas.
  - Volta: recria as colunas com `server_default ''` e apaga as tabelas.
- [ ] **Step 4: Verificar.** A suíte inteira, o ruff e as verificações de migração.
- [ ] **Step 5: Commit:** `Patient record: diseases and medications chosen from the lists`.

## Parte B — Front

### Task 4: Página Medicações

**Files:**
- Create: `src/pages/MedicationsPage.vue` (no lugar da `src/pages/PensPage.vue`, que sai)
- Modify:
  - `src/router.js`, `src/components/AppShell.vue`;
  - `src/api/index.js`, `src/api/client.js`;
  - `src/format.js`, `src/format.check.js`, `src/evolution.js`, `src/evolution.check.js`;
  - `src/components/patient/FollowUps.vue`, `src/pages/PatientPage.vue`.

**Interfaces:**
- Consumes: `/medications` (Tarefa 1) e o 409 `in-use` com `patients` no corpo (Tarefa 3).
- Produces:
  - **`api.medications`:** `{ list, create, update, remove }`, no lugar de `api.pens`.
  - **`format.js`:**
    - `ROUTES = [{ value, label, short }]`, com o `short` em minúsculas e sem parênteses (`'oral, comprimidos'`);
    - `UNITS`;
    - `medicationPayload(form) -> { category, name, route, unit, concentrations }`, no lugar de `penPayload`. As
      concentrações vêm de `'0,25; 0,5; 1'`. Na caneta, `route` e `unit` vão `null`; na geral sem concentrações,
      `unit` vai `null`;
    - `formatConcentrations(medication)`: `'0,25 · 0,5 · 1 mg'` ou `'—'`;
    - `medicationLabel(medication)`: `'Ozempic (caneta)'` ou `'Rybelsus (oral, comprimidos)'`;
    - `inUseSentence(count)`: `'Está na ficha de 1 paciente.'` ou `'Está na ficha de 3 pacientes.'`.
  - **`client.js`:** `sentenceFor(status, code, data)`; uma entrada do `SENTENCES` pode ser função dos dados. Entram:
    - `'in-use': (data) => inUseSentence(data?.patients)`;
    - `'medication-taken'`: "Esse nome já está na lista.";
    - `'invalid-medication'`: "Confira a via, a unidade e as concentrações.";
    - `'not-a-pen'`: "No lançamento, escolha uma caneta.";
    - `'medication-not-found'`.
    - Saem `pen-brand-taken` e `pen-not-found`.
  - **Rota `medications`** (`/medicacoes`, título "Medicações"), no lugar de `pens`. Na navegação, "Medicações" no
    lugar de "Canetas".
  - **As duas tabelas da página** (Canetas e Gerais) usam `class="table cards"`, com `data-label` em cada célula.
  - **Lançamento e evolução:** recebem só as medicações da categoria caneta e leem `name` e `concentrations` no lugar
    de `brand` e `dosesMg`.

- [ ] **Step 1: Escrever os checks que falham.**
  - Em `format.check.js`:
    - `medicationPayload({ category: 'general', name: ' Dipirona ', route: 'oral_drops', unit: 'mg/mL',
      concentrations: '500' })` é igual a
      `{ category: 'general', name: 'Dipirona', route: 'oral_drops', unit: 'mg/mL', concentrations: [500] }`;
    - com `concentrations: ''`, dá `unit: null` e `concentrations: []`;
    - na caneta, `route` e `unit` vão `null`;
    - `formatConcentrations({ unit: 'mg', concentrations: [0.25, 0.5, 1] }) === '0,25 · 0,5 · 1 mg'`, e com `[]`
      dá `'—'`;
    - `medicationLabel({ name: 'Rybelsus', category: 'general', route: 'oral_tablets' }) ===
      'Rybelsus (oral, comprimidos)'`, e uma caneta dá `'Ozempic (caneta)'`;
    - `inUseSentence(1)` e `inUseSentence(3)`.
  - Em `evolution.check.js`: o catálogo vira `[{ id: 3, name: 'Ozempic', concentrations: [0.25, 0.5, 1] }]`, e os
    asserts de `defaultPen` e `penOf` continuam iguais.
  - `medications.mjs` no scratchpad:
    - cadastra uma caneta e uma geral sem concentrações, e a lista mostra as duas categorias, com "—" na geral;
    - o mesmo nome e a mesma via dão "Esse nome já está na lista.";
    - o lançamento oferece só canetas;
    - a 360 px, a página não rola para o lado.
- [ ] **Step 2: Ver falhar.** `npm run check` dá `SyntaxError`, porque `medicationPayload` não existe.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:**
  - `check`, `lint` e `build`;
  - `medications.mjs` verde;
  - `walk.mjs`, `screens.mjs`, `menu.mjs`, `profile.mjs` e `brand.mjs` atualizados e verdes, com a API local no
    código da Tarefa 3.
- [ ] **Step 5: Commit:** `Medications page: pens and general medications, in two categories`.

### Task 5: Página Doenças

**Files:**
- Create: `src/pages/DiseasesPage.vue`
- Modify:
  - `src/router.js`, `src/components/AppShell.vue`;
  - `src/api/index.js`, `src/api/client.js`;
  - `src/format.js`, `src/format.check.js`.

**Interfaces:**
- Consumes: `/diseases` (Tarefa 2) e o `in-use` (Tarefa 4).
- Produces:
  - **`api.diseases`:** `{ list, create, update, remove }`.
  - **`format.js`:**
    - `diseasePayload(form) -> { cid, name }`, com os dois aparados e o CID em maiúsculas;
    - `diseaseLabel(disease)`: `'E66 · Obesidade'`;
    - `diseaseMatches(disease, typed)`: busca pelo CID ou pelo nome, sem ligar para acento, usando o `plain` que já
      existe.
  - **`SENTENCES`:**
    - `'cid-taken'`: "Esse CID já está na lista.";
    - `'disease-name-taken'`: "Esse nome já está na lista.";
    - `'invalid-cid'`: "O CID vai como no CID-10: uma letra e dois números, como E66 ou K76.0.";
    - `'disease-not-found'`.
  - **Rota `diseases`** (`/doencas`, título "Doenças"). A navegação fica: Pacientes, Medicações, Doenças, Acessos.
  - **A tabela** usa `class="table cards"`, com `data-label` no CID e no nome.

- [ ] **Step 1: Escrever os checks que falham.**
  - Em `format.check.js`:
    - `diseasePayload({ cid: ' e66.0 ', name: ' Obesidade ' })` é igual a `{ cid: 'E66.0', name: 'Obesidade' }`;
    - `diseaseLabel({ cid: 'E66', name: 'Obesidade' }) === 'E66 · Obesidade'`;
    - `diseaseMatches(obesity, 'e66')`, `diseaseMatches(obesity, 'OBES')` e `diseaseMatches(hepatic, 'hepatica')`
      são verdadeiros, e `diseaseMatches(obesity, 'i10')` é falso.
  - `diseases.mjs`:
    - a lista mostra as 12 doenças da migração;
    - cadastrar `' e66 '` dá "Esse CID já está na lista.", e `'E6'` dá a frase do CID-10;
    - o filtro "apneia" deixa só a G47.3;
    - apagar uma doença usada por um paciente dá "Está na ficha de 1 paciente.";
    - a 360 px, a página não rola para o lado.
- [ ] **Step 2: Ver falhar.** `npm run check`: `SyntaxError`.
- [ ] **Step 3: Implementar.** Para criar o paciente com a doença, o `diseases.mjs` usa a API direto; o formulário
  chega na Tarefa 6.
- [ ] **Step 4: Verificar:** `check`, `lint` e `build`, e `diseases.mjs` verde.
- [ ] **Step 5: Commit:** `Diseases page: the list of CID and name`.

### Task 6: Escolher no cadastro do paciente

**Files:**
- Modify:
  - `src/components/patient/PatientForm.vue`, `src/components/patient/PatientData.vue`;
  - `src/pages/PatientPage.vue`;
  - `src/format.js`, `src/format.check.js`.

**Interfaces:**
- Consumes:
  - `api.diseases.list` e `api.medications.list`;
  - `diseaseLabel`, `diseaseMatches` e `medicationLabel` (Tarefas 4 e 5);
  - o corpo do paciente da Tarefa 3.
- Produces:
  - **`patientPayload(form)`:** manda `diseaseIds` e `medicationIds` no lugar de `conditions` e `medications`.
  - **`PatientForm`:** dois `v-autocomplete`, com `multiple`, `chips` e `closable-chips`.
    - Os `id` são `diseases` e `medications`, e os rótulos "Doenças pré-existentes" e "Medicações em uso".
    - `item-value='id'`; o `item-title` sai do `diseaseLabel` e do `medicationLabel`.
    - A busca é um `custom-filter` com o `diseaseMatches`, ou com o `matchesFilter` sobre o rótulo, nas medicações.
    - O texto sem resultado é "Não achou? Cadastre na aba Doenças." (ou Medicações).
  - **`PatientPage`:** no modo de formulário, carrega as duas listas junto com o paciente.
  - **`PatientData`** (a leitura e o relatório): uma linha por doença, com `diseaseLabel`, e uma por medicação, com
    `medicationLabel`. Sem nenhuma, "—".

- [ ] **Step 1: Escrever os checks que falham.**
  - Em `format.check.js`: o `patientPayload` de um form com `diseaseIds: [2, 1]` e `medicationIds: [3]` traz
    `diseaseIds: [2, 1]` e `medicationIds: [3]`, e não traz mais `conditions` nem `medications`.
  - `patient-lists.mjs`, a 1100 e a 360 px:
    - o cadastro escolhe duas doenças, buscando "obes" e "hipert", e uma medicação, pelo teclado (digitar e Enter);
    - a ficha mostra "E66 · Obesidade", "I10 · Hipertensão arterial essencial" e "Ozempic (caneta)";
    - o relatório mostra as mesmas linhas;
    - editar e remover uma etiqueta salva sem ela;
    - uma busca sem resultado mostra "Não achou? Cadastre na aba Doenças.";
    - a 360 px, não rola para o lado.
- [ ] **Step 2: Ver falhar.**
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar:**
  - `check`, `lint` e `build`;
  - `patient-lists.mjs` verde;
  - `walk.mjs` atualizado: o cadastro dele usava os campos de texto.
- [ ] **Step 5: Commit:** `Patient form: diseases and medications chosen from the lists`.
