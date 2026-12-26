# celeno-api

O acompanhamento dos pacientes em tratamento de perda de peso da Unidade de Saúde e Atenção de Saltinho.
A médica cadastra o paciente, lança o peso e a caneta com a dose a cada consulta, e o sistema calcula o
IMC. Ela convida o paciente por um link no WhatsApp, e ele passa a ver a própria evolução. Cada login e cada
leitura de ficha ficam registrados (LGPD). Médicos e pacientes deixam um feedback do sistema, que o admin
lê na aba Feedbacks. O nome homenageia Celso Celeno Porto.

O esqueleto veio do `no-prumo-api`: mesmas camadas, mesmas convenções. O design está em
[`docs/superpowers/specs/2026-12-23-celeno-acompanhamento-design.md`](docs/superpowers/specs/2026-12-23-celeno-acompanhamento-design.md).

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

Não há cadastro aberto. A conta do admin nasce por um comando, que pede a senha (8 caracteres ou mais) no
terminal:

```bash
uv run --env-file .env python -m app.cli create-admin --name "Fulano" --email fulano@example.com
```

O admin cadastra os médicos pela tela, na aba Médicos: cada um recebe um link de convite e cria a própria senha.

Com `ENVIRONMENT=local` e `LOCAL_USER_EMAIL`/`LOCAL_USER_PWD` no `.env`, o primeiro start já cria uma
médica com esse e-mail: dá para logar no front na hora.

## Pôr no ar

O front vai para a Cloudflare (`npm run deploy` no celeno-app). A API, o Kratos e o túnel rodam num servidor
de casa como serviços do usuário, sem root: um Cloudflare Tunnel leva `celeno-api.<domínio>` até a
`127.0.0.1:8000`, sem porta aberta no roteador. O `linger` sobe os serviços no boot, sem ninguém logado.

Uma vez só, no servidor, com o checkout em `~/projects/celeno-api`, o `uv`, o Kratos em `bin/` e o
`cloudflared` em `~/bin`. O primeiro script pede o `sudo` uma vez: cria os usuários e os bancos com senhas
sorteadas e escreve os `.env` de produção (600), sem mostrar nenhum segredo.

```bash
bash deploy/first-install.sh https://celeno.<domínio>
uv sync --frozen --no-dev
uv run --env-file .env alembic upgrade head
(set -a; . kratos/.env; set +a; ./bin/kratos migrate sql -e --yes -c kratos/kratos.yml)
mkdir -p ~/.config/systemd/user && cp deploy/celeno-*.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now celeno-kratos celeno-api
~/bin/cloudflared tunnel login          # autorize o domínio no navegador
~/bin/cloudflared tunnel create celeno
~/bin/cloudflared tunnel route dns celeno celeno-api.<domínio>
# escreva ~/.cloudflared/celeno.yml a partir de deploy/cloudflared.yml.example
systemctl --user enable --now celeno-tunnel
uv run --env-file .env python -m app.cli create-admin --name "Fulano" --email fulano@example.com
```

Uma versão nova:

```bash
git pull && uv sync --frozen --no-dev && uv run --env-file .env alembic upgrade head && systemctl --user restart celeno-api
```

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

## Fatia de exemplo: `POST /patients/{id}/follow-ups`

1. `api/patients.py` valida o corpo com `schemas/follow_up.py` (peso de 20 a 400, caneta e dose juntas) e
   chama `me.register_follow_up`.
2. `domain/reception.py` pede a fábrica de paciente ao `ClinicService`, e o `PatientEntity` confere que
   quem grava é a médica dele (`check_writer`).
3. `domain/clinic/patients.py` cria o lançamento: a caneta do catálogo diz se tem aquela dose
   (`PenEntity.check_dose`), e o lançamento copia a marca e a dose. O `FollowUpEntity` confere no `_check`
   que a data não é futura nem repetida.
4. `models/follow_up.py` grava a linha; o paciente devolve o lançamento com o `bmi`, calculado da altura
   dele; `api/camel.py` devolve tudo em camelCase.

Um erro de negócio pelo caminho (`PenDoseNotFound`, `FollowUpDateTaken`) vira
`{errorCode, message}` com o status que a própria exceção declara.

## O que foi deixado de fora de propósito

- **Prontuário, CID e catálogo de medicamentos** além das canetas.
- **Outros profissionais ou outras unidades:** só médicos, de uma unidade; o paciente é de quem o cadastrou.
- **O paciente lançando dados**, metas de peso, notificações, app nativo.
- **E-mail saindo do sistema:** o convite e a troca de senha vão por um link que a médica manda.
- **Integração com o e-SUS e PDF gerado no servidor:** o relatório é impresso pelo navegador.
- **Cadastro aberto:** o admin nasce pelo `python -m app.cli create-admin`, e os médicos pelo convite dele.
- **Paginação** nas listagens e na tela de acessos (os 200 últimos), marcada com `ponytail:`.
