# CONTRATO.md: Avante Entregas

Fonte única de verdade para todos os bots. **Leia antes de começar. Não mude nomes, colunas ou status por conta própria.** Se precisar de uma mudança, edite este arquivo primeiro e registre em "Histórico".

> Se o bot de backend já criou algo diferente, ajuste este arquivo para refletir o que existe no banco e avise os outros bots.

## 1. Papéis

| Papel | Valor em `perfis.papel` | O que faz |
|---|---|---|
| Loja | `loja` | Cria entregas, acompanha status, cancela |
| Entregador | `entregador` | Vê entregas pendentes, aceita, coleta, conclui |

## 2. Tabelas

### `perfis`
| Coluna | Tipo | Notas |
|---|---|---|
| id | uuid (PK) | = `auth.users.id` |
| papel | text | `loja` ou `entregador` |
| nome | text | nome da loja ou do entregador |
| telefone | text | com DDD, só números |
| criado_em | timestamptz | default `now()` |

### `entregas`
| Coluna | Tipo | Notas |
|---|---|---|
| id | uuid (PK) | default `gen_random_uuid()` |
| loja_id | uuid | FK `perfis.id` (papel `loja`) |
| entregador_id | uuid null | FK `perfis.id` (papel `entregador`), preenchido ao aceitar |
| cliente_nome | text | |
| cliente_telefone | text | |
| endereco | text | endereço de entrega |
| descricao | text | itens ou observações |
| valor_pedido | numeric(10,2) | |
| taxa_entrega | numeric(10,2) | |
| status | text | ver seção 3 |
| criado_em | timestamptz | default `now()` |
| aceito_em | timestamptz null | |
| coletado_em | timestamptz null | |
| concluido_em | timestamptz null | |
| cancelado_em | timestamptz null | |

## 3. Status e transições

Valores permitidos em `entregas.status` (exatamente assim, minúsculos, sem acento):

`pendente`  `aceita`  `coletada`  `concluida`
`pendente` ou `aceita`  `cancelada`

| De | Para | Quem pode |
|---|---|---|
| pendente | aceita | entregador |
| aceita | coletada | entregador da entrega |
| coletada | concluida | entregador da entrega |
| pendente, aceita | cancelada | loja dona da entrega |

Nenhuma outra transição é permitida.

## 4. Funções (RPC)

O frontend **só muda status chamando estas funções**, nunca com `update` direto na tabela.

| Função | Parâmetros | Quem chama | Efeito |
|---|---|---|---|
| `criar_entrega` | cliente_nome, cliente_telefone, endereco, descricao, valor_pedido, taxa_entrega | loja | cria com status `pendente` e `loja_id = auth.uid()` |
| `aceitar_entrega` | entrega_id | entregador | `pendente`  `aceita`, define `entregador_id = auth.uid()` (falha se já foi aceita) |
| `coletar_entrega` | entrega_id | entregador | `aceita`  `coletada` |
| `concluir_entrega` | entrega_id | entregador | `coletada`  `concluida` |
| `cancelar_entrega` | entrega_id | loja | `pendente`/`aceita`  `cancelada` |

Todas retornam a linha atualizada de `entregas` ou erro com mensagem clara em português.

## 5. Regras de acesso (RLS)

- `perfis`: cada usuário lê e edita só o próprio perfil. Loja pode ler nome e telefone do entregador da sua entrega, e o entregador pode ler os da loja.
- `entregas`:
  - Loja: lê só as entregas com `loja_id = auth.uid()`.
  - Entregador: lê as entregas `pendente` (para escolher) e as que têm `entregador_id = auth.uid()`.
  - Nenhum `insert`/`update`/`delete` direto: tudo passa pelas funções da seção 4.
- No frontend usar **somente a anon key**. A `service_role` nunca vai para o código.

## 6. Tempo real

Realtime ligado na tabela `entregas`.
- Entregador escuta `INSERT` e `UPDATE` (pedidos novos e mudanças de status).
- Loja escuta `UPDATE` das suas entregas.

## 7. Arquivos e donos

Cada bot mexe **só nos seus arquivos**.

| Arquivo | Dono | Conteúdo |
|---|---|---|
| `sql/01_schema.sql` | backend | tabelas e constraints |
| `sql/02_rpc.sql` | backend | funções da seção 4 |
| `sql/03_rls.sql` | backend | políticas da seção 5 |
| `sql/04_seed.sql` | backend | dados de teste |
| `index.html` | frontend | login e painel da loja |
| `entregador.html` | app do entregador | tela do entregador |
| `config.js` | frontend | `SUPABASE_URL` e `SUPABASE_ANON_KEY` (compartilhado) |
| `notificacoes/` | notificações | integração com o Hermes/WhatsApp |
| `CONTRATO.md` | quem alterar registra no histórico | este arquivo |

## 8. Convenções

- Idioma: nomes de tabelas, colunas, funções e status em português, `snake_case`, sem acento.
- Datas em `timestamptz` (UTC no banco, exibir em America/Fortaleza).
- Valores em reais, `numeric(10,2)`.
- Telefones só números com DDD (ex.: `86999999999`).

## 9. Histórico de mudanças

| Data | Quem | Mudança |
|---|---|---|
| 2026-12-12 | criação | versão inicial |
