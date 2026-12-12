"""Despachante de notificacoes WhatsApp para mudancas em public.entregas.

Modo de uso:
    python -m notificacoes.despachante --once     # varredura unica
    python -m notificacoes.despachante            # loop contínuo (intervalo em config)

Requer: SUPABASE_URL, SUPABASE_ANON_KEY (config.py ou variaveis de ambiente)
e o WhatsApp conectado no Hermes.
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from typing import Any

from .config import (
    SUPABASE_URL,
    SUPABASE_ANON_KEY,
    WHATSAPP_ADMIN_JID,
    POLL_INTERVAL_SECONDS,
    LIMITE_LINHAS,
)
from .cliente import SupabaseClient
from .estado import Estado
from . import mensagens
from .enviar_whatsapp import enviar, enviar_para_telefone, normalizar_jid


class Despachante:
    def __init__(self) -> None:
        if not SUPABASE_URL or SUPABASE_URL.startswith("https://<seu-projeto>"):
            raise RuntimeError(
                "SUPABASE_URL nao configurado. Edite notificacoes/config.py "
                "ou defina AVANTE_SUPABASE_URL e AVANTE_SUPABASE_ANON_KEY."
            )
        self.cliente = SupabaseClient()
        self.estado = Estado()
        self._rodando = True
        signal.signal(signal.SIGINT, self._sinal_parar)
        signal.signal(signal.SIGTERM, self._sinal_parar)

    def _sinal_parar(self, *_a) -> None:
        self._rodando = False

    def _log(self, mensagem: str) -> None:
        print(mensagem, flush=True)

    def _perfis(self) -> list[dict[str, Any]]:
        try:
            return self.cliente.buscar_perfis()
        except Exception as exc:
            self._log(f"[erro] falha ao buscar perfis: {exc}")
            return []

    def _admin_jid(self, perfis: list[dict[str, Any]]) -> str | None:
        if WHATSAPP_ADMIN_JID:
            return WHATSAPP_ADMIN_JID
        for p in perfis:
            if p.get("tipo") == "admin":
                return normalizar_jid(p.get("telefone", ""))
        return None

    def processar_uma_vez(self) -> dict[str, int]:
        """Executa uma varredura e retorna contadores de notificacoes enviadas."""
        contadores = {"novas_entregas": 0, "mudancas_status": 0, "falhas": 0}
        perfis = self._perfis()

        try:
            entregas = self.cliente.buscar_entregas(limite=LIMITE_LINHAS)
        except Exception as exc:
            self._log(f"[erro] falha ao buscar entregas: {exc}")
            contadores["falhas"] += 1
            return contadores

        if not entregas:
            return contadores

        # Ordena por id asc para processar do mais antigo ao mais recente.
        entregas.sort(key=lambda e: int(e["id"]))

        max_id = self.estado.ultimo_id_visto

        for entrega in entregas:
            entrega_id = int(entrega["id"])
            if entrega_id <= max_id:
                continue

            perfil_loja = None
            if entrega.get("loja_id"):
                perfil_loja = self.cliente.perfil_por_id(perfis, entrega["loja_id"])

            status_antigo = self.estado.status_ultimo_visto(entrega_id)
            eh_novo = status_antigo is None

            # (1) Nova entrega (INSERT)
            if eh_novo:
                self._notificar_nova_entrega(entrega, perfil_loja, perfis, contadores)
                self.estado.registrar_status(entrega_id, entrega["status"])
                max_id = max(max_id, entrega_id)
                continue

            # (2) Status mudou (UPDATE)
            if status_antigo != entrega["status"]:
                self._notificar_status_mudou(entrega, status_antigo, perfil_loja, perfis, contadores)
                self.estado.registrar_status(entrega_id, entrega["status"])

            max_id = max(max_id, entrega_id)

        self.estado.ultimo_id_visto = max_id
        self.estado.salvar()
        return contadores

    def _notificar_nova_entrega(
        self,
        entrega: dict,
        perfil_loja: dict | None,
        perfis: list[dict[str, Any]],
        contadores: dict[str, int],
    ) -> None:
        # Avisa a loja que criou
        if perfil_loja and perfil_loja.get("telefone"):
            resp = enviar_para_telefone(
                perfil_loja["telefone"],
                mensagens.msg_nova_entrega_loja(entrega, perfil_loja),
            )
            self._registrar("nova_entrega -> loja", entrega["id"], perfil_loja["telefone"], resp, contadores)

        # Avisa o admin
        admin_jid = self._admin_jid(perfis)
        if admin_jid:
            resp = enviar(admin_jid, mensagens.msg_nova_entrega_admin(entrega, perfil_loja))
            self._registrar("nova_entrega -> admin", entrega["id"], admin_jid, resp, contadores)

        contadores["novas_entregas"] += 1

    def _notificar_status_mudou(
        self,
        entrega: dict,
        status_antigo: str,
        perfil_loja: dict | None,
        perfis: list[dict[str, Any]],
        contadores: dict[str, int],
    ) -> None:
        # Avisa a loja
        if perfil_loja and perfil_loja.get("telefone"):
            resp = enviar_para_telefone(
                perfil_loja["telefone"],
                mensagens.msg_status_mudou_loja(entrega, status_antigo, perfil_loja),
            )
            self._registrar("status_mudou -> loja", entrega["id"], perfil_loja["telefone"], resp, contadores)

        # Avisa o entregador, se houver
        if entrega.get("entregador_id"):
            perfil_entregador = self.cliente.perfil_por_id(perfis, entrega["entregador_id"])
            if perfil_entregador and perfil_entregador.get("telefone"):
                resp = enviar_para_telefone(
                    perfil_entregador["telefone"],
                    mensagens.msg_status_mudou_entregador(entrega, status_antigo, perfil_entregador),
                )
                self._registrar(
                    "status_mudou -> entregador", entrega["id"], perfil_entregador["telefone"], resp, contadores
                )

        contadores["mudancas_status"] += 1

    def _registrar(
        self, origem: str, entrega_id: int, destino: str, resposta: dict, contadores: dict[str, int]
    ) -> None:
        if resposta.get("ok"):
            self._log(f"[ok] {origem} entrega={entrega_id} para={destino}")
        else:
            contadores["falhas"] += 1
            self._log(
                f"[falha] {origem} entrega={entrega_id} para={destino}: {resposta.get('erro')}"
            )

    def rodar_loop(self) -> None:
        self._log("Despachante de notificacoes WhatsApp iniciado (Ctrl+C para parar).")
        while self._rodando:
            try:
                cont = self.processar_uma_vez()
                total = cont["novas_entregas"] + cont["mudancas_status"]
                if total or cont["falhas"]:
                    self._log(
                        f"varredura: {cont['novas_entregas']} nova(s), "
                        f"{cont['mudancas_status']} status mudado(s), "
                        f"{cont['falhas']} falha(s)"
                    )
            except Exception as exc:  # nao derruba o loop
                self._log(f"[erro] varredura falhou: {exc}")
            if self._rodando:
                time.sleep(POLL_INTERVAL_SECONDS)
        self._log("Despachante encerrado.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Despachante de notificacoes WhatsApp para o Avante Entregas."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Executa uma varredura unica e encera (ideal para cron).",
    )
    args = parser.parse_args()

    despachante = Despachante()
    if args.once:
        cont = despachante.processar_uma_vez()
        print(
            json.dumps(
                {
                    "novas_entregas": cont["novas_entregas"],
                    "mudancas_status": cont["mudancas_status"],
                    "falhas": cont["falhas"],
                },
                ensure_ascii=False,
            )
        )
    else:
        despachante.rodar_loop()


if __name__ == "__main__":
    main()
