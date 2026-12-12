"""Templates de mensagem (portugues, sem acento) para notificacoes WhatsApp."""

def formatar_moeda(valor) -> str:
    try:
        return f"R$ {float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "R$ 0,00"

def msg_nova_entrega_loja(entrega: dict, perfil_loja: dict | None) -> str:
    """Notifica a loja que criou a entrega."""
    nome = perfil_loja.get("nome", "Loja") if perfil_loja else "Loja"
    return (
        "🚚 *Nova entrega criada*\n\n"
        f"ID: {entrega['id']}\n"
        f"Loja: {nome}\n"
        f"Coleta: {entrega['endereco_coleta']}\n"
        f"Entrega: {entrega['endereco_entrega']}\n"
        f"Valor: {formatar_moeda(entrega['valor_corrida'])}\n"
        f"Status: pendente\n"
        f"Criado em: {entrega['criado_em']}\n"
    )

def msg_nova_entrega_admin(entrega: dict, perfil_loja: dict | None) -> str:
    """Notifica o admin sobre uma nova entrega cadastrada."""
    nome = perfil_loja.get("nome", "Loja") if perfil_loja else "Loja"
    telefone = perfil_loja.get("telefone", "-") if perfil_loja else "-"
    return (
        "🚚 *Nova entrega cadastrada*\n\n"
        f"ID: {entrega['id']}\n"
        f"Loja: {nome} ({telefone})\n"
        f"Coleta: {entrega['endereco_coleta']}\n"
        f"Entrega: {entrega['endereco_entrega']}\n"
        f"Valor: {formatar_moeda(entrega['valor_corrida'])}\n"
        f"Status: pendente\n"
    )

def msg_status_mudou_loja(entrega: dict, status_antigo: str, perfil_loja: dict | None) -> str:
    """Notifica a loja sobre mudanca de status da entrega dela."""
    nome = perfil_loja.get("nome", "Loja") if perfil_loja else "Loja"
    return (
        "📦 *Status da entrega atualizado*\n\n"
        f"ID: {entrega['id']}\n"
        f"Loja: {nome}\n"
        f"Status: {status_antigo} → {entrega['status']}\n"
        f"Coleta: {entrega['endereco_coleta']}\n"
        f"Entrega: {entrega['endereco_entrega']}\n"
        f"Valor: {formatar_moeda(entrega['valor_corrida'])}\n"
    )

def msg_status_mudou_entregador(entrega: dict, status_antigo: str, perfil_entregador: dict | None) -> str:
    """Notifica o entregador sobre mudanca de status da corrida dele."""
    nome = perfil_entregador.get("nome", "Entregador") if perfil_entregador else "Entregador"
    return (
        "📦 *Status da sua corrida atualizado*\n\n"
        f"ID: {entrega['id']}\n"
        f"Entregador: {nome}\n"
        f"Status: {status_antigo} → {entrega['status']}\n"
        f"Coleta: {entrega['endereco_coleta']}\n"
        f"Entrega: {entrega['endereco_entrega']}\n"
        f"Valor: {formatar_moeda(entrega['valor_corrida'])}\n"
    )
