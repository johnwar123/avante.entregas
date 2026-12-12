# Avante Entregas

Backend Supabase + frontend estático (GitHub Pages).

## Stack
- Frontend: `index.html` (vanilla JS + Supabase client) — publicado no GitHub Pages
- Backend: Supabase (PostgreSQL + Auth + Realtime + Edge Functions/RPC)
- Repositório alvo: `johnwar123/avante.entregas`

## Backend — migração Supabase

Aplicar no SQL Editor do projeto Supabase vinculado:

```
supabase/migrations/001_initial_schema.sql
```

O que a migração cria:
- Tabelas `perfis` e `entregas` com os campos esperados pelo frontend
- Índices em `entregas(loja_id)`, `entregas(entregador_id)`, `entregas(status)`, `entregas(criado_em)`
- RLS com políticas por tipo (`admin`, `loja`, `entregador`)
- Função trigger `calc_comissao_app()` — comissão = 10% de `valor_corrida` em `entregas.comissao_app` no `INSERT`
- RPC `aceitar_entrega(p_id)` — valida pendente, entregador sem corrida em andamento, débita comissão do saldo
- RPC `atualizar_status_entrega(p_id, p_status)` — transições `pendente→cancelada` (loja), `aceita→coletada` e `coletada→concluida` (entregador), admin libera qualquer transição; ao concluir repassa comissão ao entregador
- Seed: admin, loja, entregador (usuários Auth + perfis + 2 entregas de exemplo)

### Credenciais de seed (alterar em produção)
| Tipo | Email | Senha | Saldo inicial |
|------|-------|-------|---------------|
| admin | admin@avanteentregas.com | admin123 | 0 |
| loja | loja@avanteentregas.com | loja123 | R$ 1.000,00 |
| entregador | entregador@avanteentregas.com | moto123 | R$ 50,00 |

## Frontend — variáveis de ambiente

O `index.html` usa o cliente Supabase. Defina as variáveis no deploy do GitHub Pages (ou diretamente no HTML para teste local):

```
SUPABASE_URL=https://<seu-projeto>.supabase.co
SUPABASE_ANON_KEY=<anon-public-key>
```

## Realtime

Canal `entregas-rt` com `postgres_changes` na tabela `public.entregas` — já consumido pelo frontend (`escutarEntregas()`). Habilitar Realtime no dashboard do Supabase para a tabela `entregas`.

## Próximos passos

1. Criar projeto no Supabase, aplicar `supabase/migrations/001_initial_schema.sql` no SQL Editor.
2. Copiar `SUPABASE_URL` e `SUPABASE_ANON_KEY` para o frontend (GitHub Pages ou diretamente no `index.html`).
3. Habilitar Realtime na tabela `entregas` e RLS já está ativo pela migração.
4. Publicar no GitHub Pages (Settings → Pages → branch `main`, pasta `/` ou `docs/` conforme desejar).
5. Testar fluxos: login admin/loja/entregador, criar entrega, aceitar corrida, coletar, concluir, cancelar.
