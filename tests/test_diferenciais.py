"""Validação cruzada, orquestração e infraestrutura como código."""
from datetime import datetime
from types import SimpleNamespace

import pytest
from google.api_core.exceptions import BadRequest, NotFound, ServiceUnavailable

from infra import infra
from orquestracao import pipeline
from qualidade import validacao_cruzada as vc


# ---------- validação cruzada ----------

def test_taxa_recalculada_conferida_a_mao(nuvem):
    linhas = {(r.nivel, r.id_territorio, r.ano, r.rede): r for r in nuvem.query(vc.sql_comparacao()).result()}
    mun = linhas["municipio", "3500001", 2024, "3"]
    assert (round(mun.recalculada, 2), mun.alunos) == (66.67, 3)  # 2 de 3 alunos, todos com peso 1
    uf = linhas["uf", "SP", 2024, "3"]
    assert round(uf.recalculada, 2) == 91.67                      # (2 + 9) / 12: os 5 ausentes não contam
    assert round(uf.diferenca, 2) == 20.67                        # contra a oficial, 71
    assert linhas["municipio", "3500001", 2024, "5"].recalculada == 80  # rede 5 = estadual (2) + municipal (3): 4 de 5
    assert linhas["municipio", "5300001", 2024, "3"].recalculada is None  # sem aluno no microdado


def test_validacao_cruzada_reprova_e_registra(nuvem, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(vc, "client", nuvem)
    monkeypatch.setattr(vc, "SAIDA", tmp_path / "v.md")
    monkeypatch.setattr(vc.sys, "argv", ["x"])
    assert vc.main() == 1 and "REPROVADO" in capsys.readouterr().out
    assert "projeto-teste" not in (tmp_path / "v.md").read_text(encoding="utf-8")
    assert vc.reprovados([SimpleNamespace(nivel="uf", ano=2024, rede="5", media=0.01)]) == []
    assert vc.reprovados([SimpleNamespace(nivel="uf", ano=2024, rede="5", media=None)])  # sem par não é aprovação


# ---------- orquestração ----------

@pytest.fixture
def etapas(monkeypatch):
    """Etapas falsas: `roteiro` diz o erro de cada tentativa e `rodou` guarda a ordem das chamadas."""
    o = SimpleNamespace(roteiro={}, rodou=[], alertas=[], esperas=[], em_dia=set())

    def falsa(nome):
        def rodar(run_id, forcar):
            o.rodou.append(nome)
            erros = o.roteiro.get(nome, [])
            if erros:
                raise erros.pop(0)
        return rodar
    monkeypatch.setattr(pipeline, "RODAR", {e: falsa(e) for e in pipeline.DEPENDE_DE})
    monkeypatch.setattr(pipeline, "novidade", lambda e: None if e in o.em_dia else "teste")
    monkeypatch.setattr(pipeline, "enviar_alerta", o.alertas.append)
    monkeypatch.setattr(pipeline.time, "sleep", o.esperas.append)
    return o


TODAS = list(pipeline.DEPENDE_DE)


def test_ordem_e_etapa_em_dia(etapas):
    etapas.em_dia = {"bronze"}
    assert pipeline.executar(TODAS[::-1]) == {"bronze": "EM DIA", "silver": "SUCESSO", "gold": "SUCESSO", "saude": "SUCESSO"}
    assert etapas.rodou == ["silver", "gold", "saude"]


def test_erro_passageiro_tenta_de_novo_com_espera_crescente(etapas):
    etapas.roteiro = {"gold": [ServiceUnavailable("x"), ServiceUnavailable("x")]}
    assert pipeline.executar(["gold"]) == {"gold": "SUCESSO"}
    assert etapas.rodou == ["gold"] * 3 and etapas.esperas == [30, 60] and not etapas.alertas


@pytest.mark.parametrize("erro, chamadas, alertas", [
    (ServiceUnavailable("x"), 3, 1),  # esgota as tentativas
    (BadRequest("x"), 1, 1),          # repetir não resolve
    (SystemExit("regra bloqueante"), 1, 0)])  # a própria etapa já alertou
def test_falha_bloqueia_quem_depende_e_a_saude_roda(etapas, erro, chamadas, alertas):
    etapas.roteiro = {"silver": [erro] * 3}
    assert pipeline.executar(TODAS) == {"bronze": "SUCESSO", "silver": "FALHA", "gold": "BLOQUEADA", "saude": "SUCESSO"}
    assert etapas.rodou == ["bronze"] + ["silver"] * chamadas + ["saude"] and len(etapas.alertas) == alertas


def test_novidade_compara_com_a_etapa_anterior(monkeypatch):
    def m(etapa, hora):
        t = datetime(2026, 12, 20, hora)
        return SimpleNamespace(run_id=f"{etapa}{hora}", etapa=etapa, tabela="t", inicio=t, fim=t, status="SUCESSO", erro=None)
    metricas = [m("silver", 14), m("gold", 17)]
    monkeypatch.setattr(pipeline.saude, "ler_metricas", lambda: metricas)
    assert pipeline.novidade("gold") is None
    metricas.append(m("silver", 18))
    assert pipeline.novidade("gold") == "silver mais nova"


def test_retentativa_da_bronze_nao_repete_tabela_que_ja_entrou(monkeypatch):
    fonte = datetime(2026, 12, 7)
    ingeridas = {t: datetime(2026, 12, 20) for t in pipeline.ingestao_bronze.TABELAS if t != "uf"}
    monkeypatch.setattr(pipeline.saude, "ler_metricas", list)
    monkeypatch.setattr(pipeline.saude, "ultima_ingestao_por_tabela", lambda m: ingeridas)
    monkeypatch.setattr(pipeline.saude, "client", SimpleNamespace(get_table=lambda n: SimpleNamespace(modified=fonte)))
    chamadas = []
    monkeypatch.setattr(pipeline.ingestao_bronze, "ingerir_com_metricas", lambda t, r: chamadas.append(t))
    pipeline.rodar_bronze("run", False)
    assert chamadas == ["uf"]


def test_agendamento_diario():
    agora = datetime(2026, 12, 31, 6, 0)
    assert pipeline.proxima(agora, "06:30") == datetime(2026, 12, 31, 6, 30)
    assert pipeline.proxima(agora, "06:00") == datetime(2027, 1, 1, 6, 0)


# ---------- infraestrutura ----------

class Nuvem:
    def __init__(self):
        self.d, self.t = {}, {}

    def _obter(self, onde, nome):
        if nome not in onde:
            raise NotFound(nome)
        return onde[nome]

    def get_dataset(self, nome): return self._obter(self.d, nome)
    def get_table(self, nome): return self._obter(self.t, nome)
    def create_dataset(self, d): self.d[f"{d.project}.{d.dataset_id}"] = d
    def create_table(self, t): self.t[f"{t.project}.{t.dataset_id}.{t.table_id}"] = t
    def update_table(self, t, campos): assert campos == ["schema"]


def test_infra_cria_do_zero_e_depois_nao_ha_diferenca(monkeypatch):
    monkeypatch.setattr(infra, "client", nuvem := Nuvem())
    monkeypatch.setattr(infra.sys, "argv", ["infra.py"])
    assert infra.main() == 0 and not nuvem.d  # o plano não altera nada
    monkeypatch.setattr(infra.sys, "argv", ["infra.py", "--aplicar"])
    assert infra.main() == 0
    assert len(nuvem.d) == 4 and len(nuvem.t) == len(infra.TABELAS) and infra.planejar() == []


def test_infra_acrescenta_coluna_e_recusa_conflito(monkeypatch):
    monkeypatch.setattr(infra, "client", nuvem := Nuvem())
    monkeypatch.setattr(infra.sys, "argv", ["infra.py", "--aplicar"])
    infra.main()
    tabela = nuvem.t["projeto-teste.bronze.metricas_execucao"]
    tabela.schema = tabela.schema[:-1]
    assert [p[0] for p in infra.planejar()] == ["ALTERAR"]
    assert infra.main() == 0 and infra.planejar() == []
    next(iter(nuvem.d.values())).location = "EU"
    tabela.schema = tabela.schema[:-1]
    assert infra.main() == 1 and [p[0] for p in infra.planejar()] == ["CONFLITO", "ALTERAR"]  # nada foi aplicado
