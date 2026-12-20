import json
import random
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from gold import gold
from streaming import consumidor, produtor, referencias, tabelas
from streaming.eventos import EventoInvalido, latencia_ms, validar
from streaming.fila import FilaBigQuery, FilaMemoria

INSTANTE = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
REFS = referencias.Referencias(
    municipios={"3500001": "SP", "3500002": "SP"}, ufs=["DF", "SP"], redes=["2", "3", "5"], series=["2"],
    anos=[2023, 2024, 2025], anos_meta=list(range(2024, 2031)),
    chaves=[["3500001", "SP", "2", "3"], [None, "SP", "2", "5"]])


def evento(**mudancas):
    """Evento válido, produzido há 3 segundos. O valor 'REMOVER' tira o campo."""
    e = {"event_id": str(uuid.uuid4()), "schema_version": "1.0", "tipo_evento": "atualizacao_indicador",
         "id_municipio": "3500001", "ano": 2024, "rede": "3", "serie": "2", "valor": 55.5,
         "produced_at": (datetime.now(timezone.utc) - timedelta(seconds=3)).isoformat(), "origem": "simulado"}
    e.update(mudancas)
    return {k: v for k, v in e.items() if v != "REMOVER"}


def motivo(payload):
    with pytest.raises(EventoInvalido) as erro:
        validar(payload, REFS, datetime.now(timezone.utc), 5)
    return str(erro.value)


@pytest.mark.parametrize("mudancas,esperado", [
    ({"id_municipio": "9999999"}, "municipio_inexistente"),
    ({"id_municipio": 3500001}, "municipio_inexistente"),
    ({"id_municipio": "REMOVER", "sigla_uf": "XX"}, "uf_inexistente"),
    ({"id_municipio": "REMOVER"}, "campo_faltando:id_municipio_ou_sigla_uf"),
    ({"sigla_uf": "SP"}, "territorio_ambiguo"),
    ({"valor": None}, "valor_nulo"),
    ({"valor": "50"}, "valor_nao_numerico"),
    ({"valor": True}, "valor_nao_numerico"),
    ({"valor": float("nan")}, "valor_nao_numerico"),
    ({"valor": -0.1}, "valor_fora_de_0_a_100"),
    ({"valor": 100.1}, "valor_fora_de_0_a_100"),
    ({"valor": 10 ** 400}, "valor_fora_de_0_a_100"),
    ({"rede": "9"}, "rede_fora_do_dicionario"),
    ({"serie": "99"}, "serie_fora_do_dicionario"),
    ({"ano": "2024"}, "ano_invalido"),
    ({"ano": 2999}, "ano_invalido"),
    ({"tipo_evento": "atualizacao_meta", "ano": 2023}, "ano_invalido"),
    ({"produced_at": "ontem"}, "produced_at_invalido"),
    ({"produced_at": "2026-01-01T00:00:00"}, "produced_at_sem_fuso"),
    ({"produced_at": "2999-01-01T00:00:00+00:00"}, "produced_at_no_futuro"),
    ({"event_id": "abc"}, "event_id_invalido"),
    ({"event_id": 7}, "event_id_invalido"),
    ({"schema_version": "2.0"}, "schema_version_desconhecida"),
    ({"tipo_evento": "outro"}, "tipo_evento_desconhecido"),
    ({"origem": "oficial"}, "origem_invalida"),
    ({"valor": "REMOVER"}, "campo_faltando:valor"),
], ids=lambda x: x if isinstance(x, str) else "")
def test_invalido_rejeitado_com_o_motivo_certo(mudancas, esperado):
    assert motivo(json.dumps(evento(**mudancas))) == esperado


@pytest.mark.parametrize("payload", ['{"event_id": "a', "", "[1, 2]", "null"])
def test_json_malformado(payload):
    assert motivo(payload) == "json_malformado"


def test_limites_da_faixa_sao_validos():
    for valor in (0, 100):
        assert validar(json.dumps(evento(valor=valor)), REFS, datetime.now(timezone.utc), 5)["valor"] == valor


def test_latencia():
    assert latencia_ms(INSTANTE, INSTANTE + timedelta(seconds=1.5)) == 1500
    assert latencia_ms(INSTANTE, INSTANTE + timedelta(microseconds=1)) > 0


def test_todo_defeito_do_produtor_e_rejeitado():
    rng = random.Random(1)
    for defeito in produtor.INVALIDOS:
        for _ in range(20):
            motivo(produtor.estragar(produtor.novo_evento(REFS, rng), defeito, rng))


def test_produtor_respeita_quantidade_e_categorias():
    eventos = list(produtor.gerar(REFS, 200, 0.2, 0.2, random.Random(1)))
    assert len(eventos) == 200 and {c for c, _ in eventos} == {"valido", "invalido", "duplicado"}
    for categoria, payload in eventos:
        if categoria != "invalido":
            validar(payload, REFS, datetime.now(timezone.utc), 5)


@pytest.fixture
def pronto(nuvem):
    tabelas.preparar()
    return nuvem


def lote(fila, maximo=100, **k):
    return consumidor.processar_lote(fila, REFS, maximo, 0, **k)


def test_duplicado_no_lote_e_entre_lotes(pronto):
    fila, a = FilaMemoria(), json.dumps(evento())
    fila.publicar([a, a, json.dumps(evento(ano=2025))])
    r = lote(fila)
    assert (r["recebidos"], r["validos"], r["duplicados"]) == (3, 2, 1)
    fila.publicar([a])
    r = lote(fila)
    assert (r["validos"], r["duplicados"]) == (0, 1)
    assert len(pronto.linhas("gold.eventos_simulados")) == 2


def test_invalido_nao_bloqueia_a_correcao_com_o_mesmo_id(pronto):
    fila, e = FilaMemoria(), evento()
    fila.publicar([json.dumps({**e, "valor": None}), json.dumps(e)])
    r = lote(fila)
    assert (r["validos"], r["invalidos"], r["duplicados"]) == (1, 1, 0)
    assert [x.motivo for x in pronto.linhas("streaming.quarentena")] == ["valor_nulo"]


@pytest.mark.parametrize("etapa", ["atualizar_eventos_simulados", "confirmar"])
def test_queda_no_meio_do_lote_nao_muda_o_resultado(pronto, monkeypatch, etapa):
    def cair(*args):
        raise OSError("queda")

    fila, a = FilaMemoria(), json.dumps(evento())
    fila.publicar([a, a, "lixo"])
    with monkeypatch.context() as m:
        m.setattr(fila if etapa == "confirmar" else consumidor, etapa, cair)
        with pytest.raises(OSError):
            lote(fila)
    assert fila.ponteiro == 0 and len(pronto.alertas) == 1
    r = lote(fila)  # o mesmo lote é entregue de novo
    assert (r["validos"], r["invalidos"], r["duplicados"]) == (1, 1, 1)
    assert fila.ponteiro == 3 and lote(fila) is None
    assert [x.status for x in pronto.linhas("streaming.eventos_bronze", "ORDER BY sequencia")] == [
        "valido", "duplicado", "invalido"]
    assert len(pronto.linhas("gold.eventos_simulados")) == 1


def test_fila_bigquery_ponteiro_e_sequencia(pronto):
    fila = FilaBigQuery()
    fila.publicar(["a", "b"])
    fila.publicar(["c"])
    assert [m.payload for m in fila.receber(2)] == ["a", "b"] == [m.payload for m in fila.receber(2)]
    fila.confirmar(2, "lote")
    assert [m.payload for m in FilaBigQuery().receber(10)] == ["c"]
    fila.confirmar(3, "lote")
    pronto.con.execute('DELETE FROM "projeto-teste".streaming.fila_eventos')  # a fila expirou, o controle não
    nova = FilaBigQuery()
    nova.publicar(["d"])
    assert [m.payload for m in nova.receber(10)] == ["d"]


def test_ponta_a_ponta_ate_o_gold(pronto):
    fila = FilaBigQuery()
    agora = datetime.now(timezone.utc)
    fila.publicar([
        json.dumps(evento(valor=85, produced_at=(agora - timedelta(seconds=3)).isoformat())),
        json.dumps(evento(valor=10, produced_at=(agora - timedelta(seconds=9)).isoformat())),  # chegou atrasado
        json.dumps(evento(tipo_evento="atualizacao_meta", ano=2025, valor=70)),
        json.dumps(evento(tipo_evento="nova_medicao", ano=2026, valor=50))])
    gold.executar("antes")
    oficiais = sorted(map(str, pronto.linhas("gold.vw_indicadores", "WHERE origem = 'oficial'")))
    r = lote(fila)
    assert r["validos"] == 4 and 3000 <= r["latencia_p50_ms"] < 60000
    assert r["latencia_gold_p50_ms"] > r["latencia_p50_ms"]

    for t in ("streaming.eventos_bronze", "gold.eventos_simulados", "gold.vw_indicadores",
              "gold.vw_meta_vs_resultado", "gold.indicador_municipio", "gold.indicador_uf", "gold.meta_vs_resultado"):
        linhas = pronto.linhas(t)
        assert linhas and {x.origem for x in linhas} <= {"oficial", "simulado"}, t
    assert oficiais == sorted(map(str, pronto.linhas("gold.vw_indicadores", "WHERE origem = 'oficial'")))

    sim = {x.ano: x for x in pronto.linhas("gold.vw_meta_vs_resultado", "WHERE origem = 'simulado'")}
    # Vale o evento produzido por último, e não o último a chegar
    assert (sim[2024].resultado, sim[2024].meta, sim[2024].situacao) == (85, 80, "atingiu")
    assert (sim[2024].origem_resultado, sim[2024].origem_meta) == ("simulado", "oficial")
    assert (sim[2025].resultado, sim[2025].meta, sim[2025].origem_resultado) == (75, 70, "oficial")
    assert (sim[2026].resultado, sim[2026].situacao) == (50, "sem meta")

    m = pronto.linhas("bronze.metricas_execucao", "WHERE etapa = 'streaming'")
    assert [(x.status, x.linhas_entrada, x.linhas_saida) for x in m] == [("SUCESSO", 4, 4)]
    assert len(pronto.linhas("streaming.metricas_lote")) == 1


def test_falha_controlada(pronto):
    with pytest.raises(RuntimeError):
        lote(FilaMemoria(), simular_falha=True)
    assert "RuntimeError" in pronto.alertas[0]
    assert pronto.linhas("bronze.metricas_execucao")[0].status == "FALHA"


def test_referencias_da_silver_e_do_cache(nuvem, tmp_path):
    cache = str(tmp_path / "x" / "refs.json")
    refs = referencias.carregar(cache)
    assert refs.origem == "silver" and refs.municipios["3500001"] == "SP" and 2024 in refs.anos_meta
    nuvem.con.execute('DROP TABLE "projeto-teste".silver.indicador_uf')
    de_novo = referencias.carregar(cache)
    assert de_novo.origem == "cache" and de_novo.chaves == refs.chaves
    with pytest.raises(Exception):
        referencias.carregar(str(tmp_path / "nao-existe.json"))


def test_produtor_e_consumidor_em_micro_lotes(pronto):
    fila = FilaBigQuery()
    eventos = list(produtor.gerar(REFS, 60, 0.2, 0.2, random.Random(3)))
    contagem = produtor.produzir(fila, eventos, 10_000, 5, random.Random(3))
    resumos = []
    while r := lote(fila, 25):
        resumos.append(r)
    assert [r["recebidos"] for r in resumos] == [25, 25, 10]
    for status, categoria in [("validos", "valido"), ("invalidos", "invalido"), ("duplicados", "duplicado")]:
        assert sum(r[status] for r in resumos) == contagem[categoria]
