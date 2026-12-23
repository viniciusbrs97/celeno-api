# Celeno: perfil, menu do usuário e ajustes de tela — design

Data: 2026-12-23. Abrange o celeno-api e o celeno-app. Continua o design
`2026-12-23-celeno-acompanhamento-design.md`, que segue valendo em tudo o que este não muda.

## Intenção

O autor abriu o sistema como médica e esbarrou em três coisas:

- clicar nas iniciais do cabeçalho desloga na hora, sem aviso;
- não há como ver a senha que se digita;
- não há onde mudar os próprios dados, nem o e-mail de login.

Uma passada por todas as telas, a 1100 e a 360 px, achou mais:

- no celular, a tabela de lançamentos da médica corta os botões Editar e Apagar;
- a tela de acessos no celular fica com uma palavra por linha (a página passa de 5000 px);
- o gráfico mostra o eixo e a legenda da dose quando nenhum lançamento teve caneta;
- a médica do `LOCAL_USER` se chama "you", sem ter onde corrigir;
- nada confirma que um salvamento deu certo;
- a lista de pacientes tem "1 de 1" como título;
- o login não diz o que fazer com a senha esquecida.

**Sucesso:** cada pessoa cuida do próprio acesso (e-mail e senha) sem depender de ninguém, sai do sistema de propósito,
e as telas se leem no celular.

## Objetivos

- **Menu do usuário.** As iniciais no cabeçalho abrem um menu com o nome e o e-mail, "Meu perfil" e "Sair".
- **Mostrar a senha.** Todo campo de senha (login, convite, perfil) ganha um botão "Mostrar"/"Ocultar".
- **Meu perfil** (`/perfil`, para a médica e para o paciente):
  - a médica muda o nome e o e-mail;
  - o paciente muda o e-mail; o nome aparece só para leitura, com "Para corrigir o nome, fale com a sua médica.";
  - os dois podem trocar a senha (opcional: nova e repetir);
  - salvar sempre pede a senha atual;
  - o e-mail novo do paciente vai também para a ficha dele.
- **Ajustes de tela:**
  - lançamentos e acessos viram cartões empilhados abaixo do breakpoint `mobile`, com os botões cabendo;
  - sem dose em nenhum lançamento, o gráfico não mostra o eixo nem a legenda da dose;
  - um aviso curto "Salvo." depois de salvar paciente, lançamento, caneta e perfil;
  - o título da lista é "Pacientes"; o "N de M" aparece só com filtro;
  - o login ganha "Paciente que esqueceu a senha: peça um link novo à sua médica.".

## Não objetivos

- E-mail de verificação ou de recuperação de senha: o sistema não manda e-mail.
- Foto de perfil.
- Registrar as trocas de dados na tela de acessos.
- Mudar o fluxo do convite: o link novo da médica continua trocando e-mail e senha.

## Anti-objetivos

- Trocar o e-mail ou a senha sem a senha atual: quem pega um computador logado não pode tomar a conta.
- O paciente mudar o próprio nome: o nome é o da ficha, que é da médica.
- A ficha do paciente e o login dele com e-mails diferentes depois de uma troca pelo perfil.
- Um salvamento deixar a pessoa deslogada ou com o login antigo.

## Abordagens

1. **Uma rota `PUT /users/me` que confere a senha atual no Kratos.** É a escolhida: usa o que já existe (o login
   pelo fluxo "api" e o PUT de identidade do admin) e não precisa de nada que o sistema não tem.
2. **Mudança de e-mail com confirmação por e-mail.** Descartada: o sistema não manda e-mail, e montar isso é outro
   projeto.
3. **Só a médica tem perfil; o paciente troca pelo link novo.** Descartada pelo autor: o paciente não conseguiria
   trocar a senha sozinho.

## Como (decidido)

- **API: `PUT /users/me`** com `{ name, email, currentPassword, newPassword }`:
  - `newPassword` é opcional (null mantém a senha);
  - confere a senha atual: um login no Kratos com o e-mail atual e `currentPassword`, e a sessão desse login
    encerrada na hora. Errada: `403 wrong-current-password` (403, não 401: quem errou a senha continua logado),
    com a frase "A senha atual não confere.";
  - o paciente não muda o nome: um `name` diferente do atual é `403 not-allowed`;
  - só o nome mudou: nada muda no Kratos e a sessão continua;
  - o e-mail ou a senha mudou: troca no Kratos pelo `set_credentials` que já existe, com a senha nova ou, sem ela, a atual. Ele encerra todas as
    sessões da identidade;
  - em seguida loga de novo com o e-mail e a senha resultantes e devolve o cookie de sessão novo, como o aceite do
    convite. Esse login não entra nos acessos;
  - o e-mail novo do paciente vai também para `patients.email`, na mesma transação;
  - devolve o mesmo corpo do `GET /users/me`.
- **Front:**
  - o menu fecha ao clicar fora e com Esc, e se usa pelo teclado;
  - o botão de mostrar a senha é um `button type="button"` com `aria-pressed`, dentro do campo;
  - o aviso "Salvo." usa o toast do SweetAlert, que já está no projeto;
  - os breakpoints vêm só de `_variables.scss`, como pede o CLAUDE.md do app.

## Marca no cabeçalho (pedido durante a execução)

O usuário mandou como o front e a marca vão ser:

```
Celeno
Medicina de Família · Dra. Fabíola
```

"O bullet ali é o perfil do médico que configura": a segunda linha sai do perfil da médica.

- A médica ganha no perfil o campo **Especialidade**, opcional, até 120 caracteres.
- A linha é "Especialidade · Nome". Sem especialidade, fica só o nome.
- O paciente vê a linha da médica dele. Ele não tem especialidade, e mandar uma dá `403 not-allowed`.
- O `GET /users/me` ganha `specialty`. Para o paciente, também `doctor: { name, specialty }`.
- A linha fica no cabeçalho de todas as páginas logadas.

Decisão minha: a especialidade é configurável, não fixa em "Medicina de Família". A frase fala do perfil, e outra
médica pode usar o sistema depois.

## Fica com quem constrói

- O desenho do menu e do perfil, dentro do design system.
- Onde fica o botão de mostrar a senha (um componente de campo de senha ou não).
- Os textos que este documento não fixa.
