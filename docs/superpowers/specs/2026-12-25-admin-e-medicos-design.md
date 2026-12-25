# Celeno: o admin e os médicos — design

Data: 2026-12-25. Abrange o celeno-api e o celeno-app, na branch `admin`, saída da `main` (que já tem as rodadas do
perfil e das medicações e doenças). Continua os designs anteriores de `docs/superpowers/specs/`, que seguem valendo
em tudo o que este não muda.

## Intenção

Antes do deploy, o usuário quer um terceiro perfil, o **admin**: "ele que vai subir a primeira vez e ele me permite
adicionar o perfil do médico que vai ter acesso ao sistema". Hoje a conta da médica nasce de um comando no servidor
(`create-doctor`), que pede a senha dela a quem roda o comando.

Hoje há um médico só, mas "futuramente podemos ter vários": o sistema já fica pronto para vários. O médico recebe o
acesso por **link de convite** ("com toda certeza"), como o paciente, e cria a própria senha.

**Sucesso:** na instalação, o admin nasce pelo comando. Ele entra, cadastra a Dra. Fabíola e manda o link a ela. Ela
cria a senha e cai direto nos Pacientes. Um segundo médico, cadastrado do mesmo jeito, não vê nada dos pacientes da
primeira, nem os acessos deles.

## Objetivos

- **Perfil admin**, criado pelo comando `python -m app.cli create-admin --name NOME --email EMAIL`, que pede a senha
  duas vezes, como o de hoje. Ele substitui o `create-doctor`.
- **Aba Médicos**, só do admin:
  - a lista dos médicos, com nome, e-mail e situação;
  - cadastrar um médico (nome e e-mail), o que gera o link de convite;
  - gerar um link novo;
  - remover um médico.
- **Convite do médico:** um link de uso único, que vale `INVITE_DAYS` (7 dias), mostrado uma vez só; guarda-se só o
  hash. Na página do link, o médico cria a senha e entra logado.
- **Vários médicos:** cada médico vê só os próprios pacientes (já é assim) e, na aba Acessos, só os acessos que dizem
  respeito a ele e aos pacientes dele.

## Não objetivos

- Desativar um médico que tem pacientes, ou passar os pacientes dele para outro médico. Fica para quando houver um
  segundo médico de verdade.
- O admin editar o nome ou o e-mail de um médico. O médico edita os dele no Perfil. Um e-mail errado num convite
  pendente se resolve removendo e cadastrando de novo.
- Vários admins pela tela. Se precisar de outro, o comando cria.
- Mandar e-mail. O sistema continua sem envio de e-mail.
- Listas de Medicações e Doenças por médico. Elas seguem sendo uma lista única da unidade, que qualquer médico edita.

## Anti-objetivos

- O admin ver qualquer dado clínico: pacientes, lançamentos, relatórios, acessos.
- O admin escolher ou conhecer a senha de um médico.
- Um médico ver pacientes, fichas ou acessos de outro.

## Abordagens

- **A) Link de convite (escolhida pelo usuário).** O admin cadastra nome e e-mail e recebe um link de uso único para
  mandar. O médico abre e cria a senha. Um link novo também é o jeito de recuperar uma senha esquecida, já que não há
  e-mail. Custa uma tela de aceite própria para o médico.
- **B) Senha inicial pelo admin.** Era o menor trabalho (a criação da conta de médico já existe), mas o admin conhece a
  senha até o médico trocar, nada obriga a troca, e nesse meio-tempo o admin entra como o médico e vê os pacientes.
  Descartada por isso.
- Fora da mesa: o fluxo de recuperação do próprio Kratos (pede telas do Kratos, que o projeto não usa: só a API fala
  com ele) e o convite por e-mail (pede um serviço de e-mail).

Onde o convite do médico mora (escolha minha): o médico vira uma linha em `users` **no momento do convite**, ainda sem
identidade no Kratos, com o convite nas colunas dessa linha. A alternativa era uma tabela só de convites; a escolhida
deixa a lista de médicos numa consulta só e já reserva o e-mail desde o convite, então um paciente não pode ser
convidado com o e-mail de um médico pendente.

O contrário não vale, e fica assim (escolha minha): o cadastro do médico confere só os usuários, não os e-mails das
fichas. Um paciente com convite pendente ainda não é usuário; se um médico for cadastrado com o mesmo e-mail, o aceite
do paciente é recusado com a mensagem de e-mail já cadastrado que já existe, e a médica corrige o e-mail da ficha. É
um caso raro, e a recusa diz o que fazer.

## Como (decidido)

### Perfis e banco

- `users.role` aceita `admin`, `doctor` e `patient`.
- `users.auth_id` passa a aceitar nulo. Nulo quer dizer médico convidado que ainda não aceitou: ele não tem identidade
  no Kratos, então não consegue entrar.
- `users` ganha `invite_token_hash` (único) e `invite_expires_at`, com o mesmo hash do convite do paciente.
- Uma migração nova (0005) faz as três mudanças. Os usuários que já existem não mudam.
- O comando `create-admin` substitui o `create-doctor`. O README troca o passo "criar a médica pelo comando" por
  "criar o admin pelo comando; o admin cadastra os médicos pela tela".
- Em `ENVIRONMENT=local`, o `LOCAL_USER_EMAIL` continua criando um **médico** no primeiro start, por conveniência de
  desenvolvimento (escolha minha). Um admin local se cria pelo comando.

### Situação de um médico

- **Convite pendente:** sem identidade e com o link dentro da validade.
- **Convite vencido:** sem identidade e com o link vencido. O admin gera um novo.
- **Ativo:** tem identidade.

### API do admin

Todas as rotas abaixo são só do admin; qualquer outro perfil recebe 403 (`not-allowed`), como as rotas da médica fazem
hoje com quem não é médica.

- `GET /doctors`: os médicos (nunca admins nem pacientes), em ordem de nome, cada um com id, nome, e-mail, situação e,
  se pendente ou vencido, a validade do link.
- `POST /doctors` com nome e e-mail: cria o médico pendente e o convite. Devolve o médico, o link e a validade. Um
  e-mail que já é de qualquer usuário é recusado como hoje (`email-already-registered`).
- `POST /doctors/{id}/invite`: um link novo, que substitui o anterior.
  - Para um médico pendente ou vencido, serve para criar o acesso.
  - Para um médico ativo, o link troca a senha dele e encerra as sessões abertas. É o "esqueci a senha".
- `DELETE /doctors/{id}`:
  - recusado com 409 quando o médico tem pacientes, com a quantidade nos detalhes da resposta (o mesmo padrão do
    `in-use`, com código próprio);
  - sem pacientes, apaga o médico; se ele é ativo, apaga também a identidade no Kratos, como já se faz com o paciente.
- Um id que não é de médico dá 404 (`doctor-not-found`).

As rotas de pacientes, lançamentos, medicações, doenças e acessos continuam só do médico, então o admin recebe 403
nelas sem mudança. Perfil e logout valem para os três perfis.

### Convite do médico (rotas públicas)

- O link é `{FRONT_URL}/convite-medico/{token}`, separado do link do paciente.
- `GET /doctor-invites/{token}`: devolve só o tratamento e o primeiro nome ("Dra. Fabíola"), nunca o nome completo nem
  o e-mail, porque o link pode ter sido encaminhado.
- `POST /doctor-invites/{token}` com a senha:
  - médico pendente: cria a identidade, grava o `auth_id` e apaga o convite;
  - médico ativo: troca a senha, encerra as sessões antigas e apaga o convite;
  - nos dois casos, devolve o médico já logado (o cookie de sessão), como o aceite do paciente.
- Link desconhecido, usado ou vencido: a mesma resposta do convite do paciente (`invite-not-found`, 404).
- A senha segue o mínimo de hoje (8 caracteres).

### Acessos com vários médicos

O médico vê só as linhas que dizem respeito a ele:

- os próprios logins;
- os logins das contas dos pacientes dele;
- as aberturas das fichas dos pacientes dele, por quem for (ele ou o próprio paciente).

O limite de linhas e a ordem continuam como hoje. Os logins do admin ficam gravados, mas nenhuma tela os mostra.

### Front

- **Depois do login:** o admin vai para `/medicos`; médico e paciente, como hoje.
- **Rotas:** `/medicos` é só do admin. O admin que abre uma rota de médico volta para `/medicos`; o médico que abre
  `/medicos` volta para a home dele.
- **Abas:** o admin vê só "Médicos". O médico continua com Pacientes, Medicações, Doenças e Acessos.
- **Linha da marca:** para o admin, só o slogan, "Medicina de Família", sem o ponto e sem nome (escolha minha).
- **Página Médicos** (textos sugeridos, escolha minha; quem constrói pode ajustar a redação):
  - formulário "Cadastrar médico" com **Nome** (dica: "Como vai aparecer no sistema, com Dr. ou Dra.: Dra. Fabíola
    Souza") e **E-mail**;
  - depois de cadastrar ou gerar um link novo, um painel com o link, "Copiar", "Mandar pelo WhatsApp" e "Vale até
    dd/mm/aaaa hh:mm", como o painel do convite do paciente. A mensagem do WhatsApp: "Olá, Dra. Fabíola! Este é o seu
    link para entrar no Celeno: <link>";
  - a tabela: Nome, E-mail, Situação ("Convite pendente", "Convite vencido" ou "Ativo") e as ações "Novo link" e
    "Remover";
  - "Novo link" para um médico ativo pede confirmação antes: "O link novo troca a senha de Dra. Fabíola. Seguir?";
  - "Remover" pede confirmação. Se o médico tem pacientes, a recusa diz quantos.
- **Página do convite do médico** (`/convite-medico/:token`): "Olá, Dra. Fabíola", "Crie sua senha para entrar no
  Celeno.", os campos de senha e repetição (com o botão de ver a senha, que já existe) e o botão "Criar meu acesso". Sem
  o termo de consentimento do paciente. Ao criar, entra logado nos Pacientes. Link inválido: a mesma mensagem do
  convite do paciente.
- Funciona a 1100 e a 360 px, como o resto.

### Limite conhecido

Quem gera o link pode, em tese, abri-lo antes do médico e criar a senha. Quando o link é de um médico ativo, o médico
percebe, porque a senha dele deixa de valer. É o mesmo limite que o convite do paciente já tem com a médica. Quem tem
acesso ao servidor lê o banco de qualquer jeito, então o admin não ganha com isso nada que já não tivesse.

## Fica com quem constrói

- Se a página do convite do médico reaproveita o componente do convite do paciente ou é uma página própria.
- Onde mora o hash do convite, para servir aos dois convites.
- Os nomes dos códigos de erro novos, além dos citados.
- Se o `create_doctor` do `reception` some ou fica para os testes.
- Os textos exatos, dentro do tom dos que já existem.
