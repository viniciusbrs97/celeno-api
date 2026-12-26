# Celeno: o feedback de quem usa — design

Data: 2026-12-26. Abrange o celeno-api e o celeno-app, na branch `feedback`, saída da `main` (já no ar). Continua os
designs anteriores de `docs/superpowers/specs/`, que seguem valendo em tudo o que este não muda.

## Intenção

O usuário quer "um campo no front, 'nos deixe um feedback?'" para colher evidências: a alternativa III do roteiro da
Atividade Extensionista II pede o feedback das pessoas que usaram o sistema, com prints. Ele escolheu o feedback
**dentro do Celeno** (e não um Google Forms) e quer, como admin, "ver os feedback dos usuário seja um médico ou um
paciente".

**Sucesso:** a médica e os pacientes deixam a opinião em poucos toques, e o admin tira o print de uma tela com nome,
perfil, nota, comentário, data e hora.

## Objetivos

- Médico e paciente mandam um feedback: uma nota de 1 a 5 e, se quiserem, um comentário. Podem mandar mais de um.
- O admin vê todos os feedbacks numa aba própria, do mais novo para o mais antigo, com a média das notas.

## Não objetivos

- O admin mandando feedback, o médico lendo feedback, responder, editar ou apagar um feedback.
- Feedback anônimo: a evidência precisa do nome de quem mandou.
- Paginação: a lista mostra os 200 mais novos, como a tela de acessos (`ponytail:`).

## Anti-objetivos

- Dado de saúde chegando ao admin: o campo avisa para não falar da saúde (o admin não vê nada clínico).
- Comentário em log de aplicação.
- Feedback que sobrevive ao seu autor: apagar o paciente (ou o médico) apaga os feedbacks dele (LGPD).

## Abordagens

- **A. Feedback dentro do Celeno** (escolhida pelo usuário): tabela, duas rotas e duas telas. A evidência sai do
  próprio sistema, como a tela de acessos, e nada vai para terceiros.
- **B. Link para um Google Forms:** minutos de trabalho e aceito pelo roteiro, mas as respostas ficam no Google, sem
  ligação com a conta de quem respondeu, e o usuário mantém o formulário.

## Design

**API**

- Tabela `feedbacks`: `id`, `user_id` (FK `users.id`, `ON DELETE CASCADE`), `rating` (1 a 5, check no banco),
  `comment` (até 1000 caracteres, nulo quando vazio), `created_at`. Migração `0006`.
- `POST /feedbacks` `{rating, comment?}` → 201. Só médico e paciente; o admin leva 403. O comentário chega aparado, e
  só espaços vira nulo.
- `GET /feedbacks` → só o admin; os 200 mais novos, cada um com `name` e `role` do autor, `rating`, `comment` e
  `createdAt`.

**Front**

- O menu do avatar ganha "Deixar um feedback" para médico e paciente, que leva à página `/feedback`: "Nos deixe um
  feedback". Nota em cinco botões grandes (1 a 5, com as palavras de Ruim a Ótimo), comentário opcional com o aviso
  "Conte como foi usar o Celeno. Não precisa falar da sua saúde.", e Enviar. Depois de enviar: "Obrigado pelo
  feedback!" e volta para a tela inicial.
- O admin ganha a aba **Feedbacks** (`/feedbacks`), ao lado de Médicos: uma linha com a média ("Média 4,6 de 5 em 12
  feedbacks") e a lista em `table cards` com Data e hora, Nome, Perfil, Nota e Comentário. Sem feedback: "Nenhum
  feedback ainda.".

## Decisões minhas (para o usuário conferir)

- Nota obrigatória e comentário opcional: um toque já conta.
- Cinco botões com palavras (Ruim, Regular, Bom, Muito bom, Ótimo) em vez de estrelas: mais fácil de tocar e de ler
  (Desenho Universal).
- Uma página própria em vez de uma janela: dá para usar no celular sem rolar dentro de um pop-up.
- A lista mostra o nome atual do autor, não o da época do feedback.

## O que fica com o construtor

O contexto do domínio onde o feedback mora, os nomes das classes e dos códigos de erro, seguindo o `CLAUDE.MD` e o
`tests/test_architecture.py`.
