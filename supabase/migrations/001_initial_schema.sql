-- Avante Entregas - schema do banco (reflete a producao em 16/12/2026)
--
-- COMO USAR: rode este arquivo UMA vez, no SQL Editor de um projeto Supabase NOVO e vazio.
-- NAO rode no projeto que ja esta no ar: as tabelas ja existem.
-- Este arquivo nao cria usuarios nem senhas. As contas nascem pelo login com Google
-- ou pelo cadastro por e-mail e senha do proprio app.

-- 1. Tabelas ---------------------------------------------------------------

create table public.perfis (
  id uuid primary key references auth.users(id),
  nome text not null,
  telefone text not null,
  tipo text not null check (tipo in ('loja','entregador','admin')),
  saldo_creditos numeric(12,2) default 0,
  aprovado boolean default false,
  criado_em timestamptz default timezone('utc'::text, now())
);

-- Um telefone por conta, ignorando mascara (parenteses, tracos, espacos)
create unique index perfis_telefone_digitos_unique
  on public.perfis ((regexp_replace(telefone, '\D', '', 'g')));

create table public.entregas (
  id bigint generated always as identity primary key,
  loja_id uuid not null references public.perfis(id),
  entregador_id uuid references public.perfis(id),
  endereco_coleta text not null,
  endereco_entrega text not null,
  valor_corrida numeric(12,2) not null,
  comissao_app numeric(12,2) not null,
  status text default 'pendente'
    check (status in ('pendente','aceita','coletada','concluida','cancelada')),
  criado_em timestamptz default timezone('utc'::text, now())
);

create index idx_entregas_loja on public.entregas(loja_id);
create index idx_entregas_entregador on public.entregas(entregador_id);
create index idx_entregas_status on public.entregas(status);

-- 2. Funcao auxiliar -------------------------------------------------------

create function public.is_admin() returns boolean
language sql stable security definer set search_path to 'public' as $$
  select exists (select 1 from perfis where id = auth.uid() and tipo = 'admin');
$$;

-- 3. Seguranca por linha (RLS) ---------------------------------------------
-- Ninguem altera entregas nem saldos direto pela API: so as funcoes da secao 5 fazem isso.

alter table public.perfis enable row level security;
alter table public.entregas enable row level security;

create policy perfil_select on public.perfis
  for select using (id = auth.uid() or is_admin());

create policy entregas_select on public.entregas
  for select using (
    loja_id = auth.uid() or entregador_id = auth.uid() or is_admin()
    or (status = 'pendente' and exists (
      select 1 from perfis p
      where p.id = auth.uid() and p.tipo = 'entregador' and p.aprovado))
  );

create policy entregas_insert on public.entregas
  for insert with check (
    loja_id = auth.uid() and status = 'pendente' and entregador_id is null
    and exists (
      select 1 from perfis p
      where p.id = auth.uid() and p.tipo = 'loja' and p.aprovado)
  );

-- 4. Comissao: 10% do valor da corrida, minimo de R$ 5,00 por corrida -------

create function public.calcular_comissao() returns trigger language plpgsql as $$
begin
  if new.valor_corrida < 5 then
    raise exception 'Valor mínimo é R$ 5,00';
  end if;
  new.comissao_app := round(new.valor_corrida * 0.10, 2);
  return new;
end $$;

create trigger trg_comissao before insert on public.entregas
  for each row execute function public.calcular_comissao();

-- 5. Perfis: cadastro por e-mail e senha, e cadastro depois do login com Google ---

-- Cadastro por e-mail e senha: o app manda nome, telefone e tipo nos metadados.
-- Login com Google nao traz telefone, entao o perfil so nasce quando ha telefone.
create function public.criar_perfil() returns trigger
language plpgsql security definer set search_path to 'public' as $$
declare v_tipo text; v_tel text;
begin
  v_tel := coalesce(new.raw_user_meta_data->>'telefone', '');
  if v_tel = '' then return new; end if;
  v_tipo := coalesce(new.raw_user_meta_data->>'tipo', 'loja');
  if v_tipo not in ('loja','entregador') then v_tipo := 'loja'; end if;
  insert into perfis (id, nome, telefone, tipo, saldo_creditos, aprovado)
  values (new.id, coalesce(new.raw_user_meta_data->>'nome', 'Sem nome'), v_tel, v_tipo,
          case when v_tipo = 'entregador' then 10 else 0 end, true);
  return new;
end $$;

create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.criar_perfil();

-- Login com Google: o app chama esta funcao no formulario "Complete seu cadastro".
-- Usa auth.uid(), entao ninguem cria perfil para outra pessoa. Nunca cria admin.
create function public.completar_perfil(p_nome text, p_telefone text, p_tipo text)
returns void language plpgsql security definer set search_path to 'public' as $$
declare v_tipo text; v_tel text;
begin
  if auth.uid() is null then raise exception 'não autenticado'; end if;
  if exists (select 1 from perfis where id = auth.uid()) then
    raise exception 'perfil já existe';
  end if;
  v_tipo := case when p_tipo = 'entregador' then 'entregador' else 'loja' end;
  v_tel := regexp_replace(coalesce(p_telefone, ''), '\D', '', 'g');
  if length(v_tel) < 10 then raise exception 'telefone inválido'; end if;
  if coalesce(trim(p_nome), '') = '' then raise exception 'nome obrigatório'; end if;
  insert into perfis (id, nome, telefone, tipo, saldo_creditos, aprovado)
  values (auth.uid(), trim(p_nome), v_tel, v_tipo,
          case when v_tipo = 'entregador' then 10 else 0 end, true);
end $$;

-- 6. Fluxo da entrega -------------------------------------------------------

-- O entregador aceita: o app debita a comissao do saldo dele.
create function public.aceitar_entrega(p_id bigint) returns void
language plpgsql security definer set search_path to 'public' as $$
declare v_perfil perfis; v_ent entregas;
begin
  if auth.uid() is null then raise exception 'Sem permissão'; end if;
  select * into v_perfil from perfis where id = auth.uid() for update;
  if not found or v_perfil.tipo <> 'entregador' or not coalesce(v_perfil.aprovado, false) then
    raise exception 'Sem permissão';
  end if;
  select * into v_ent from entregas where id = p_id for update;
  if not found or v_ent.status <> 'pendente' or v_ent.entregador_id is not null then
    raise exception 'Corrida não está mais disponível';
  end if;
  if coalesce(v_perfil.saldo_creditos, 0) < v_ent.comissao_app then
    raise exception 'Saldo insuficiente';
  end if;
  update perfis set saldo_creditos = saldo_creditos - v_ent.comissao_app where id = v_perfil.id;
  update entregas set entregador_id = v_perfil.id, status = 'aceita' where id = p_id;
end $$;

-- Transicoes permitidas:
--   aceita   -> coletada   (entregador da corrida)
--   coletada -> concluida  (entregador da corrida)
--   pendente -> cancelada  (loja dona da entrega)
create function public.atualizar_status_entrega(p_id bigint, p_status text) returns void
language plpgsql security definer set search_path to 'public' as $$
declare v_ent entregas;
begin
  select * into v_ent from entregas where id = p_id for update;
  if not found then raise exception 'Entrega não encontrada'; end if;
  if v_ent.entregador_id = auth.uid()
     and ((v_ent.status = 'aceita' and p_status = 'coletada')
       or (v_ent.status = 'coletada' and p_status = 'concluida')) then
    update entregas set status = p_status where id = p_id;
  elsif v_ent.loja_id = auth.uid() and v_ent.status = 'pendente' and p_status = 'cancelada' then
    update entregas set status = 'cancelada' where id = p_id;
  else
    raise exception 'Operação não permitida';
  end if;
end $$;

-- 7. Permissoes das funcoes: so quem esta logado executa --------------------

revoke execute on function
  public.aceitar_entrega(bigint),
  public.atualizar_status_entrega(bigint, text),
  public.completar_perfil(text, text, text)
  from public, anon;

grant execute on function
  public.aceitar_entrega(bigint),
  public.atualizar_status_entrega(bigint, text),
  public.completar_perfil(text, text, text)
  to authenticated;

-- 8. Tempo real -------------------------------------------------------------

alter publication supabase_realtime add table public.entregas;
