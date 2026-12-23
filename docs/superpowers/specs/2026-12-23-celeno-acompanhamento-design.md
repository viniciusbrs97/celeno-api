# Celeno: acompanhamento de pacientes em tratamento de perda de peso — design

Data: 2026-12-23. Abrange o celeno-api e o celeno-app. Substitui o domínio de partida (cliente e unidade).

## Intenção

O nome homenageia Celso Celeno Porto. O sistema nasce de um pedido real: a médica da **Unidade de Saúde e Atenção de
Saltinho** quer registrar seus pacientes em tratamento de perda de peso (nome, altura, peso, doenças pré-existentes,
medicações em uso, acompanhamento com nutricionista) e ver num gráfico a redução de peso e de IMC, junto com a dose da
caneta injetável.

O que o sistema faz:

- A médica cadastra o paciente e, a cada consulta, lança o peso e a caneta com a dose.
- Ela convida o paciente, que passa a ver a própria evolução.
- O relatório de evolução sai impresso ou em PDF.

É a Atividade Extensionista II (Uninter, CST). Ela pede o projeto aplicado de verdade numa comunidade local, foco
num ODS (aqui o **ODS 3, Saúde e bem-estar**), os princípios do Desenho Universal, um vídeo de até 5 minutos e o
código no GitHub. Entre as provas de aplicação aceitas, a III pede prints de quem acessou, com data e hora.

**Sucesso:** a médica usa o sistema com pacientes reais na unidade, e o projeto rende as evidências que o roteiro
pede.

## Objetivos

- Conta de médica e conta de paciente, com login por e-mail e senha no Ory Kratos.
- Cadastro do paciente, feito pela médica. Ela edita os dados e, se o paciente pedir, apaga o paciente com tudo
  o que for dele.
- Convite: um link de uso único que a médica manda pelo WhatsApp. O paciente aceita o termo de consentimento e
  cria a senha. Um link novo serve também para trocar a senha esquecida.
- Cadastro de canetas: a marca e as doses que ela tem.
- Lançamentos: data, peso e, se houver, a caneta e a dose escolhidas do cadastro. Podem ser editados e apagados.
- Gráfico de peso, IMC (calculado, nunca digitado) e dose da caneta em degraus.
- Relatório de evolução numa página própria, para imprimir ou salvar em PDF pelo navegador.
- O paciente vê os próprios dados, o gráfico e o relatório, sem editar nada.
- Registro de acessos: cada login e quem abriu os dados de qual paciente. A médica vê isso numa tela.
- No ar: o front no Cloudflare Pages, e a API, o Kratos e o Postgres num i3 do autor, alcançados por um Cloudflare
  Tunnel, com backup diário fora da máquina.

## Não objetivos (por enquanto)

- Prontuário, CID, catálogo de medicamentos além das canetas.
- Outros profissionais ou outras unidades. A médica é uma só, e o paciente é de quem o cadastrou.
- Paciente lançando dados, metas de peso, notificações, app nativo.
- E-mail enviado pelo sistema: nem convite, nem recuperação de senha por código (sem SMTP).
- Integração com o e-SUS e PDF gerado no servidor.
- Cadastro aberto: a conta da médica é criada por um comando nosso.

## Anti-objetivos

- Um paciente ver os dados de outro, ou alterar os próprios.
- Senha no nosso banco: ela é só do Kratos.
- Dado de saúde (peso, doença, medicação) em log de aplicação.
- Dado perdido por falta de backup: a máquina é uma só e fica numa casa.
- API admin do Kratos, Postgres ou qualquer porta do i3 abertos para a internet.
- Tela que uma pessoa idosa não consiga usar (Desenho Universal).

## Restrições

- A arquitetura e as convenções do `CLAUDE.MD` do celeno-api e do `CLAUDE.md` do celeno-app, sem exceção.
- A atividade dura 4 meses, com entrega única.
- **LGPD:** dado de saúde é dado pessoal sensível (art. 5º, II). O registro que a médica faz se apoia na tutela da
  saúde (art. 11, II, f). O termo que o paciente aceita no primeiro acesso registra a ciência e o consentimento dele
  para o acesso online. O texto do termo deve ser revisado com a médica antes de ir para a unidade.

## Abordagens consideradas

**Autenticação**
- **A) Ory Kratos, portado do no-prumo-api (escolhida pelo usuário).** A integração já existe lá (conexões pública e
  admin, `Authentication`, `kratos.yml`). O esqueleto do celeno deixou o encaixe: só `infrastructure/auth.py` muda. A
  senha fica fora do nosso banco. Custo: mais um processo no i3, com banco próprio.
- B) Tabela de senhas no nosso banco. Seria menos um processo, mas é código de segurança escrito à mão, quando o do
  Kratos já está pronto.
- C) Manter o provedor em memória. Descartada: um reinício apaga as contas.

**Convite**
- **A) Link de uso único copiado pela médica e mandado pelo WhatsApp (escolhida).** Não precisa de SMTP. O mesmo
  mecanismo serve para a senha esquecida.
- B) E-mail enviado pelo sistema. Exige SMTP, cai no spam e depende de o paciente ler e-mail.

**De quem é o paciente**
- **A) Da médica que o cadastrou (escolhida).** É a regra mais simples de explicar na LGPD.
- B) Da unidade, com todos os profissionais vendo todos os pacientes. Exige unidade e perfis. Fica para quando houver
  mais gente.

**Caneta no lançamento**
- **A) Escolhida do cadastro, e o lançamento guarda uma cópia da marca e da dose (escolhida).** Mudar o cadastro
  nunca reescreve o histórico.
- B) Chave estrangeira para a caneta. Prende o histórico ao cadastro e impede apagar uma caneta já usada.

**Relatório**
- **A) Página de relatório no app, impressa ou salva em PDF pelo navegador (escolhida).** Nenhuma dependência nova.
- B) PDF gerado na API. É uma biblioteca a mais, sem ganho para quem imprime na consulta.

**Hospedagem**
- **A) Front no Cloudflare Pages, back no i3 de casa via Cloudflare Tunnel (escolhida pelo usuário).** Custa só o
  domínio. O túnel sai do i3 para o Cloudflare, então nenhuma porta do roteador abre e funciona atrás de CGNAT. Custo:
  disponibilidade de uma máquina doméstica (luz, internet) e backup por nossa conta.
- B) Uma VPS (perto de R$ 30 por mês). C) Uma plataforma gerenciada, cujo plano grátis dorme ou expira.

## Decisões

### Contas e papéis

- `users.role`: `'doctor'` ou `'patient'`, com um check no banco. Quem não é médica é paciente.
- A conta da médica nasce por um comando de borda (fora de `domain/` e de `infrastructure/`) que recebe nome e e-mail
  e pede a senha no terminal. Em `ENVIRONMENT=local`, o `LOCAL_USER` continua nascendo no start, como médica.
- O cadastro aberto (`POST /users`) sai.
- `GET /users/me` devolve também o `role` e, para o paciente, o `patientId`. A partir disso o front sabe para onde ir.

### Kratos

- O que vem do no-prumo-api: a `KratosPublicConnection` (fluxo "api" de login, whoami, logout) e a
  `KratosAdminConnection` (criar a identidade com senha, trocar a senha e o e-mail da identidade, apagar a
  identidade). A `Authentication` orquestra as duas.
- O que fica de fora: verificação, recuperação, courier/SMTP e Redis.
- A troca de senha e de e-mail usa o update de identidade da API admin (`credentials.password.config.password` e
  `traits.email`). Confirmar isso no Kratos v1.3.1 antes de escrever. Se não der, a saída é apagar e recriar a
  identidade, atualizando o `users.auth_id`.
- `kratos/kratos.yml` versionado: registro self-service desligado, só o método de senha, sem courier. A API admin
  escuta só em `127.0.0.1`. O `identity.schema.json` tem um único trait, o `email`.
- Banco próprio (`celeno_kratos`), nunca o do Alembic. O binário fica em `bin/`, fora do git, como no no-prumo-api.
- A senha mínima passa a ser de 8 caracteres, igual ao padrão do Kratos.
- O provedor em memória de hoje sai. Os testes usam um Kratos falso no transporte do httpx (o `FakeKratos` do
  no-prumo-api), e assim a `Authentication` de verdade é exercitada. A conexão real com o Kratos tem um teste de
  integração, pulado quando ele não está no ar.
- **Sem soft delete:** apagar apaga de verdade, em todas as tabelas. O `users.deleted` e o filtro em `models/base.py`
  saem. Para dado de saúde, a eliminação pedida na LGPD tem de ser real.

### Contextos do domínio (`domain/`)

- **`clinic/`** (o consultório): `patients.py`, `follow_ups.py`, `pens.py`. As canetas ficam aqui porque só
  existem para servir ao lançamento.
- **`accounts/`**: `users.py` (ganha o `role`) e `accesses.py` (o registro de acessos).
- `registry/` e `worldwide/` saem, junto com a conexão de CEP, os models, schemas, routers e testes deles, e as
  telas de cliente e unidade no app.
- A migration `0001_initial` é reescrita: nada foi ao ar ainda.

### Tabelas

- **`patients`:**
  - `id`, `doctor_id` (FK `users`).
  - `user_id`: FK `users`, nulo até o convite ser aceito, único.
  - `name`.
  - `email`: nulo é permitido. Paciente sem e-mail é acompanhado normalmente, só não recebe convite.
  - `height_m`: numeric(3,2), de 0,50 a 2,50, obrigatório (sem altura não há IMC).
  - `conditions` e `medications`: texto livre, um item por linha.
  - `nutritionist` (bool) e `consented_at`.
  - `invite_token_hash` e `invite_expires_at`: um convite por vez. Gerar outro substitui o anterior.
  - Timestamps.
- **`follow_ups`** (os lançamentos):
  - `id`, `patient_id` (FK com `ON DELETE CASCADE`).
  - `date`: único por paciente. Não pode ser data futura, mas pode ser passada, para passar o papel a limpo.
  - `weight_kg`: numeric(5,1), de 20 a 400.
  - `pen_brand` e `pen_dose_mg`: os dois juntos ou nenhum (check no banco).
  - Timestamps.
- **`pens`:**
  - `id`, `brand`: única, sem diferenciar maiúsculas.
  - `doses_mg`: numeric[], com valores positivos, sem repetição, guardados em ordem.
  - Apagar uma caneta é livre, porque os lançamentos guardam a cópia.
- **`accesses`:**
  - `id`, `user_id` (FK `ON DELETE CASCADE`).
  - `action`: `'login'` ou `'patient-read'`.
  - `patient_id`: nulo no login, FK `ON DELETE CASCADE` na leitura.
  - `at`.

### Regras (no domínio)

- **IMC = peso ÷ altura²**, com uma casa decimal. O `FollowUpEntity` calcula usando a altura do paciente, e a API
  devolve cada lançamento já com o `bmi`. Editar a altura recalcula todos os IMCs, o que é aceitável para adultos.
- **Quem lê um paciente:** a médica dele, ou o próprio paciente (`patients.user_id == me.id`). Quem grava: só a médica
  dele. Fora disso, `403 not-allowed`. Rotas de catálogo (canetas) e de acessos são só da médica.
- **Lançamento com caneta:** chega `penId` e `doseMg`. O `PenEntity` responde se a dose é dela
  (`pen-dose-not-found`), e o lançamento copia a marca e a dose.
- **Convite:**
  - Gerar: só com `email` preenchido (`patient-email-missing`). O token é `secrets.token_urlsafe(32)`, guardado como
    sha256, e vale 7 dias.
  - Um e-mail é uma conta. Se o e-mail do paciente já é de outra pessoa (outro paciente, ou a médica), o convite é
    recusado com o `email-already-registered` que já existe. Isso cobre o caso de uma filha que cuida do e-mail dos
    dois pais: cada um precisa do seu.
  - Abrir o link: `GET /invites/{token}` devolve só o primeiro nome do paciente.
  - Aceitar: `POST /invites/{token}/accept` com `{password, consent: true}`. Na primeira vez, cria a identidade no
    Kratos e a linha em `users` (`role='patient'`, nome e e-mail do paciente). Nas seguintes, troca a senha e o e-mail
    da identidade existente, e assim um link novo também resolve a troca de e-mail.
  - Depois de aceitar: grava `consented_at`, limpa o token e já faz o login (cookie de sessão), para o paciente não
    precisar digitar tudo de novo.
  - Token desconhecido, usado ou vencido: `404 invite-not-found`, sempre a mesma resposta.
- **Apagar paciente:**
  - Exige `?confirmed=true`; sem ele, a resposta é `deletion-needs-confirmation`, o padrão que já existe.
  - No banco: apaga os lançamentos e os acessos (cascade), e a linha de `users` dele com delete de verdade, não soft
    delete. É o direito de eliminação da LGPD.
  - Depois: apaga a identidade no Kratos. Se falhar, vai para o log, porque uma identidade sem linha em `users` não
    entra no sistema.
- **Acessos:**
  - O que entra: todo login, e todo `GET /patients/{id}` com quem leu e qual paciente.
  - A tela mostra os 200 últimos (`ponytail:` sem paginação; acrescentar quando passar disso).
  - Não registra o conteúdo lido.

### API (rotas novas)

```
Visitante:          GET /invites/{token} · POST /invites/{token}/accept · /auth/login · /auth/logout
Médica:             GET|POST /patients · PUT|DELETE /patients/{id} · POST /patients/{id}/invite → {link, expiresAt}
                    POST /patients/{id}/follow-ups · PUT|DELETE /follow-ups/{id}
                    GET|POST /pens · PUT|DELETE /pens/{id} · GET /accesses
Médica e paciente:  GET /patients/{id} · GET /patients/{id}/follow-ups · GET /users/me
```

O `link` do convite é `FRONT_URL + /convite/<token>`, com `FRONT_URL` vindo da configuração.

### Front (celeno-app)

- **Rotas:**
  - Públicas: `/login`, `/convite/:token`.
  - Da médica: `/pacientes`, `/pacientes/novo`, `/pacientes/:id/editar`, `/canetas`, `/acessos`.
  - Das duas contas: `/pacientes/:id` e `/pacientes/:id/relatorio`.
  - O paciente que entra vai direto para `/pacientes/<seu id>`, e rota de médica o manda de volta para lá.
- **Página do paciente:**
  - O resumo (peso e IMC atuais), o gráfico, a lista de lançamentos e os dados do cadastro.
  - Para a médica, também: as ações de editar e apagar, o "Novo lançamento" e o "Convidar".
  - O formulário de lançamento abre com a caneta e a dose do último lançamento.
- **Convite (tela da médica):** mostra o link com dois botões, "Copiar" e "Enviar pelo WhatsApp"
  (`https://wa.me/?text=<mensagem com o link>`). Ela escolhe o contato no próprio WhatsApp, e o sistema não guarda
  telefone.
- **Convite (tela do paciente):** o primeiro nome, o termo de consentimento, a senha com confirmação e o botão de
  aceitar.
- **Gráfico:**
  - ApexCharts (`apexcharts` + `vue3-apexcharts`), como o no-prumo-app já usa.
  - Três séries, cada uma com escala própria: peso e IMC em linha à esquerda, dose em `stepline` à direita.
  - A dose leva a marca no tooltip. Quando a marca muda entre um lançamento e outro, isso aparece no tooltip e na
    tabela.
  - A montagem das séries é lógica sem Vue, então fica num `.js` com o `*.check.js` irmão.
- **Relatório (`/relatorio`):**
  - O que traz: cabeçalho com unidade, médica, paciente e período; os dados do cadastro; a redução de peso e de IMC
    entre o primeiro e o último lançamento; o gráfico; a tabela de lançamentos.
  - Um botão chama `window.print()`. O CSS de `@media print` esconde a moldura e os botões, em A4 retrato.
  - O nome da unidade é uma constante do app.
- **Termo de consentimento:** texto curto, a revisar com a médica. Diz:
  - quais dados são guardados e para quê (acompanhar o tratamento);
  - quem vê (a médica e o próprio paciente);
  - que os acessos são registrados;
  - que o paciente pode pedir à médica a correção ou a exclusão de tudo.
- **Desenho Universal:**
  - Texto base de 16 px ou mais e contraste AA.
  - Alvos de toque grandes e rótulos sempre visíveis.
  - O gráfico nunca é a única fonte da informação: a tabela traz os mesmos números.
  - Datas em dd/mm/aaaa e números com vírgula.
  - A tela do paciente é pensada primeiro para o celular.
- **Produção:**
  - O `client.js` usa `import.meta.env.VITE_API_URL`, com `/api` como padrão para o dev server, e
    `withCredentials: true`.
  - Na Cloudflare, o front fica no **domínio próprio** (ex.: `celeno.<dominio>`), nunca no `*.pages.dev`, e a API em
    `api.<dominio>`. Os dois são o mesmo site, então o cookie `SameSite=Strict` segue nas chamadas.
  - O `CORS_ORIGINS` da API (que já existe, com credenciais) aponta para o front.

### Deploy no i3

- **Serviços systemd** com `Restart=always`, ligados no boot:
  - o Postgres, escutando só em localhost;
  - o `kratos serve`;
  - a `celeno-api` (uvicorn em `127.0.0.1:8000`, `ENVIRONMENT=prod`, `SHOW_DOCS=false`);
  - o `cloudflared` (`api.<dominio>` → `http://127.0.0.1:8000`).
- **A máquina:** fica num nobreak. Na BIOS, "ligar ao voltar a energia", para quando a queda durar mais que a
  bateria. Nenhuma porta aberta no roteador.
- **O domínio:** a compra fica para depois. Até lá, tudo é desenvolvido e testado local, e esta seção não bloqueia
  nada.
- **Backup:**
  - Um timer systemd diário roda `pg_dump` do `celeno` e do `celeno_kratos`, comprime e cifra (age).
  - O arquivo vai para fora da máquina, no Cloudflare R2 do plano grátis, via rclone. Ficam os 30 últimos.
  - A restauração é testada uma vez antes de levar à unidade.
- **Login no Cloudflare:** uma regra de rate limiting em `/auth/login`, se o plano grátis permitir.
- **Front:** o Cloudflare Pages publica do GitHub (`npm run build`, pasta `dist`), com `VITE_API_URL` configurado. A
  rota de SPA cai no `index.html`; confirmar isso no primeiro deploy.
- **Ordem:** o deploy é a última etapa. Tudo é desenvolvido e testado rodando local antes.

### Testes

- **API:**
  - o convite (vencido, usado, aceito, aceito de novo trocando senha e e-mail);
  - a autorização (paciente lendo outro paciente, paciente gravando, paciente nas rotas da médica);
  - o lançamento (data repetida, data futura, dose fora da caneta, caneta sem dose);
  - o IMC;
  - apagar o paciente (cascata e identidade);
  - o registro de acessos.
  - O `test_architecture.py`, o `test_exceptions.py` e o `test_services.py` seguem passando.
- **App:** `*.check.js` para as séries do gráfico, os formatos (número, data, IMC) e a redução no período.

## O que fica com quem constrói

- Os nomes de classe, de método e dos `errorCode` novos, desde que sigam as convenções.
- O layout das telas, dentro dos tokens de `_variables.scss` e do Desenho Universal acima.
- O texto final do termo de consentimento, que passa pela médica.
- O detalhe do comando que cria a médica e dos arquivos de systemd, rclone e cloudflared.
