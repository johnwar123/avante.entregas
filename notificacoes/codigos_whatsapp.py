"""Envio de códigos de login por WhatsApp para pedidos pendentes em codigos_login.

Polling a cada 3 segundos. Lê pedidos com status='solicitado' e enviado=false,
gera código de 6 dígitos, grava codigo_hash + codigo_salt, envia WhatsApp via
`hermes send --to whatsapp:<jid> --json`, marca enviado=true.

Nunca grava o código em texto no banco: apenas hash (PBKDF2-SHA256) + salt.

Requer variáveis de ambiente (nunca versionar):
- AVANTE_SUPABASE_URL
- AVANTE_SUPABASE_SERVICE_ROLE_KEY   (somente variável de ambiente)
O token do Hermes é lido pelo próprio comando `hermes send` do arquivo
platforms/whatsapp/session/.bridge-token — não precisa ser passado aqui.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any


def normalizar_telefone(tel: str) -> str:
    digitos = "".join(c for c in tel if c.isdigit())
    if digitos.startswith("55"):
        return digitos
    return "55" + digitos


def normalizar_jid(telefone: str) -> str | None:
    if not telefone:
        return None
    digitos = "".join(c for c in telefone if c.isdigit())
    if len(digitos) < 10:
        return None
    return f"{digitos}@s.whatsapp.net"


def gerar_codigo() -> str:
    return f"{secrets.randbelow(900000) + 100000:06d}"


def hash_codigo(codigo: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", (codigo + salt).encode(), salt.encode(), 100000).hex()


class SupabaseServiceRole:
    def __init__(self, url: str, service_role_key: str) -> None:
        self.url = url.rstrip("/")
        self.key = service_role_key

    def _headers(self) -> dict[str, str]:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def get(self, caminho: str, params: str = "") -> Any:
        url = f"{self.url}/rest/v1/{caminho.lstrip('/')}"
        if params:
            url += "&" if "?" in url else "?" + params
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            corpo = resp.read().decode("utf-8")
            if not corpo:
                return []
            return json.loads(corpo)

    def patch(self, caminho: str, payload: dict[str, Any], params: str = "") -> Any:
        url = f"{self.url}/rest/v1/{caminho.lstrip('/')}"
        if params:
            url += "&" if "?" in url else "?" + params
        dados = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=dados, headers=self._headers(), method="PATCH")
        with urllib.request.urlopen(req, timeout=30) as resp:
            corpo = resp.read().decode("utf-8")
            if not corpo:
                return []
            return json.loads(corpo)


def enviar_whatsapp(jid: str, mensagem: str) -> dict:
    alvo = f"whatsapp:{jid}"
    try:
        resultado = subprocess.run(
            ["hermes", "send", "--to", alvo, "--json", mensagem],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        return {"ok": False, "erro": "comando 'hermes' não encontrado no PATH", "codigo": -1}
    except subprocess.TimeoutExpired:
        return {"ok": False, "erro": "tempo esgotado ao executar hermes send", "codigo": -2}

    saida = (resultado.stdout or "").strip()
    erro = (resultado.stderr or "").strip()
    if resultado.returncode == 0 and saida:
        return {"ok": True, "saida": saida, "codigo": resultado.returncode}
    return {"ok": False, "erro": erro or saida or f"código de saída {resultado.returncode}", "codigo": resultado.returncode}


def main() -> None:
    url = os.getenv("AVANTE_SUPABASE_URL")
    service_role = os.getenv("AVANTE_SUPABASE_SERVICE_ROLE_KEY")
    if not url or not service_role:
        print(
            "Erro: defina AVANTE_SUPABASE_URL e AVANTE_SUPABASE_SERVICE_ROLE_KEY",
            file=sys.stderr,
        )
        sys.exit(1)

    sb = SupabaseServiceRole(url, service_role)
    rodando = True

    def parar(sinal, frame):  # noqa: ANN001
        nonlocal rodando
        rodando = False

    signal.signal(signal.SIGINT, parar)
    signal.signal(signal.SIGTERM, parar)

    print("codigos_whatsapp: polling iniciado (Ctrl+C para parar)", flush=True)

    while rodando:
        try:
            pedidos = sb.get(
                "codigos_login",
                "select=id,telefone,telefone_normalizado,expira_em"
                "&status=eq.solicitado&enviado=eq.false&order=id.asc&limit=50",
            )
            if not isinstance(pedidos, list):
                pedidos = []

            for p in pedidos:
                if not rodando:
                    break
                pid = p["id"]
                telefone_raw = p["telefone"]

                codigo = gerar_codigo()
                salt = secrets.token_hex(16)
                codigo_hash = hash_codigo(codigo, salt)

                # Grava hash + salt (nunca o código em texto)
                sb.patch(
                    "codigos_login",
                    {"codigo_hash": codigo_hash, "codigo_salt": salt},
                    f"id=eq.{pid}",
                )

                jid = normalizar_jid(telefone_raw)
                if jid:
                    mensagem = f"Seu código de acesso Avante é: {codigo}. Valido por 5 minutos."
                    resp = enviar_whatsapp(jid, mensagem)
                    if resp.get("ok"):
                        sb.patch(
                            "codigos_login",
                            {"enviado": True, "status": "enviado"},
                            f"id=eq.{pid}",
                        )
                        print(f"[ok] código enviado para {telefone_raw} ({jid})", flush=True)
                    else:
                        print(
                            f"[falha] envio WhatsApp para {telefone_raw}: {resp.get('erro')}",
                            flush=True,
                        )
                else:
                    print(f"[falha] telefone inválido para WhatsApp: {telefone_raw}", flush=True)

                time.sleep(0.5)

        except Exception as exc:
            print(f"[erro] varredura falhou: {exc}", flush=True)

        time.sleep(3)


if __name__ == "__main__":
    main()
