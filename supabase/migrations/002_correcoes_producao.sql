-- Avante Entregas - correcoes para o banco que JA ESTA NO AR (16/12/2026)
--
-- COMO USAR: cole no SQL Editor do projeto atual e rode uma vez. E seguro rodar de novo.
-- Nao apaga dados. Nao mexe em tabelas, so em duas funcoes e nas permissoes de execucao.

-- 1. aceitar_entrega: barra quem nao esta logado ou nao tem perfil.
--    Antes, essa chamada sem login marcava a entrega como "aceita" sem entregador.
create or replace function public.aceitar_entrega(p_id bigint) returns void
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

-- 2. So quem esta logado executa as funcoes do app.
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

-- 3. OPCIONAL: apaga a tabela do login por WhatsApp, que nao e mais usada.
--    Tire os dois tracos da linha abaixo para executar.
-- drop table if exists public.codigos_login;
