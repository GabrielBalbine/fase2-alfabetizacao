"""Testa o alerta sem depender de um canal real e sem gravar nada no BigQuery.

Uso:
    python src/monitoramento/testar_alerta.py

1. Sobe um webhook falso em 127.0.0.1, envia um alerta e mede o tempo até ele chegar.
2. Envia para um endereço fora do ar e confere que o pipeline não quebra por causa disso.
3. Roda o fluxo da Silver com uma regra bloqueante falhando (construção e publicação substituídas
   por funções vazias) e confere que a Silver não é publicada e que o alerta é disparado.
"""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum e src/silver

recebidos = []


class WebhookFalso(BaseHTTPRequestHandler):
    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        recebidos.append((time.perf_counter(), corpo))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def main():
    servidor = HTTPServer(("127.0.0.1", 0), WebhookFalso)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    os.environ["ALERTA_WEBHOOK_URL"] = f"http://127.0.0.1:{servidor.server_port}/webhook"

    from comum.alerta import enviar_alerta
    print("1. Webhook falso")
    t0 = time.perf_counter()
    assert enviar_alerta("Teste: regra bloqueante falhou (simulação local)")
    chegada, corpo = recebidos[-1]
    print(f"   recebido em {(chegada - t0) * 1000:.0f} ms, campos {sorted(corpo)}")

    print("2. Webhook fora do ar")
    os.environ["ALERTA_WEBHOOK_URL"] = "http://127.0.0.1:9/fora-do-ar"
    assert enviar_alerta("Teste com webhook fora do ar") is False
    print("   o envio falhou sem interromper o processo")

    print("3. Silver com regra bloqueante falhando")
    sys.argv = ["silver.py"]
    import silver.silver as s  # carrega o .env; o endereço falso é definido depois, para nunca usar o canal real
    os.environ["ALERTA_WEBHOOK_URL"] = f"http://127.0.0.1:{servidor.server_port}/webhook"
    publicadas = []
    s.client.create_dataset = lambda *a, **k: None
    s.construir = lambda *a, **k: None
    s.validar = lambda run_id, prefixo: ["chave_unica_teste"]
    s.promover = lambda nome, run_id: publicadas.append(nome)
    antes = len(recebidos)
    try:
        s.executar("teste-local")
        raise AssertionError("a Silver deveria ter parado")
    except SystemExit as e:
        print(f"   parou com: {e}")
    assert not publicadas, "nenhuma tabela pode ser publicada"
    assert len(recebidos) == antes + 1, "o alerta deveria ter chegado ao webhook"
    print("   nenhuma tabela publicada e o alerta chegou ao webhook")
    servidor.shutdown()
    print("Todos os testes do alerta passaram.")


if __name__ == "__main__":
    main()
