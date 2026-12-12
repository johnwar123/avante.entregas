"""Persistencia do estado de mudancas já processadas.

Grava em JSON o ultimo id de entrega visto e o ultimo status por entrega,
para que varreduras subsequentes nao dupliquem notificacoes.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

from .config import ESTADO_PATH


class Estado:
    def __init__(self, caminho: str = ESTADO_PATH) -> None:
        self.caminho = caminho
        self._dados: Dict[str, Any] = self._carregar()

    def _carregar(self) -> Dict[str, Any]:
        if not os.path.exists(self.caminho):
            return {"ultimo_id_visto": 0, "status_por_entrega": {}}
        try:
            with open(self.caminho, "r", encoding="utf-8") as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                return {"ultimo_id_visto": 0, "status_por_entrega": {}}
            dados.setdefault("ultimo_id_visto", 0)
            dados.setdefault("status_por_entrega", {})
            return dados
        except (json.JSONDecodeError, OSError):
            return {"ultimo_id_visto": 0, "status_por_entrega": {}}

    def salvar(self) -> None:
        os.makedirs(os.path.dirname(self.caminho) or ".", exist_ok=True)
        tmp = self.caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._dados, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.caminho)

    @property
    def ultimo_id_visto(self) -> int:
        return int(self._dados.get("ultimo_id_visto", 0))

    @ultimo_id_visto.setter
    def ultimo_id_visto(self, valor: int) -> None:
        self._dados["ultimo_id_visto"] = int(valor)

    def status_ultimo_visto(self, entrega_id: int) -> str | None:
        return self._dados["status_por_entrega"].get(str(entrega_id))

    def registrar_status(self, entrega_id: int, status: str) -> None:
        self._dados["status_por_entrega"][str(entrega_id)] = status

    def remover_status(self, entrega_id: int) -> None:
        self._dados["status_por_entrega"].pop(str(entrega_id), None)
