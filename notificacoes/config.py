"""Configuracao do modulo de notificacoes por WhatsApp.

Copie este arquivo para `config.local.py` (ou defina as variáveis de
ambiente correspondentes) e preencha com os valores do seu projeto.
Nunca commite credenciais reais.
"""

import os

# --- Supabase (api REST) -------------------------------------------------
# Obtenha em: Supabase Dashboard -> Project Settings -> API
SUPABASE_URL = os.getenv("AVANTE_SUPABASE_URL", "https://<seu-projeto>.supabase.co")
SUPABASE_ANON_KEY = os.getenv("AVANTE_SUPABASE_ANON_KEY", "<sua-anon-public-key>")

# --- Hermes / WhatsApp ---------------------------------------------------
# Alvo para entrega ao administrador (JID do WhatsApp, ex: 5511900000000@s.whatsapp.net)
# Se nao definido, usa o telefone do perfil admin da tabela perfis.
WHATSAPP_ADMIN_JID = os.getenv("AVANTE_WHATSAPP_ADMIN_JID", "")

# Intervalo entre varreduras (segundos). 0 = execucao unica (--once).
POLL_INTERVAL_SECONDS = int(os.getenv("AVANTE_POLL_INTERVAL_SECONDS", "30"))

# Caminho do arquivo de estado (rastreia ultimas mudancas processadas).
ESTADO_PATH = os.getenv("AVANTE_ESTADO_PATH", "notificacoes/estado.json")

# Limite de linhas lidas por varredura (evita varrer a tabela inteira toda vez).
LIMITE_LINHAS = int(os.getenv("AVANTE_LIMITE_LINHAS", "200"))

# --- Cabeçalhos HTTP para a API REST do Supabase -------------------------

def cabecalhos_supabase():
    return {
        "apikey": SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
