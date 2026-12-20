"""Envio de alerta de falha por webhook (Discord, Slack, Google Chat ou Teams).

O endereço do webhook fica no .env (ALERTA_WEBHOOK_URL), nunca no código, e não é impresso.
Com ALERTA_FORMATO=ntfy, envia texto puro com título e prioridade em cabeçalhos (https://ntfy.sh).
O tópico do ntfy é público para quem souber o nome: a mensagem não deve levar dados sensíveis.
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
        if os.environ.get("ALERTA_FORMATO") == "ntfy":
            # O tópico é público, e mensagens de erro do BigQuery citam o projeto
            projeto = os.environ.get("GCP_PROJECT_ID")
            texto = mensagem.replace(projeto, "<projeto>") if projeto else mensagem
            # Cabeçalho HTTP só aceita ASCII com segurança; acima de 4 KB o ntfy transforma o texto em anexo
            resposta = requests.post(url, data=texto[:1900].encode("utf-8"), timeout=10,
                                     headers={"Title": "Alerta do pipeline de alfabetizacao", "Priority": "high"})
        else:
            # "content" é o campo do Discord; "text" é o do Slack, Google Chat e Teams
            resposta = requests.post(url, json={"content": mensagem[:1900], "text": mensagem}, timeout=10)
        resposta.raise_for_status()
        print("[ALERTA] enviado ao webhook")
        return True
    except Exception as e:
        print(f"[ALERTA] falha ao enviar ao webhook: {type(e).__name__}")
        return False
