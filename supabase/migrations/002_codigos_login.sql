-- Migração Avante Entregas — Tabela de códigos de login por WhatsApp
-- Repositório alvo: johnwar123/avante.entregas

-- =====================================================================
-- 0. Índice UNIQUE por telefone normalizado em perfis (apenas dígitos)
-- =====================================================================
create unique index if not exists perfis_telefone_digitos_unique
  on public.perfis ((regexp_replace(telefone, '\D', '', 'g')));

-- =====================================================================
-- 1. Tabela codigos_login
-- =====================================================================
create table if not exists public.codigos_login (
  id uuid primary key default gen_random_uuid(),
  telefone text not null,
  telefone_normalizado text not null,
  codigo_hash text not null,
  codigo_salt text not null,
  tentativas_solicitacao integer not null default 0,
  tentativas_verificacao integer not null default 0,
  enviado boolean not null default false,
  usado boolean not null default false,
  expira_em timestamptz not null,
  criado_em timestamptz not null default now()
);

-- =====================================================================
-- 2. RLS fechado: somente service_role acessa
-- =====================================================================
alter table public.codigos_login enable row level security;

create policy "codigos_login_service_role_only"
  on public.codigos_login
  for all
  using (auth.jwt()->>'role' = 'service_role')
  with check (auth.jwt()->>'role' = 'service_role');

-- =====================================================================
-- 3. Índices para consulta rápida
-- =====================================================================
create index if not exists idx_codigos_login_telefone_normalizado_criado
  on public.codigos_login (telefone_normalizado, criado_em);

create index if not exists idx_codigos_login_enviado_expira
  on public.codigos_login (enviado, expira_em);
