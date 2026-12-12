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

async function hashCodigo(codigo: string, salt: string): Promise<string> {
  const enc = new TextEncoder();
  const material = await crypto.subtle.importKey(
    'raw',
    enc.encode(codigo + salt),
    'PBKDF2',
    false,
    ['deriveBits']
  );
  const bits = await crypto.subtle.deriveBits(
    { name: 'PBKDF2', hash: 'SHA-256', salt: enc.encode(salt), iterations: 100000 },
    material,
    256
  );
  return Array.from(new Uint8Array(bits))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

Deno.serve(async (req) => {
  if (req.method !== 'POST') {
    return new Response(JSON.stringify({ error: 'Método não permitido' }), { status: 405 });
  }

  let body: { telefone?: string; codigo?: string };
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: 'JSON inválido' }), { status: 400 });
  }

  const telefoneRaw = body.telefone;
  const codigo = body.codigo;
  if (!telefoneRaw || !codigo) {
    return new Response(JSON.stringify({ error: 'Telefone e código obrigatórios' }), { status: 400 });
  }

  const telefoneNormalizado = normalizarTelefone(telefoneRaw);

  // Busca o código mais recente não usado e não expirado para este telefone
  const agora = new Date().toISOString();
  const { data: registros, error: errBusca } = await sb
    .from('codigos_login')
    .select('*')
    .eq('telefone_normalizado', telefoneNormalizado)
    .eq('usado', false)
    .gt('expira_em', agora)
    .order('criado_em', { ascending: false })
    .limit(1);

  if (errBusca || !registros?.length) {
    // Mesmo sem registro, conta como tentativa falhada para não revelar existência
    return new Response(JSON.stringify({ valido: false, erro: 'Código inválido ou expirado' }), { status: 200 });
  }

  const registro = registros[0];

  // Limite de 5 tentativas de verificação
  if (registro.tentativas_verificacao >= 5) {
    return new Response(JSON.stringify({ valido: false, erro: 'Limite de tentativas excedido' }), { status: 200 });
  }

  // Compara hash
  const codigoHash = await hashCodigo(codigo, registro.codigo_salt);
  const valido = codigoHash === registro.codigo_hash;

  // Incrementa tentativas de verificação
  await sb
    .from('codigos_login')
    .update({ tentativas_verificacao: registro.tentativas_verificacao + 1 })
    .eq('id', registro.id);

  if (!valido) {
    return new Response(JSON.stringify({ valido: false, erro: 'Código inválido ou expirado' }), { status: 200 });
  }

  await sb.from('codigos_login').update({ usado: true, status: 'verificado' }).eq('id', registro.id);

  // Busca o perfil para obter o e-mail (usado para criar sessão no Auth)
  const { data: perfil } = await sb
    .from('perfis')
    .select('email, nome, tipo')
    .eq('telefone_normalizado', telefoneNormalizado)
    .maybeSingle();

  if (!perfil?.email) {
    return new Response(JSON.stringify({ valido: false, erro: 'Perfil não encontrado' }), { status: 200 });
  }

  // Cria sessão no servidor via admin API (service_role)
  const { data: authUsers2, error: errList2 } = await sb.auth.admin.listUsers();
  if (errList2) {
    return new Response(JSON.stringify({ valido: false, erro: 'Erro ao listar usuários' }), { status: 500 });
  }

  const usuarioExistente = authUsers2.users.find((u: any) => u.email === perfil.email);

  let authId: string;
  if (!usuarioExistente) {
    const { data: created, error: errCreate } = await sb.auth.admin.createUser({
      email: perfil.email,
      password: crypto.getRandomValues(new Uint8Array(16)).toString('hex'),
      email_confirm: true,
      user_metadata: { nome: perfil.nome, tipo: perfil.tipo, telefone: telefoneNormalizado },
    });
    if (errCreate || !created?.user) {
      return new Response(JSON.stringify({ valido: false, erro: 'Erro ao criar usuário' }), { status: 500 });
    }
    authId = created.user.id;
  } else {
    authId = usuarioExistente.id;
  }

  const { data: linkData, error: errLink } = await sb.auth.admin.generateLink({
    type: 'magiclink',
    email: perfil.email,
  });

  if (errLink || !linkData?.properties?.action_link) {
    return new Response(JSON.stringify({ valido: false, erro: 'Erro ao gerar sessão' }), { status: 500 });
  }

  const url = new URL(linkData.properties.action_link);
  const token = url.searchParams.get('token');
  const tokenHash = url.searchParams.get('token_hash');

  if (!token || !tokenHash) {
    return new Response(JSON.stringify({ valido: false, erro: 'Token inválido' }), { status: 500 });
  }

  return new Response(
    JSON.stringify({
      valido: true,
      access_token: token,
      refresh_token: tokenHash,
      expires_in: 3600,
      usuario: {
        id: authId,
        email: perfil.email,
        nome: perfil.nome,
        tipo: perfil.tipo,
        telefone: telefoneNormalizado,
      },
      mensagem: 'Código válido. Sessão criada.',
    }),
    { status: 200 }
  );
});
