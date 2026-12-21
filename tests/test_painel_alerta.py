import json
import random
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from comum import alerta
from comum.config import nova_metrica, registrar_metrica
from gold import gold
from painel import dados, exportar_retrato
from streaming import consumidor, produtor, tabelas
from streaming.fila import FilaBigQuery
from streaming.referencias import carregar

APP = str(Path(__file__).resolve().parents[1] / "src" / "painel" / "app.py")


def ir(app, caminho):
    """Abre a página de st.navigation com esse url_path.

    O AppTest.switch_page só acha páginas em arquivo; as do painel são funções, então escolhe pelo registro.
    """
    alvo = next(h for h, info in app._registered_pages.items() if info.get("url_pathname") == caminho)
    app._page_hash = alvo
    return app.run()


@pytest.fixture
def retrato(nuvem, tmp_path, monkeypatch):
    """Roda o pipeline inteiro no BigQuery local e exporta o retrato que o painel lê."""
    st.cache_data.clear()  # o cache é do processo, e cada teste tem seus dados
    for m in (dados, exportar_retrato):
        monkeypatch.setattr(m, "RETRATO", tmp_path / "retrato")
    gold.executar("run-gold")
    tabelas.preparar()
    refs, fila = carregar(str(tmp_path / "refs.json")), FilaBigQuery()
    eventos = list(produtor.gerar(refs, 80, 0.2, 0.2, random.Random(5)))
    produtor.produzir(fila, eventos, 10_000, 5, random.Random(5))
    while consumidor.processar_lote(fila, refs, 30, 0):
        pass
    exportar_retrato.exportar()
    return nuvem


@pytest.mark.parametrize("origem", ["oficial", "simulado", "ambos"])
def test_painel_offline_nas_tres_paginas(retrato, origem):
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.toggle[0].set_value(True).run()
    capa = {m.label: m.value for m in app.metric}
    assert not app.exception and capa["Eventos no streaming"] == "80"
    ir(app, "streaming")
    assert not app.exception and app.metric[0].value == "80" and app.button
    ir(app, "saude")
    assert not app.exception and app.success
    ir(app, "indicadores")
    app.selectbox[0].set_value(origem).run()
    assert not app.exception and bool(app.warning) == (origem != "oficial")
    app.selectbox[3].set_value("SP").run()
    assert not app.exception


def test_painel_mostra_a_falha(retrato):
    with pytest.raises(RuntimeError):
        consumidor.processar_lote(FilaBigQuery(), None, 10, 0, simular_falha=True)
    exportar_retrato.exportar()
    st.cache_data.clear()
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.toggle[0].set_value(True).run()
    ir(app, "saude")
    assert "falha controlada" in app.error[0].value


def test_versao_publica_nao_tem_como_gravar(retrato, monkeypatch):
    monkeypatch.setenv("PAINEL_SOMENTE_RETRATO", "1")
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception and not app.sidebar.toggle
    ir(app, "streaming")
    assert not app.exception and app.metric[0].value == "80" and not app.button
    from painel.app import rodar  # importar o app o executa: só depois de travar
    with pytest.raises(RuntimeError, match="nenhum script"):
        rodar("produtor.py", ["--dry-run"])


def test_site_estatico_le_o_retrato(retrato, tmp_path, monkeypatch):
    from painel import exportar_site
    monkeypatch.setattr(exportar_site, "SITE", tmp_path / "site")
    exportar_site.exportar()
    site = tmp_path / "site"
    ler = lambda nome: json.loads((site / nome).read_text(encoding="utf-8"))  # noqa: E731
    assert ler("resumo.json")["capa"]["streaming"]["recebidos"] == 80
    uf = ler("uf.json")
    assert "municipio" not in {linha[uf["indicadores"]["colunas"].index("nivel")] for linha in uf["indicadores"]["linhas"]}
    assert list((site / "municipios").glob("*.json")) and (site / "uf.topojson").exists()
    assert ler("streaming.json")["motivos"] and ler("saude.json")["ultimas"]
    assert not any("projeto-teste" in f.read_text(encoding="utf-8") for f in site.rglob("*.json"))

def test_saude_acusa_falha_do_gold_e_nao_exige_streaming(nuvem, monkeypatch, capsys):
    from types import SimpleNamespace
    from google.api_core.exceptions import NotFound
    from monitoramento import saude
    antiga = datetime.now(timezone.utc) - timedelta(days=400)

    class Metadados:
        query = staticmethod(nuvem.query)
        get_table = staticmethod(lambda t: SimpleNamespace(modified=antiga, expires=None))

        @staticmethod
        def list_tables(ds):
            if ds.endswith((".gold", ".streaming")):
                raise NotFound(ds)
            return ["t"]

    alertas = []
    monkeypatch.setattr(saude, "client", Metadados)
    monkeypatch.setattr(saude, "enviar_alerta", alertas.append)
    for etapa in saude.ETAPAS:
        for tabela in saude.TABELAS_FONTE:
            registrar_metrica({**nova_metrica("r", etapa, tabela), "status": "SUCESSO"})
    assert saude.main() == 0 and "dataset ainda não criado" in capsys.readouterr().out
    registrar_metrica({**nova_metrica("r", "gold", "indicador_uf"), "erro": "quebrou"})
    assert saude.main() == 1 and "a última execução de gold" in alertas[0]
    assert "quebrou" not in alertas[0] and "quebrou" in capsys.readouterr().out


@pytest.mark.parametrize("formato", ["ntfy", "json"])
def test_formato_do_alerta(monkeypatch, formato):
    recebidos = []

    class Webhook(BaseHTTPRequestHandler):
        def do_POST(self):
            corpo = self.rfile.read(int(self.headers["Content-Length"])).decode()
            recebidos.append((self.headers["Title"], corpo))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Webhook)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    monkeypatch.setenv("ALERTA_WEBHOOK_URL", f"http://127.0.0.1:{servidor.server_port}")
    monkeypatch.setenv("ALERTA_FORMATO", formato)
    mensagem = "Falha em projeto-teste.silver"
    assert alerta.enviar_alerta(mensagem)
    servidor.shutdown()
    titulo, corpo = recebidos[0]
    if formato == "ntfy":
        assert titulo and corpo == "Falha em <projeto>.silver"
    else:
        assert titulo is None and json.loads(corpo) == {"content": mensagem, "text": mensagem}


def test_alerta_no_whatsapp_sem_o_projeto(monkeypatch):
    chamadas = []

    class Resposta:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(alerta.requests, "get", lambda url, **kw: chamadas.append(kw["params"]) or Resposta())
    monkeypatch.delenv("ALERTA_WEBHOOK_URL", raising=False)
    alerta.enviar_alerta("Falha em projeto-teste.silver")
    assert chamadas == []  # sem telefone e apikey, não tenta
    monkeypatch.setenv("ALERTA_WHATSAPP_TELEFONE", "+5500000000000")
    monkeypatch.setenv("ALERTA_WHATSAPP_APIKEY", "123")
    alerta.enviar_alerta("Falha em projeto-teste.silver")
    assert chamadas[0]["text"] == "Alerta do pipeline: Falha em <projeto>.silver"


def test_evidencias_sem_o_nome_do_projeto(retrato, tmp_path, monkeypatch):
    from monitoramento import evidencias_streaming_gold as ev
    monkeypatch.setattr(ev, "client", retrato)
    monkeypatch.setattr(ev, "PASTA", tmp_path)
    monkeypatch.setattr(ev, "consulta", lambda sql: ev.tabela_md([vars(x) for x in retrato.query(sql).result()]))
    monkeypatch.setattr(ev, "inventario", lambda ds: "")
    with pytest.raises(RuntimeError):
        consumidor.processar_lote(FilaBigQuery(), None, 10, 0, simular_falha=True)
    ev.main()
    streaming, gold_md = ((tmp_path / p / "execucao.md").read_text(encoding="utf-8") for p in ("streaming", "gold"))
    assert "falha controlada" in streaming and "municipio_inexistente" in streaming
    assert "sem meta" in gold_md and "projeto-teste" not in streaming + gold_md
    assert ev.celula("projeto-teste|x") == "<projeto>\\|x"


@pytest.mark.parametrize("script", ["gold/gold.py", "streaming/produtor.py", "streaming/consumidor.py",
                                    "painel/exportar_retrato.py", "painel/exportar_site.py",
                                    "monitoramento/evidencias_streaming_gold.py",
                                    "monitoramento/saude.py", "orquestracao/pipeline.py",
                                    "infra/infra.py", "qualidade/validacao_cruzada.py"])
def test_scripts_importam_como_no_terminal(script):
    """O terminal põe a pasta do script em sys.path[0]; os outros testes importam pelo pacote."""
    import subprocess
    import sys
    src = Path(APP).parents[1]
    codigo = ("import sys, runpy; from unittest.mock import MagicMock; from google.cloud import bigquery; "
              f"bigquery.Client = MagicMock; sys.path[0] = {str((src / script).parent)!r}; "
              f"runpy.run_path({str(src / script)!r}, run_name='importado')")
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                       env={"GCP_PROJECT_ID": "x", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})
    assert r.returncode == 0, r.stderr[-800:]
