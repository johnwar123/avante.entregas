"""Pacote de notificacoes por WhatsApp para o Avante Entregas.

Detecta mudancas em public.entregas (INSERT de nova entrega e UPDATE de
status) e despacha mensagens via Hermes (`hermes send --to whatsapp:...`),
sem agente, sem LLM e sem custo de tokens.
"""

__all__ = ["config", "cliente", "estado", "mensagens", "enviar_whatsapp", "despachante"]
