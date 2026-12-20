import uuid

import pytest

from gold import gold
from gold.modelos import TABELAS_GOLD

TABELAS = [f"gold.{t}" for t in TABELAS_GOLD]
SILVER = '"projeto-teste".silver'


@pytest.fixture
def publicado(nuvem):
    gold.executar("run-1")
    return nuvem


def um(nuvem, tabela, filtro):
    linhas = nuvem.linhas(tabela, f"WHERE {filtro}")
    assert len(linhas) == 1, linhas
    return linhas[0]


def meta(nuvem, territorio, ano, rede):
    return um(nuvem, "gold.meta_vs_resultado", f"id_territorio = '{territorio}' AND ano = {ano} AND rede = '{rede}'")


def test_media_ponderada_conferida_a_mao(publicado):
    r = um(publicado, "gold.indicador_uf", "ano = 2024 AND sigla_uf = 'SP' AND rede = '3'")
    assert (r.taxa_ponderada, r.peso_alunos) == (50, 12)  # (80 x 3 + 40 x 9) / 12, pelo peso amostral
    assert r.taxa_ponderada_alunos_avaliados == 70        # (80 x 3 + 40 x 1) / 4
    assert r.alunos_avaliados == 4                        # os 5 ausentes não contam
    assert r.media_simples_municipios == 60               # (80 + 40) / 2: não é o indicador
    assert r.diferenca_ponderada_pp == -21                # contra a taxa oficial, 71


def test_rede_composta_soma_estadual_e_municipal(publicado):
    r = um(publicado, "gold.indicador_municipio", "ano = 2024 AND id_municipio = '3500001' AND rede = '5'")
    assert r.alunos_avaliados == 5


def test_evolucao_temporal(publicado):
    r = um(publicado, "gold.indicador_municipio", "ano = 2025 AND id_municipio = '3500001' AND rede = '3'")
    assert (r.ano_anterior, r.taxa_anterior, r.variacao_pp) == (2024, 80, -5)
    r = um(publicado, "gold.indicador_uf", "ano = 2024 AND sigla_uf = 'SP' AND rede = '3'")
    assert (r.ano_anterior, r.variacao_pp) == (2023, 6)


def test_meta_usa_a_trajetoria_anterior_ao_resultado(publicado):
    r = meta(publicado, "3500001", 2024, "3")
    assert (r.meta, r.ano_referencia_meta, r.situacao) == (80, 2023, "atingiu")  # a de 2024 (99) não é anterior
    r = meta(publicado, "3500001", 2025, "3")
    assert (r.meta, r.ano_referencia_meta, r.situacao, r.distancia_pp) == (81, 2024, "não atingiu", -6)


def test_meta_so_casa_na_mesma_rede(publicado):
    for rede in ("2", "5"):
        r = meta(publicado, "3500001", 2024, rede)
        assert (r.meta, r.situacao) == (None, "sem meta")
    assert meta(publicado, "SP", 2024, "3").situacao == "sem meta"
    assert meta(publicado, "SP", 2024, "5").situacao == "atingiu"


def test_meta_so_casa_na_mesma_serie(nuvem):
    nuvem.con.execute(f"UPDATE {SILVER}.indicador_municipio SET serie = '3' WHERE id_municipio = '3500001'")
    gold.executar("run-1")
    r = um(nuvem, "gold.meta_vs_resultado", "id_territorio = '3500001' AND ano = 2024 AND rede = '3' AND serie = '3'")
    assert r.situacao == "sem meta"


def test_sem_meta_e_sem_resultado_sao_estados_explicitos(publicado):
    assert meta(publicado, "3500001", 2023, "3").situacao == "sem meta"
    assert meta(publicado, "3500002", 2025, "3").situacao == "sem meta"  # a meta é nula na fonte
    assert meta(publicado, "DF", 2024, "5").situacao == "sem resultado"
    assert not publicado.linhas("gold.meta_vs_resultado", "WHERE situacao IS NULL OR ano = 2030")


def test_brasil_e_ponderado(publicado):
    r = meta(publicado, "BR", 2024, "5")
    assert (r.resultado, r.tipo_resultado, r.situacao) == (82, "ponderado", "atingiu")
    r = meta(publicado, "BR", 2024, "3")
    assert (r.resultado, r.situacao) == (50, "sem meta")  # a mesma ponderação, numa rede sem meta nacional


@pytest.mark.parametrize("tabela,chave", [
    ("indicador_municipio", "ano, id_municipio, serie, rede"),
    ("indicador_uf", "ano, sigla_uf, serie, rede"),
    ("meta_vs_resultado", "nivel, id_territorio, ano, serie, rede"),
    ("dataset_fase3", "id_municipio, ano_alvo")])
def test_chave_unica(publicado, tabela, chave):
    assert not publicado.query(f"SELECT {chave} FROM `projeto-teste.gold.{tabela}` "
                               f"GROUP BY {chave} HAVING COUNT(*) > 1").result()


def test_idempotente(publicado):
    antes = {t: sorted(map(str, publicado.linhas(t))) for t in TABELAS}
    gold.executar("run-2")
    assert antes == {t: sorted(map(str, publicado.linhas(t))) for t in TABELAS}


def test_fase3_so_tem_colunas_do_ano_base(publicado):
    linhas = publicado.linhas("gold.dataset_fase3", "ORDER BY id_municipio, ano_alvo")
    assert [(x.id_municipio, x.ano_alvo, x.alvo_atingiu_meta) for x in linhas] == [
        ("3500001", 2024, 1), ("3500001", 2025, 0), ("3500002", 2024, 0)]
    assert all(x.ano_base == x.ano_alvo - 1 for x in linhas)
    permitidas = {"id_municipio", "sigla_uf", "ano_alvo", "ano_base", "serie", "rede", "meta_ano_alvo",
                  "alvo_atingiu_meta"}
    assert all(c in permitidas or c.endswith("_ano_base") for c in vars(linhas[0]))


def test_fase3_entradas_nao_mudam_quando_o_resultado_do_alvo_muda(nuvem):
    """Prova direta de não vazamento: mexe só nos dados do ano-alvo e confere as entradas."""
    def entradas():
        gold.executar(str(uuid.uuid4()))
        x = vars(um(nuvem, "gold.dataset_fase3", "id_municipio = '3500001' AND ano_alvo = 2025"))
        return x.pop("alvo_atingiu_meta"), x

    alvo_antes, antes = entradas()
    for tabela in ("indicador_municipio", "indicador_uf"):
        nuvem.con.execute(f"UPDATE {SILVER}.{tabela} SET taxa_alfabetizacao = 99, media_portugues = 1 WHERE ano = 2025")
    nuvem.con.execute(f"DELETE FROM {SILVER}.alunos WHERE ano = 2025")
    alvo_depois, depois = entradas()
    assert (alvo_antes, alvo_depois) == (0, 1)
    assert antes == depois


def test_funciona_com_um_ano_so(nuvem):
    for t in ("indicador_municipio", "indicador_uf", "alunos"):
        nuvem.con.execute(f"DELETE FROM {SILVER}.{t} WHERE ano <> 2024")
    gold.executar("run-1")
    assert nuvem.linhas("gold.indicador_municipio") and not nuvem.linhas("gold.dataset_fase3")


def test_dry_run_nao_grava(nuvem, capsys):
    gold.estimar()
    assert "nada foi gravado" in capsys.readouterr().out
    assert not nuvem.con.execute("SELECT 1 FROM duckdb_schemas() WHERE schema_name = 'gold'").fetchall()


def test_falha_grava_metrica_e_alerta(nuvem):
    nuvem.con.execute(f"DROP TABLE {SILVER}.meta_uf")
    with pytest.raises(Exception):
        gold.executar("run-x")
    falhas = nuvem.linhas("bronze.metricas_execucao", "WHERE status = 'FALHA'")
    assert [(f.etapa, f.tabela) for f in falhas] == [("gold", "meta_vs_resultado")] and falhas[0].erro
    assert len(nuvem.alertas) == 1 and "projeto-teste" not in nuvem.alertas[0]
