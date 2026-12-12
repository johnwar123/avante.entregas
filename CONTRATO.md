# CONTRATO.md: Avante Entregas

Fonte única de verdade para todos os bots. **Leia antes de começar. Não mude nomes, colunas ou status por conta própria.** Se precisar de uma mudança, edite este arquivo primeiro e registre em "Histórico".

> A migração `supabase/migrations/001_initial_schema.sql` é a fonte da verdade. Este contrato espelha o que está nela. Não remova: `admin`, `saldo_creditos`, `comissao_app`, `valor_corrida`, `aceitar_entrega` nem `atualizar_status_entrega`.

## 1. Papéis

| Papel | Valor em `perfis.tipo` | O que faz |
|---|---|---|
| Loja | `loja` | Cria entregas, acompanha status, cancela |
| Entregador | `entregador` | Vê corridas disponíveis, aceita, coleta, conclui |
| Admin | `admin` | Vê todas as entregas e usuários, altera qualquer status |

## 2. Tabelas

### `perfis`
| Coluna | Tipo | Notas |
|---|---|---|
| id | uuid (PK) | = `auth.users.id` |
| nome | text not null | nome da loja ou do entregador |
| email | text not null unique | |
| telefone | text | com DDD |
| tipo | text not null | `loja` \| `entregador` \| `admin`, default `loja` |
| saldo_creditos | numeric(12,2) not null default 0 | crédito do entregador para pagar comissão |
| criado_em | timestamptz not null default now() | |

### `entregas`
| Coluna | Tipo | Notas |
|---|---|---|
| id | bigint identity PK | |
| loja_id | uuid not null FK perfis.id | |
| entregador_id | uuid FK perfis.id | preenchido ao aceitar |
| endereco_coleta | text not null | |
| endereco_entrega | text not null | |
| valor_corrida | numeric(12,2) not null check >= 0 | |
| comissao_app | numeric(12,2) not null default 0 | 10% de valor_corrida (trigger) |
| status | text not null | `pendente` \| `aceita` \| `coletada` \| `concluida` \| `cancelada`, default `pendente` |
| criado_em | timestamptz not null default now() | |

Índices: `entregas(loja_id)`, `entregas(entregador_id)`, `entregas(status)`, `entregas(criado_em)`.

### `codigos_login`
| Coluna | Tipo | Notas |
|---|---|---|
| id | uuid PK | default gen_random_uuid() |
| telefone | text not null | telefone com DDD |
| telefone_normalizado | text not null | apenas dígitos, índice único |
| codigo_hash | text not null | hash do código de 6 dígitos |
| codigo_salt | text not null | salt do hash |
| tentativas_solicitacao | integer not null default 0 | |
| tentativas_verificacao | integer not null default 0 | |
| enviado | boolean not null default false | |
| usado | boolean not null default false | |
| expira_em | timestamptz not null | |
| criado_em | timestamptz not null default now() | |

Índices: `codigos_login(telefone_normalizado, criado_em)`, `codigos_login(enviado, expira_em)`.
RLS: ativado, política `codigos_login_service_role_only` — somente `service_role` acessa (for all).

## 3. Status e transições

Valores permitidos em `entregas.status` (exatamente assim, minúsculos, sem acento):

`pendente`  `aceita`  `coletada`  `concluida`  `cancelada`

| De | Para | Quem pode |
|---|---|---|
| pendente | cancelada | loja dona da entrega |
| aceita | coletada | entregador da corrida |
| coletada | concluida | entregador da corrida |
| qualquer | qualquer | admin |

Nenhuma outra transição é permitida.

## 4. Funções (RPC)

O frontend muda status **somente** chamando estas funções, nunca `update` direto na tabela.

| Função | Parâmetros | Quem chama | Efeito |
|---|---|---|---|
| `aceitar_entrega` | p_id bigint | entregador | `pendente`  `aceita`, define `entregador_id = auth.uid()`, débita comissão do saldo (falha se entrega não for pendente, entregador já tiver corrida em andamento ou saldo insuficiente) |
| `atualizar_status_entrega` | p_id bigint, p_status text | loja / entregador / admin | transições válidas conforme seção 3; ao concluir (`concluida`), repassa a comissão ao entregador |

Todas lançam exceção com mensagem clara em português em caso de falha.

## 5. Trigger

`trg_entregas_calc_comissao` — `before insert` em `public.entregas`, chama `public.calc_comissao_app()`: `comissao_app = round(valor_corrida * 0.10, 2)`.

## 6. Regras de acesso (RLS)

Ambas as tabelas com RLS ativo.

`perfis`:
- todo usuário autenticado lê seu próprio perfil (`auth.uid() = id`)
- admin lê tudo
- admin insere/atualiza qualquer perfil

`entregas`:
- admin lê tudo
- loja lê as entregas com `loja_id = auth.uid()`
- entregador lê as entregas com `entregador_id = auth.uid()`
- loja insere suas próprias entregas (`loja_id = auth.uid()`)
- loja cancela (`status = 'cancelada'`) apenas suas entregas `pendente`
- entregador aceita/coleta/conclui apenas suas entregas (`entregador_id = auth.uid()`)
- admin atualiza/deleta qualquer linha

No frontend usar **somente a anon key**. A `service_role` nunca vai para o código.

## 7. Tempo real

Canal `entregas-rt` com `postgres_changes` na tabela `public.entregas`. Consumido pelo frontend via `escutarEntregas()`. Habilitar Realtime no dashboard do Supabase para a tabela `entregas`.

## 8. Arquivos e donos

Cada bot mexe **só nos seus arquivos**.

| Arquivo | Dono | Conteúdo |
|---|---|---|
| `supabase/migrations/001_initial_schema.sql` | backend | tabelas, RLS, trigger, RPCs, seed |
| `index.html` | frontend | login, cadastro, painel loja/entregador/admin, tempo real |
| `CONTRATO.md` | quem alterar registra no histórico | este arquivo |
| `README.md` | documentação | instruções de deploy Supabase + GitHub Pages |

## 9. Convenções

- Idioma: nomes de tabelas, colunas, funções e status em português, `snake_case`, sem acento.
- Datas em `timestamptz` (UTC no banco).
- Valores em reais, `numeric(12,2)`.
- Telefones com DDD.

## 10. Histórico de mudanças

| Data | Quem | Mudança |
|---|---|---|
| 2026-12-12 | criação | versão inicial (baseada em `supabase/migrations/001_initial_schema.sql`) |
| 2026-12-12 | login WhatsApp | tabela `codigos_login` (RLS service_role only), Edge Functions login-whatsapp-request/verify, aba WhatsApp no index.html, script notificacoes/enviar_whatsapp.py |
