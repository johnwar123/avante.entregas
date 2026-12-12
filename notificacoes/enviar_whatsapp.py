"""Envio de WhatsApp via Hermes (`hermes send --to whatsapp:...`).

Nao usa agente nem LLM: reusa as credenciais da plataforma WhatsApp ja
configurada no Hermes (Baileys bridge). Requer que o WhatsApp esteja
conectado (`hermes gateway status` mostra whatsapp connected).
"""

from __future__ import annotations

import subprocess
import re
from typing import Optional

HERMES_BIN = "hermes"


def normalizar_jid(telefone: str) -> Optional[str]:
    """Converte '+55 11 90000-0000' para '5511900000000@s.whatsapp.net'.

    Retorna None se o telefone nao tiver digitos suficientes.
    """
    if not telefone:
        return None
    digitos = re.sub(r"\D", "", telefone)
    if len(digitos) < 10:
        return None
    return f"{digitos}@s.whatsapp.net"


def enviar(jid: str, mensagem: str) -> dict:
    """Envia uma mensagem de texto via Hermes para um JID do WhatsApp.

    Retorna dicionario com 'ok' (bool) e detalhes ('saida', 'erro', 'codigo').
    """
    alvo = f"whatsapp:{jid}"
    try:
        resultado = subprocess.run(
            [HERMES_BIN, "send", "--to", alvo, "--json", mensagem],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        return {"ok": False, "erro": "comando 'hermes' nao encontrado no PATH", "codigo": -1}
    except subprocess.TimeoutExpired:
        return {"ok": False, "erro": "tempo esgotado ao executar 'hermes send'", "codigo": -2}

    saida = (resultado.stdout or "").strip()
    erro = (resultado.stderr or "").strip()

    if resultado.returncode == 0 and saida:
        try:
            payload = __import__("json").loads(saida)
            if isinstance(payload, dict):
                return {"ok": bool(payload.get("success")), "saida": payload, "codigo": resultado.returncode}
        except Exception:
            pass
        return {"ok": True, "saida": saida, "codigo": resultado.returncode}

    return {
        "ok": False,
        "erro": erro or saida or f"codigo de saida {resultado.returncode}",
        "codigo": resultado.returncode,
        "saida": saida,
    }


def enviar_para_telefone(telefone: str, mensagem: str) -> dict:
    """Convenience: normaliza o telefone e envia via WhatsApp."""
    jid = normalizar_jid(telefone)
    if not jid:
        return {"ok": False, "erro": f"telefone invalido para WhatsApp: {telefone!r}", "codigo": -3}
    return enviar(jid, mensagem)
