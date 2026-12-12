-- Migração Avante Entregas — Backend Supabase
-- Aplica: schema, RLS, funções RPC, trigger de comissão (10%), seed de dados.
-- Repositório alvo: johnwar123/avante-entregas

-- =====================================================================
-- 0. Extensões
-- =====================================================================
create extension if not exists pgcrypto;

-- =====================================================================
-- 1. Tabela perfis
-- =====================================================================
create table if not exists public.perfis (
  id              uuid primary key references auth.users(id) on delete cascade,
  nome            text not null,
  email           text not null unique,
  telefone        text,
  tipo            text not null check (tipo in ('loja', 'entregador', 'admin')) default 'loja',
  saldo_creditos  numeric(12,2) not null default 0,
  criado_em       timestamptz not null default now()
);

-- =====================================================================
-- 2. Tabela entregas
-- =====================================================================
create table if not exists public.entregas (
  id               bigint generated always as identity primary key,
  loja_id          uuid not null references public.perfis(id) on delete cascade,
  entregador_id    uuid references public.perfis(id) on delete set null,
  endereco_coleta  text not null,
  endereco_entrega text not null,
  valor_corrida    numeric(12,2) not null check (valor_corrida >= 0),
  comissao_app     numeric(12,2) not null default 0,
  status           text not null check (status in ('pendente','aceita','coletada','concluida','cancelada')) default 'pendente',
  criado_em        timestamptz not null default now()
);

create index if not exists idx_entregas_loja_id on public.entregas(loja_id);
create index if not exists idx_entregas_entregador_id on public.entregas(entregador_id);
create index if not exists idx_entregas_status on public.entregas(status);
create index if not exists idx_entregas_criado_em on public.entregas(criado_em);

-- =====================================================================
-- 3. Row Level Security
-- =====================================================================
alter table public.perfis enable row level security;
alter table public.entregas enable row level security;

-- perfis: todo usuário autenticado lê seu próprio perfil; admin lê tudo.
create policy "perfis_leitura_propria" on public.perfis
  for select using (auth.uid() = id);

create policy "perfis_admin_le_tudo" on public.perfis
  for select using (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  );

-- perfis: admin insere/atualiza qualquer perfil; loja/entregador editam apenas seu próprio perfil
create policy "perfis_admin_grava" on public.perfis
  for all using (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  )
  with check (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  );

-- entregas: leitura conforme tipo de usuário
create policy "entregas_leitura_admin" on public.entregas
  for select using (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  );

create policy "entregas_leitura_loja" on public.entregas
  for select using (loja_id = auth.uid());

create policy "entregas_leitura_entregador" on public.entregas
  for select using (entregador_id = auth.uid());

-- entregas: inserção apenas por loja (sua própria entrega)
create policy "entregas_insercao_loja" on public.entregas
  for insert with check (loja_id = auth.uid());

-- entregas: atualização restrita (loja cancela; entregador aceita/coleta/conclui; admin tudo)
create policy "entregas_atualizacao_admin" on public.entregas
  for update using (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  );

create policy "entregas_cancelamento_loja" on public.entregas
  for update using (
    loja_id = auth.uid() and status = 'pendente'
  )
  with check (status = 'cancelada');

create policy "entregas_atualizacao_entregador" on public.entregas
  for update using (
    entregador_id = auth.uid() and status in ('aceita','coletada')
  )
  with check (status in ('coletada','concluida'));

-- entregas: exclusão apenas admin
create policy "entregas_exclusao_admin" on public.entregas
  for delete using (
    exists (select 1 from public.perfis where id = auth.uid() and tipo = 'admin')
  );

-- =====================================================================
-- 4. Função + trigger: comissão app = 10% do valor_corrida na inserção
-- =====================================================================
create or replace function public.calc_comissao_app()
returns trigger language plpgsql as $$
begin
  new.comissao_app := round(new.valor_corrida * 0.10, 2);
  return new;
end;
$$;

drop trigger if exists trg_entregas_calc_comissao on public.entregas;
create trigger trg_entregas_calc_comissao
before insert on public.entregas
for each row execute function public.calc_comissao_app();

-- =====================================================================
-- 5. RPC: aceitar_entrega(p_id)
-- Regras: entrega pendente, entregador sem corrida aceita/coletada, débita comissão do saldo.
-- =====================================================================
create or replace function public.aceitar_entrega(p_id bigint)
returns void language plpgsql as $$
declare
  v_entrega record;
  v_perfil  record;
  v_corrida_atual bigint;
begin
  select * into v_entrega
  from public.entregas
  where id = p_id
  for update;

  if not found then
    raise exception 'Entrega não encontrada.';
  end if;

  if v_entrega.status <> 'pendente' then
    raise exception 'Entrega não está pendente (status atual: %).', v_entrega.status;
  end if;

  select * into v_perfil
  from public.perfis
  where id = auth.uid()
  for update;

  if not found then
    raise exception 'Perfil do entregador não encontrado.';
  end if;

  if v_perfil.tipo <> 'entregador' then
    raise exception 'Somente entregadores podem aceitar entregas.';
  end if;

  select id into v_corrida_atual
  from public.entregas
  where entregador_id = auth.uid()
    and status in ('aceita','coletada')
  limit 1;

  if v_corrida_atual is not null then
    raise exception 'Entregador já tem uma corrida em andamento (id %). Finalize antes de aceitar outra.', v_corrida_atual;
  end if;

  if v_perfil.saldo_creditos < v_entrega.comissao_app then
    raise exception 'Saldo insuficiente. Saldo: R$ %, comissão: R$ %.', v_perfil.saldo_creditos, v_entrega.comissao_app;
  end if;

  update public.perfis
  set saldo_creditos = saldo_creditos - v_entrega.comissao_app
  where id = auth.uid();

  update public.entregas
  set entregador_id = auth.uid(),
      status = 'aceita'
  where id = p_id;
end;
$$;

-- =====================================================================
-- 6. RPC: atualizar_status_entrega(p_id, p_status)
-- Regras de transição e quem pode:
--   pendente -> cancelada        : loja (dona da entrega)
--   aceita   -> coletada         : entregador (dono da corrida)
--   coletada -> concluida        : entregador (dono da corrida)
--   admin    : qualquer transição
-- Ao concluir, repassa comissão ao entregador.
-- =====================================================================
create or replace function public.atualizar_status_entrega(p_id bigint, p_status text)
returns void language plpgsql as $$
declare
  v_entrega record;
  v_perfil  record;
  v_admin   boolean;
begin
  select * into v_entrega
  from public.entregas
  where id = p_id
  for update;

  if not found then
    raise exception 'Entrega não encontrada.';
  end if;

  select * into v_perfil
  from public.perfis
  where id = auth.uid()
  for update;

  if not found then
    raise exception 'Perfil não encontrado.';
  end if;

  select (tipo = 'admin') into v_admin
  from public.perfis where id = auth.uid();

  -- Validação de transição permitida
  if not v_admin then
    case
      when v_entrega.status = 'pendente' and p_status = 'cancelada' then
        if v_entrega.loja_id <> auth.uid() then
          raise exception 'Somente a loja dona da entrega pode cancelar.';
        end if;
      when v_entrega.status = 'aceita' and p_status = 'coletada' then
        if v_perfil.tipo <> 'entregador' or v_entrega.entregador_id <> auth.uid() then
          raise exception 'Somente o entregador da corrida pode coletar.';
        end if;
      when v_entrega.status = 'coletada' and p_status = 'concluida' then
        if v_perfil.tipo <> 'entregador' or v_entrega.entregador_id <> auth.uid() then
          raise exception 'Somente o entregador da corrida pode concluir.';
        end if;
      else
        raise exception 'Transição inválida: % -> %.', v_entrega.status, p_status;
    end case;
  end if;

  update public.entregas
  set status = p_status
  where id = p_id;

  -- Repasse de comissão ao entregador ao concluir
  if p_status = 'concluida' and v_entrega.entregador_id is not null then
    update public.perfis
    set saldo_creditos = saldo_creditos + v_entrega.comissao_app
    where id = v_entrega.entregador_id;
  end if;
end;
$$;

-- =====================================================================
-- 7. Seed de dados de exemplo (admin, loja, entregador)
--    Executa no SQL Editor do Supabase (cria os usuários via Auth, depois
--    insere os perfis). Substitua as senhas/emails conforme necessário.
-- =====================================================================

-- Usuários de autenticação (senhas de exemplo — alterar em produção)
insert into auth.users (
  instance_id, id, aud, role, email, encrypted_password,
  email_confirmed_at, invited_at, confirmation_token, recovery_token,
  confirmation_sent_at, recovery_sent_at, raw_app_meta_data, raw_user_meta_data,
  created_at, updated_at, confirmation_token, email_change, email_change_sent_at
) values
  ('00000000-0000-0000-0000-000000000000',
   '11111111-1111-1111-1111-111111111111', 'authenticated', 'authenticated',
   'admin@avanteentregas.com', crypt('admin123', gen_salt('bf')),
   now(), null, '', '', null, null, null,
   '{"provider":"email","providers":["email"]}',
   '{"nome":"Administrador","tipo":"admin"}',
   now(), now(), '', '', null),
  ('00000000-0000-0000-0000-000000000000',
   '22222222-2222-2222-2222-222222222222', 'authenticated', 'authenticated',
   'loja@avanteentregas.com', crypt('loja123', gen_salt('bf')),
   now(), null, '', '', null, null, null,
   '{"provider":"email","providers":["email"]}',
   '{"nome":"Loja Central","tipo":"loja"}',
   now(), now(), '', '', null),
  ('00000000-0000-0000-0000-000000000000',
   '33333333-3333-3333-3333-333333333333', 'authenticated', 'authenticated',
   'entregador@avanteentregas.com', crypt('moto123', gen_salt('bf')),
   now(), null, '', '', null, null, null,
   '{"provider":"email","providers":["email"]}',
   '{"nome":"Moto Boy São Paulo","tipo":"entregador"}',
   now(), now(), '', '', null)
on conflict (id) do nothing;

-- Perfis (saldo inicial para testes)
insert into public.perfis (id, nome, email, telefone, tipo, saldo_creditos) values
  ('11111111-1111-1111-1111-111111111111', 'Administrador', 'admin@avanteentregas.com', '+55 11 90000-0000', 'admin', 0),
  ('22222222-2222-2222-2222-222222222222', 'Loja Central', 'loja@avanteentregas.com', '+55 11 91111-1111', 'loja', 1000.00),
  ('33333333-3333-3333-3333-333333333333', 'Moto Boy São Paulo', 'entregador@avanteentregas.com', '+55 11 92222-2222', 'entregador', 50.00)
on conflict (id) do nothing;

-- Entregas de exemplo (comissão calculada pelo trigger)
insert into public.entregas (loja_id, endereco_coleta, endereco_entrega, valor_corrida, status) values
  ('22222222-2222-2222-2222-222222222222', 'Rua das Flores, 123, Centro', 'Av. Paulista, 1000, Bela Vista', 45.00, 'pendente'),
  ('22222222-2222-2222-2222-222222222222', 'Shopping Morumbi, Praça de Alimentação', 'Rua Oscar Freire, 200, Jardins', 80.00, 'pendente');
