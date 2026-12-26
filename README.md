# Avante Entregas

App de entregas em tempo real para lojas com entregadores próprios. Tem três perfis: loja, entregador e administrador. Funciona no navegador e pode ser instalado no celular ou no computador (PWA).

- Site: https://johnwar123.github.io/avante.entregas/
- Repositório: https://github.com/johnwar123/avante.entregas

## Como funciona

1. A loja cria uma entrega (endereço de coleta, endereço de entrega e valor da corrida).
2. O entregador vê as entregas pendentes em tempo real e aceita uma. Ao aceitar, o app debita a comissão (10% do valor da corrida) do saldo de créditos dele.
3. O entregador marca como coletada e depois como concluída.
4. A loja pode cancelar enquanto a entrega estiver pendente.
5. Ao criar a entrega, a loja pode usar 'Calcular rota e sugerir frete' para ver distância, tempo e uma sugestão de valor.

O valor da corrida é combinado direto entre loja e entregador. O app só controla a comissão, paga com créditos pré-pagos. Entregador novo começa com 10 créditos, e a recarga é feita pelo administrador direto no SQL Editor do Supabase.

Por enquanto, a recarga de créditos é feita pelo administrador direto no SQL Editor do Supabase.

## Tecnologia

- Frontend: `index.html` (JavaScript puro, Tailwind e o cliente do Supabase), publicado no GitHub Pages.
- Backend: Supabase (PostgreSQL, Auth, Realtime e funções SQL).
- Login: Google e e-mail com senha.
- PWA: `manifest.json`, `sw.js` e `icons/`.

## Como montar do zero

1. **Supabase:** crie um projeto, abra o SQL Editor e rode `supabase/migrations/001_initial_schema.sql`.
2. **Login com Google:** no Google Cloud, crie um ID de cliente OAuth do tipo Web, com a origem `https://johnwar123.github.io` e o redirecionamento `https://SEU_PROJETO.supabase.co/auth/v1/callback`. No Supabase, ative o provedor Google em Authentication, com o Client ID e o secret.
3. **URLs:** em Authentication, URL Configuration, coloque `https://johnwar123.github.io/avante.entregas/` em Site URL e em Redirect URLs.
4. **Chaves do site:** no `index.html`, troque a URL do projeto e a chave pública (anon ou publishable) pelas do seu projeto.
5. **GitHub Pages:** em Settings, Pages, escolha a branch `main` e a pasta raiz.
6. **Administrador:** entre uma vez pelo app, complete o cadastro e rode no SQL Editor `update public.perfis set tipo = 'admin' where nome = 'SEU_NOME';`

Se o projeto já está no ar, rode apenas `supabase/migrations/002_correcoes_producao.sql`.

## Segurança

- O repositório é público. Nunca coloque senhas, tokens, a chave `service_role` nem o secret do Google nele.
- A chave pública (anon) pode ficar no `index.html`, porque a proteção vem das regras de acesso (RLS) do banco.
- Status das entregas e saldos só mudam pelas funções do banco, nunca por atualização direta.
- Contas de teste devem usar senhas próprias e ser apagadas antes de abrir o app ao público.

## Documentação

`CONTRATO.md` descreve tabelas, status, funções e regras de acesso.
