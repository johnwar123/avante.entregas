import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';

const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
const serviceRole = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;

const sb = createClient(supabaseUrl, serviceRole, {
  auth: { persistSession: false, autoRefreshToken: false },
});

function normalizarTelefone(tel: string): string {
  const d = tel.replace(/\D/g, '');
  return d.startsWith('55') ? d : '55' + d;
}



Deno.serve(async (req) => {
  if (req.method !== 'POST') {
    return new Response(JSON.stringify({ error: 'Método não permitido' }), { status: 405 });
  }

  let body: { telefone?: string };
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: 'JSON inválido' }), { status: 400 });
  }

  const telefoneRaw = body.telefone;
  if (!telefoneRaw) {
    return new Response(JSON.stringify({ error: 'Telefone obrigatório' }), { status: 400 });
  }

  const telefoneNormalizado = normalizarTelefone(telefoneRaw);

  // Conta solicitações nos últimos 10 minutos por telefone normalizado
  const dezMinAtras = new Date(Date.now() - 10 * 60 * 1000).toISOString();
  const { data: recentes, error: errContagem } = await sb
    .from('codigos_login')
    .select('id', { count: 'exact', head: true })
    .eq('telefone_normalizado', telefoneNormalizado)
    .gte('criado_em', dezMinAtras);

  if (errContagem) {
    return new Response(JSON.stringify({ error: 'Erro ao verificar limite' }), { status: 500 });
  }

  const totalSolicitacoes = recentes?.length ?? 0;
  if (totalSolicitacoes >= 3) {
    // Mesmo quando excede, não revela se o telefone existe
    return new Response(
      JSON.stringify({ ok: true, mensagem: 'Se este número estiver cadastrado, você receberá um código por WhatsApp.' }),
      { status: 200 }
    );
  }

  // Verifica se o telefone existe em perfis (apenas para decidir se gera código)
  const { data: perfil } = await sb
    .from('perfis')
    .select('id')
    .eq('telefone_normalizado', telefoneNormalizado)
    .maybeSingle();

  if (perfil) {
    const expiraEm = new Date(Date.now() + 5 * 60 * 1000).toISOString();
    const { error: errInsert } = await sb.from('codigos_login').insert({
      telefone: telefoneRaw,
      telefone_normalizado: telefoneNormalizado,
      status: 'solicitado',
      enviado: false,
      usado: false,
      expira_em: expiraEm,
      // codigo_hash e codigo_salt ficam NULL até o script local preencher
    });
    if (errInsert) {
      return new Response(JSON.stringify({ error: 'Erro ao registrar pedido' }), { status: 500 });
    }
  }

  // Sempre responde a mesma mensagem, independentemente de existir ou não
  return new Response(
    JSON.stringify({
      ok: true,
      mensagem: 'Se este número estiver cadastrado, você receberá um código por WhatsApp.',
    }),
    { status: 200 }
  );
});
