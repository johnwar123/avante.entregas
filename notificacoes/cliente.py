"""Cliente leve da API REST do Supabase (stdlib apenas, sem dependencias)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import SUPABASE_URL, SUPABASE_ANON_KEY, cabecalhos_supabase


class SupabaseClient:
    def __init__(self, url: str = SUPABASE_URL, anon_key: str = SUPABASE_ANON_KEY) -> None:
        self.url = url.rstrip("/")
        self.anon_key = anon_key

    def _get(self, caminho: str, params: str = "") -> Any:
        url = f"{self.url}/rest/v1/{caminho.lstrip('/')}"
        if params:
            url += ("&" if "?" in url else "?") + params
        req = urllib.request.Request(url, headers=cabecalhos_supabase(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                corpo = resp.read().decode("utf-8")
                if not corpo:
                    return []
                return json.loads(corpo)
        except urllib.error.HTTPError as exc:
            corpo = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Supabase GET {caminho} falhou (HTTP {exc.code}): {corpo}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Supabase GET {caminho} falhou (rede): {exc}") from exc

    def buscar_entregas(self, limite: int = 200) -> list[dict[str, Any]]:
        """Retorna entregas ordenadas por id desc, limitadas."""
        params = (
            "select=id,loja_id,entregador_id,endereco_coleta,endereco_entrega,"
            "valor_corrida,status,criado_em&order=id.desc&limit="
            + str(limite)
        )
        return self._get("entregas", params)

    def buscar_perfis(self) -> list[dict[str, Any]]:
        """Retorna todos os perfis (para resolver telefones e nomes)."""
        params = "select=id,nome,email,telefone,tipo&order=id"
        return self._get("perfis", params)

    def perfil_por_id(self, perfis: list[dict[str, Any]], perfil_id: str) -> dict[str, Any] | None:
        for p in perfis:
            if p.get("id") == perfil_id:
                return p
        return None
