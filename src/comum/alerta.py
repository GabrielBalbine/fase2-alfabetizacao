"""Envio de alerta de falha por webhook (Discord, Slack, Google Chat ou Teams).

O endereço do webhook fica no .env (ALERTA_WEBHOOK_URL), nunca no código, e não é impresso.
Sem webhook configurado, o alerta só aparece no terminal e o pipeline segue o fluxo normal.
"""
import os
import requests


def enviar_alerta(mensagem: str) -> bool:
    print(f"[ALERTA] {mensagem}")
    url = os.environ.get("ALERTA_WEBHOOK_URL")
    if not url:
        print("[ALERTA] não enviado: ALERTA_WEBHOOK_URL não está configurado no .env")
        return False
    try:
        # "content" é o campo do Discord; "text" é o do Slack, Google Chat e Teams
        resposta = requests.post(url, json={"content": mensagem[:1900], "text": mensagem}, timeout=10)
        resposta.raise_for_status()
        print("[ALERTA] enviado ao webhook")
        return True
    except Exception as e:
        print(f"[ALERTA] falha ao enviar ao webhook: {type(e).__name__}")
        return False
