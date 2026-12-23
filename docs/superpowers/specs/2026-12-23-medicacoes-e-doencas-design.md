# Celeno: medicações e doenças — design

Data: 2026-12-23. Abrange o celeno-api e o celeno-app, na branch `catalogos`, saída da `perfil` (que ainda não foi
para a `main`). Continua os designs `2026-12-23-celeno-acompanhamento-design.md` e
`2026-12-23-perfil-e-ajustes-design.md`, que seguem valendo em tudo o que este não muda.

## Intenção

O usuário quer "dar uma encorpada no projeto" e padronizar o cadastro do paciente. Hoje, "Doenças pré-existentes" e
"Medicações em uso" são texto livre, uma por linha. Cada médica escreve de um jeito, e a mesma doença aparece com
nomes diferentes.

Com este design, as duas passam a ser escolhidas de listas que a médica mantém:

- **Medicações**, com duas categorias: as **canetas** de hoje e as **gerais** (nome comercial, via de administração,
  concentrações);
- **Doenças**, com o **CID** e o nome. A lista já vem com as comuns no acompanhamento de peso.

**Sucesso:** ao cadastrar um paciente, a médica escolhe as doenças e as medicações das listas, e toda ficha mostra a
mesma doença do mesmo jeito ("E66 · Obesidade").

## Objetivos

- **Aba Medicações**, no lugar de "Canetas", com duas categorias:
  - **Canetas:** como hoje, marca e doses em mg. A via é sempre subcutânea e não aparece na tela.
  - **Gerais:** nome comercial, via, unidade e concentrações.
- **Aba Doenças:** uma tabela com CID e nome, que já vem com as doenças comuns.
- **Cadastro do paciente:**
  - "Doenças pré-existentes" e "Medicações em uso" são escolhidas das listas, várias de cada, com busca;
  - as medicações em uso vêm das duas categorias, só o medicamento, sem dose;
  - quando ela não acha o que procura, a busca diz "Não achou? Cadastre na aba Doenças." (ou Medicações).
- **Leitura da ficha e relatório impresso:**
  - as doenças aparecem como "E66 · Obesidade";
  - as medicações aparecem pelo nome; a caneta leva "(caneta)" e a geral, a via, como "Rybelsus (oral, comprimidos)".
- **Editar** uma doença ou medicação muda o nome em todas as fichas.
- **Apagar** uma doença ou medicação que está na ficha de algum paciente é recusado, com "Está na ficha de N
  pacientes.". Uma caneta que só aparece em lançamentos pode ser apagada, como hoje: o lançamento guarda uma cópia.

## Não objetivos

- A tabela inteira do CID-10. A médica cadastra o que usa.
- Dose ou posologia nas medicações em uso. A dose do dia continua só no lançamento, e só da caneta.
- Medicação geral no lançamento. O lançamento e o gráfico continuam com a caneta e a dose em mg, sem mudança.
- O paciente vendo ou mexendo nas listas. Ele só vê, na própria ficha, as doenças e medicações dele.
- Cadastrar doença ou medicação de dentro do cadastro do paciente. Ela cadastra nas abas.
- Alertas de interação ou contraindicação.

## Anti-objetivos

- **A ficha divergir da lista:** um nome editado na lista e a ficha mostrando o antigo.
- **Uma ficha perder uma doença ou medicação sem aviso** porque alguém a apagou da lista.
- **Os lançamentos e o gráfico mudarem:** nem o comportamento, nem o que já foi lançado (a cópia da marca e da dose).
- **Um nome ou CID repetido nas listas**, que é justamente a bagunça que se quer evitar.

## Abordagens

Como a ficha guarda o que foi escolhido:

1. **A ficha aponta para as listas, por tabelas de ligação (escolhida).** Editar o nome muda em todo lugar, e apagar o
   que está em uso é barrado pelo banco (chave estrangeira com `RESTRICT`), não só pelo código.
2. **A ficha guarda uma cópia do texto escolhido.** É mais simples, mas editar não chega às fichas, e a lista e as
   fichas se afastam. Vai contra o motivo de padronizar.
3. **A ficha guarda os IDs num campo só (array).** Não precisa de tabela de ligação, mas o banco não garante que o ID
   existe, e a regra de apagar fica só no código.

A escolha foi minha: o usuário fala do resultado e deixou o como comigo.

Como guardar as duas categorias de medicação: **uma tabela `medications` com a coluna `category`** (decisão minha).
Duas tabelas pediriam duas ligações com a ficha para "medicações em uso". Para a médica, isso não muda nada.

## Como (decidido)

**As listas são da clínica, não de cada médica**, como as canetas hoje (que não têm `doctor_id`). Há uma médica só
por enquanto, e a migração que traz as doenças comuns só funciona com uma lista compartilhada.

### Medicações

- **Tabela `medications`:** troca a `pens`.
  - `category`: `'pen'` ou `'general'`;
  - `name`: o nome comercial ou a marca, até 100 caracteres.
    - É único ignorando maiúsculas **junto com a via** (decisão minha): "Novalgina" em gotas e em comprimidos são duas
      medicações, e a tela as separa pela via.
    - O mesmo nome e a mesma via dão 409 com "Esse nome já está na lista.". Uma geral subcutânea com o nome de uma
      caneta conta como repetida.
  - `route`: a via;
  - `unit`: a unidade. É nula quando não há concentrações;
  - `concentrations`: uma lista de números maiores que zero, com até 2 casas, sem repetir e guardada em ordem
    crescente.
- **Vias** (o código entre parênteses é o valor na API e no banco):
  - Subcutânea (`subcutaneous`);
  - Oral, gotas (`oral_drops`) e Oral, comprimidos (`oral_tablets`);
  - Intramuscular (`intramuscular`), Transdérmica (`transdermal`) e Sublingual (`sublingual`);
  - Intravenosa (`intravenous`) e Tópica (`topical`).
- **Unidades:** `mg`, `mcg`, `mg/mL`, `UI`, `mcg/h` e `%`.
- **Caneta:** o servidor grava `route = 'subcutaneous'` e `unit = 'mg'`, venha o que vier. As concentrações seguem o
  limite de hoje, de 0 a 50 mg.
- **Geral:**
  - a via é obrigatória;
  - as concentrações podem faltar (decisão minha): uma pomada ou um comprimido de uma dose só não precisa delas. A
    lista e a ficha mostram "—";
  - a unidade é obrigatória quando há concentrações, e nula quando não há;
  - as concentrações vão até 99999,99.
- **A caneta precisa de ao menos uma dose,** como hoje: o lançamento escolhe uma.
- **Migração:** cria `medications`, copia cada `pens` como `category = 'pen'` (com `doses_mg` em `concentrations`) e
  apaga `pens`. Os lançamentos não mudam: guardam a marca e a dose como texto e número.
- **API:** `/medications` substitui `/pens`, com `GET` (lista), `POST`, `PUT /{id}` e `DELETE /{id}`, só para a
  médica.
  - Corpo: `{ category, name, route, unit, concentrations }`.
  - O lançamento continua com `penId` e `doseMg`. Agora `penId` é o id de uma medicação da categoria caneta; uma geral
    dá 422 `not-a-pen`.

### Doenças

- **Tabela `diseases`:** `cid` e `name`.
  - `cid` é aparado, vai em maiúsculas e segue o padrão `^[A-Z][0-9]{2}(\.[0-9]{1,2})?$`. Fora dele, 422
    `invalid-cid`. O CID é único; repetido dá 409 com "Esse CID já está na lista.".
  - `name` tem de 1 a 255 caracteres e também é único, ignorando maiúsculas (decisão minha, pelo anti-objetivo do nome
    repetido). Repetido dá 409 com "Esse nome já está na lista.".
- **API:** `/diseases`, com `GET`, `POST`, `PUT /{id}` e `DELETE /{id}`, só para a médica, e corpo `{ cid, name }`.
- **As comuns**, gravadas pela migração que cria a tabela, para chegarem também ao servidor (lista escolhida por mim;
  a médica edita à vontade):

  | CID | Nome |
  |-----|------|
  | E66 | Obesidade |
  | E11 | Diabetes mellitus tipo 2 |
  | I10 | Hipertensão arterial essencial |
  | E78 | Dislipidemia |
  | K76.0 | Esteatose hepática |
  | G47.3 | Apneia do sono |
  | E03.9 | Hipotireoidismo |
  | E28.2 | Síndrome dos ovários policísticos |
  | K21 | Doença do refluxo gastroesofágico |
  | F32 | Depressão |
  | F41 | Ansiedade |
  | M17 | Artrose do joelho |

### Ficha do paciente

- **Ligações:** `patient_diseases (patient_id, disease_id)` e `patient_medications (patient_id, medication_id)`.
  - A chave primária é o par.
  - Apagar o paciente leva as ligações junto (`CASCADE`). Apagar da lista o que está em uso é barrado (`RESTRICT`),
    e a API responde 409 `in-use`, com a contagem no corpo para a frase "Está na ficha de N pacientes.".
- **Saem `patients.conditions` e `patients.medications`.** O sistema não está no ar, então nenhum dado real se perde;
  os pacientes de teste locais perdem essas linhas.
- **Entrada do paciente (`POST` e `PUT`):** `diseaseIds` e `medicationIds`, listas de ids. Um id que não existe dá 422
  `unknown-disease` ou `unknown-medication`. Ids repetidos contam uma vez.
- **Saída (o `GET` do paciente, para a médica e para o próprio paciente):**
  - `diseases: [{ id, cid, name }]`, ordenadas pelo CID;
  - `medications: [{ id, name, category, route }]`, ordenadas pelo nome.
- **Auditoria:** editar o paciente continua sendo o único jeito de mudar as escolhas; nada muda no registro de
  acessos.

### Front

- **Navegação:** Pacientes, Medicações, Doenças e Acessos. As rotas são `/medicacoes` e `/doencas`; a `/canetas` sai.
- **Medicações:**
  - uma página com as duas categorias, separadas;
  - o formulário tem a categoria, e a via e a unidade só aparecem para "Geral";
  - as concentrações se digitam como as doses de hoje ("0,25; 0,5; 1").
- **Doenças:** uma tabela com CID e nome, um filtro por CID ou nome, sem ligar para acento, e o formulário com os dois
  campos.
- **Cadastro do paciente:**
  - dois campos de escolha múltipla com busca, que mostram as escolhas como etiquetas removíveis;
  - a doença aparece como "E66 · Obesidade" e a medicação pelo nome, com "(caneta)" ou a via.
- **Textos novos:**
  - "Esse nome já está na lista.";
  - "Esse CID já está na lista.";
  - "O CID vai como no CID-10: uma letra e dois números, como E66 ou K76.0.";
  - "Está na ficha de N pacientes.";
  - "Não achou? Cadastre na aba Doenças." e "Não achou? Cadastre na aba Medicações.".
- **No celular:** as listas viram cartões, como os lançamentos.

## Fica com quem constrói

- O desenho das páginas Medicações e Doenças, dentro do design system.
- O componente de escolha múltipla com busca: um componente próprio ou um que o Vuetify já instalado ofereça, desde
  que funcione pelo teclado e a 360 px.
- Os nomes internos (entidades, fábricas, arquivos), seguindo as camadas do CLAUDE.MD.
- Os textos que este documento não fixa.
