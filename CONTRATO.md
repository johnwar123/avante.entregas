# CONTRATO.md - Avante Entregas

Referência única para quem mexe no projeto (pessoas ou bots). Descreve o que está no ar em 16/12/2026. Antes de mudar nome de tabela, coluna, função ou status, edite este arquivo primeiro.

## Papéis

| Papel | `perfis.tipo` | O que faz |
| --- | --- | --- |
| Loja | `loja` | Cria entregas, acompanha o status e cancela entregas pendentes |
| Entregador | `entregador` | Vê entregas pendentes, aceita, coleta e conclui |
| Administrador | `admin` | Vê todas as entregas e todos os usuários |

O papel `admin` não é criado pelo app. Para promover alguém, rode no SQL Editor: `update public.perfis set tipo = 'admin' where nome = 'NOME';`

## Tabelas

### `perfis`
| Coluna | Tipo | Notas |
| --- | --- | --- |
| id | uuid | igual a `auth.users.id` |
| nome | text | obrigatório |
| telefone | text | obrigatório; único ignorando máscara |
| tipo | text | `loja`, `entregador` ou `admin` |
| saldo_creditos | numeric(12,2) | entregador começa com 10; loja com 0 |
| aprovado | boolean | cadastros novos entram como `true` |
| criado_em | timestamptz | |

O e-mail fica em `auth.users`, e não em `perfis`.

### `entregas`
| Coluna | Tipo | Notas |
| --- | --- | --- |
| id | bigint | gerado automaticamente |
| loja_id | uuid | perfil da loja |
| entregador_id | uuid | vazio até alguém aceitar |
| endereco_coleta | text | |
| endereco_entrega | text | |
| valor_corrida | numeric(12,2) | mínimo de R$ 5,00 |
| comissao_app | numeric(12,2) | calculada pelo banco: 10% do valor da corrida |
| status | text | ver abaixo |
| criado_em | timestamptz | |

## Status e transições

`pendente` → `aceita` → `coletada` → `concluida`, e `pendente` → `cancelada`.

| De | Para | Quem | Como |
| --- | --- | --- | --- |
| pendente | aceita | entregador aprovado, com saldo maior ou igual à comissão | `aceitar_entrega` |
| aceita | coletada | entregador da corrida | `atualizar_status_entrega` |
| coletada | concluida | entregador da corrida | `atualizar_status_entrega` |
| pendente | cancelada | loja dona da entrega | `atualizar_status_entrega` |

Nenhuma outra transição é permitida. O banco não devolve a comissão ao concluir: os 10% ficam com o app.

## Funções (RPC)

| Função | Quem chama | Efeito |
| --- | --- | --- |
| `aceitar_entrega(p_id)` | entregador | debita a comissão do saldo e define o entregador |
| `atualizar_status_entrega(p_id, p_status)` | entregador ou loja | muda o status, nas transições acima |
| `completar_perfil(p_nome, p_telefone, p_tipo)` | usuário recém-logado pelo Google | cria o perfil (`loja` ou `entregador`, nunca `admin`) |

Gatilhos: `calcular_comissao` (antes de inserir uma entrega) e `criar_perfil` (cria o perfil quando o cadastro por e-mail traz telefone).

## Acesso (RLS)

- Perfis: cada usuário lê o próprio; o admin lê todos.
- Entregas: a loja lê as suas, o entregador lê as suas e as pendentes, o admin lê todas.
- Inserir entrega: só loja aprovada, para si mesma, com status `pendente`.
- Não existe atualização nem exclusão direta de tabelas pela API. Status e saldo só mudam pelas funções.
- O site usa apenas a chave pública (anon). A `service_role` nunca entra no código nem no repositório.

## Login

- Entrar com Google (Supabase Auth). No primeiro acesso, o app pede nome, WhatsApp com DDD e tipo, e chama `completar_perfil`.
- E-mail e senha, com cadastro pelo próprio app.
- O login por WhatsApp foi removido.

## Arquivos

| Arquivo | Conteúdo |
| --- | --- |
| `index.html` | o app inteiro (login, painéis de loja, entregador e admin) |
| `manifest.json`, `sw.js`, `icons/` | app instalável (PWA) |
| `supabase/migrations/001_initial_schema.sql` | banco completo, para um projeto novo e vazio |
| `supabase/migrations/002_correcoes_producao.sql` | correções para o banco que já está no ar |

## Convenções

- Nomes de tabelas, colunas, funções e status em português, `snake_case`, sem acento.
- Telefone guardado só com dígitos, com DDD.
- Valores em reais, com 2 casas.
- Nunca versionar senhas, tokens, `service_role` nem secrets do Google.
