"""Catálogo das regras de qualidade da Silver.

BLOQUEANTE: se falhar, a Silver não é publicada. Cobre integridade: contagem contra a Bronze,
chave única e sem nulos, domínio dos percentuais, formatos, tradução de códigos e JOINs.
INFORMATIVA: se falhar, vira alerta e a execução segue. Cobre conteúdo que pode variar sem
invalidar a carga (nulos esperados, códigos novos, valores fora do padrão observado).
MEDIDA: só registra o número, sem limiar (estados válidos que vale acompanhar).

Os limiares vêm da exploração da fonte: evidencias/exploracao-fonte.md.
"""
from comum.config import ANOS_META, TABELAS, bronze, ingestoes_validas, silver, ultima_ingestao

PROPORCOES = [f"proporcao_aluno_nivel_{i}" for i in range(9)]
PERCENTUAIS = {
    "indicador_municipio": ["taxa_alfabetizacao"] + PROPORCOES,
    "indicador_uf": ["taxa_alfabetizacao"] + PROPORCOES,
    "meta_municipio": ["taxa_alfabetizacao_referencia", "meta_alfabetizacao", "percentual_participacao"],
    "meta_uf": ["taxa_alfabetizacao_referencia", "meta_alfabetizacao", "percentual_participacao"],
    "meta_brasil": ["taxa_alfabetizacao_referencia", "meta_alfabetizacao", "percentual_participacao"],
}
DESCRICOES = {
    "alunos": ["serie", "rede", "presenca", "preenchimento_caderno", "alfabetizado"],
    "indicador_municipio": ["serie", "rede"],
    "indicador_uf": ["serie", "rede"],
    "meta_municipio": ["rede"],
    "meta_uf": ["rede"],
    "meta_brasil": ["rede"],
}
COM_MUNICIPIO = ["alunos", "indicador_municipio", "meta_municipio"]


def regra(id_: str, tipo: str, tabela: str, descricao: str, sql: str, operador=None, limiar=None) -> dict:
    return {"regra": id_, "tipo": tipo, "tabela": tabela, "descricao": descricao,
            "sql": sql, "operador": operador, "limiar": limiar}


def taxa_correspondencia(esq: str, dir_: str, chave: list, filtro_esq: str = "TRUE") -> str:
    """Percentual das chaves distintas da esquerda que existem na direita."""
    cols = ", ".join(chave)
    return f"""
        WITH e AS (SELECT DISTINCT {cols} FROM {esq} WHERE {filtro_esq}),
             d AS (SELECT DISTINCT {cols} FROM {dir_})
        SELECT ROUND(100 * SAFE_DIVIDE((SELECT COUNT(*) FROM e JOIN d USING ({cols})),
                                       (SELECT COUNT(*) FROM e)), 2) AS valor
    """


def regras(prefixo: str) -> list:
    def s(nome):
        return silver(nome, prefixo)

    lista = []

    # Integridade de cada tabela
    for nome, t in TABELAS.items():
        fator = len(ANOS_META) if nome.startswith("meta_") else 1
        chave_bronze = ", ".join(t["chave_bronze"])
        lista.append(regra(
            f"contagem_{nome}", "BLOQUEANTE", nome,
            "Linhas na Silver = registros distintos da Bronze (ingestões com SUCESSO)"
            + (f" x {fator} anos de meta" if fator > 1 else ""),
            f"""SELECT (SELECT COUNT(*) FROM {s(nome)}) - {fator} * (
                    SELECT COUNT(*) FROM (
                        SELECT DISTINCT {chave_bronze} FROM {bronze(t['bronze'])}
                        WHERE _ingestion_id IN ({ingestoes_validas(t['bronze'])}))) AS valor""",
            "==", 0))
        chave = ", ".join(t["chave"])
        lista.append(regra(
            f"chave_unica_{nome}", "BLOQUEANTE", nome, f"Sem duplicidade na chave ({chave})",
            f"SELECT COUNT(*) AS valor FROM (SELECT {chave} FROM {s(nome)} GROUP BY {chave} HAVING COUNT(*) > 1)",
            "==", 0))
        nulos = " OR ".join(f"{c} IS NULL" for c in t["chave"])
        lista.append(regra(
            f"chave_nao_nula_{nome}", "BLOQUEANTE", nome, f"Chave ({chave}) sem nulos",
            f"SELECT COUNTIF({nulos}) AS valor FROM {s(nome)}", "==", 0))
        if nome in PERCENTUAIS:
            fora = " OR ".join(f"{c} < 0 OR {c} > 100" for c in PERCENTUAIS[nome])
            lista.append(regra(
                f"percentuais_0_100_{nome}", "BLOQUEANTE", nome, "Taxas, metas e proporções entre 0 e 100",
                f"SELECT COUNTIF({fora}) AS valor FROM {s(nome)}", "==", 0))
        desconhecidos = " + ".join(f"COUNTIF({c}_descricao = 'desconhecido')" for c in DESCRICOES[nome])
        lista.append(regra(
            f"codigos_desconhecidos_{nome}", "INFORMATIVA", nome,
            "Códigos sem correspondência no dicionário (ficam como 'desconhecido')",
            f"SELECT {desconhecidos} AS valor FROM {s(nome)}", "==", 0))
        lista.append(regra(
            f"registros_removidos_da_fonte_{nome}", "MEDIDA", nome,
            "Registros mantidos da Bronze que não vieram na última ingestão (sumiram da fonte)",
            f"SELECT COUNTIF(NOT _presente_na_ultima_ingestao) AS valor FROM {s(nome)}"))

    # Chaves territoriais
    for nome in COM_MUNICIPIO:
        lista.append(regra(
            f"formato_id_municipio_{nome}", "BLOQUEANTE", nome, "id_municipio com 7 dígitos (código IBGE)",
            f"SELECT COUNTIF(id_municipio IS NOT NULL AND NOT REGEXP_CONTAINS(id_municipio, r'^\\d{{7}}$')) "
            f"AS valor FROM {s(nome)}", "==", 0))
        lista.append(regra(
            f"uf_derivada_{nome}", "BLOQUEANTE", nome, "Todo município tem UF derivada do código IBGE",
            f"SELECT COUNTIF(id_municipio IS NOT NULL AND sigla_uf IS NULL) AS valor FROM {s(nome)}", "==", 0))
    for nome in ["meta_municipio", "meta_uf", "meta_brasil"]:
        lista.append(regra(
            f"rede_meta_mapeada_{nome}", "BLOQUEANTE", nome, "Texto da rede da meta tem código correspondente",
            f"SELECT COUNTIF(rede IS NULL) AS valor FROM {s(nome)}", "==", 0))

    # Dicionário: uma chave não pode ter dois significados
    lista.append(regra(
        "dicionario_sem_conflito", "BLOQUEANTE", "dicionario", "Cada código tem um único significado",
        f"""SELECT COUNT(*) AS valor FROM (
                SELECT id_tabela, nome_coluna, chave FROM {bronze('dicionario')}
                WHERE _ingestion_id = ({ultima_ingestao('dicionario')})
                GROUP BY 1, 2, 3 HAVING COUNT(DISTINCT valor) > 1)""",
        "==", 0))

    # JOINs. Limiares a partir da exploração (fonte de 20/12/2026):
    # alunos -> indicador: 99,84% (a diferença são municípios com alunos e sem indicador publicado)
    # meta município -> indicador: 100% em 2024 (a meta é calculada a partir do indicador)
    lista.append(regra(
        "join_alunos_indicador_municipio", "BLOQUEANTE", "alunos",
        "% das chaves (ano, município, série, rede) dos alunos que existem no indicador municipal",
        taxa_correspondencia(s("alunos"), s("indicador_municipio"), ["ano", "id_municipio", "serie", "rede"],
                             "id_municipio IS NOT NULL"),
        ">=", 99.5))
    lista.append(regra(
        "join_meta_municipio_indicador", "BLOQUEANTE", "meta_municipio",
        "% dos pares (município, rede) das metas que existem no indicador municipal",
        taxa_correspondencia(s("meta_municipio"), s("indicador_municipio"), ["id_municipio", "rede"]),
        ">=", 99.5))
    lista.append(regra(
        "join_meta_uf_meta_brasil", "BLOQUEANTE", "meta_uf",
        "% dos pares (ano de referência, rede) das metas por UF que existem na meta nacional",
        taxa_correspondencia(s("meta_uf"), s("meta_brasil"), ["ano_referencia", "rede"]),
        ">=", 100))
    lista.append(regra(
        "join_meta_uf_indicador_uf", "INFORMATIVA", "meta_uf",
        "% dos pares (UF, rede) das metas que existem no indicador por UF (nem toda UF publica a rede 5 todo ano)",
        taxa_correspondencia(s("meta_uf"), s("indicador_uf"), ["sigla_uf", "rede"]),
        ">=", 100))
    lista.append(regra(
        "municipios_sem_meta", "MEDIDA", "indicador_municipio",
        "Municípios com indicador da rede municipal e sem meta (no Gold, estado 'sem meta')",
        f"""SELECT COUNT(DISTINCT i.id_municipio) AS valor FROM {s('indicador_municipio')} i
            LEFT JOIN (SELECT DISTINCT id_municipio FROM {s('meta_municipio')}) m USING (id_municipio)
            WHERE i.rede = '3' AND m.id_municipio IS NULL"""))

    # Consistência do conteúdo
    for nome in ["indicador_municipio", "indicador_uf"]:
        soma = " + ".join(PROPORCOES)
        lista.append(regra(
            f"soma_proporcoes_{nome}", "INFORMATIVA", nome, "Proporções por nível somam 100 (tolerância de 0,1)",
            f"SELECT COUNTIF(ABS(({soma}) - 100) > 0.1) AS valor FROM {s(nome)}", "==", 0))
        lista.append(regra(
            f"proporcoes_nulas_fora_de_2023_{nome}", "INFORMATIVA", nome,
            "Proporções nulas só em 2023 (a fonte não publica os níveis desse ano)",
            f"SELECT COUNTIF(ano <> 2023 AND proporcao_aluno_nivel_0 IS NULL) AS valor FROM {s(nome)}", "==", 0))
    for meta, indicador, territorio in [("meta_municipio", "indicador_municipio", "id_municipio"),
                                        ("meta_uf", "indicador_uf", "sigla_uf")]:
        lista.append(regra(
            f"linha_de_base_{meta}", "INFORMATIVA", meta,
            "Taxa de referência da meta difere do indicador do mesmo ano e rede em mais de 0,05 ponto",
            f"""SELECT COUNTIF(ABS(m.taxa_alfabetizacao_referencia - i.taxa_alfabetizacao) > 0.05) AS valor
                FROM (SELECT DISTINCT ano_referencia, {territorio}, rede, taxa_alfabetizacao_referencia
                      FROM {s(meta)}) m
                JOIN {s(indicador)} i ON i.ano = m.ano_referencia AND i.{territorio} = m.{territorio}
                                     AND i.rede = m.rede""",
            "==", 0))
    lista.append(regra(
        "proficiencia_x_preenchimento", "INFORMATIVA", "alunos",
        "Proficiência nula exatamente quando a prova não foi preenchida",
        f"SELECT COUNTIF((proficiencia IS NULL) != (preenchimento_caderno = '0')) AS valor FROM {s('alunos')}",
        "==", 0))
    lista.append(regra(
        "peso_aluno_positivo", "INFORMATIVA", "alunos", "Peso amostral maior que zero quando preenchido",
        f"SELECT COUNTIF(peso_aluno <= 0) AS valor FROM {s('alunos')}", "==", 0))
    lista.append(regra(
        "alunos_sem_municipio", "INFORMATIVA", "alunos", "Alunos sem município, escola e rede na fonte",
        f"SELECT COUNTIF(id_municipio IS NULL) AS valor FROM {s('alunos')}", "==", 0))
    lista.append(regra(
        "caderno_fora_do_padrao", "INFORMATIVA", "alunos", "Caderno fora da faixa observada de 1 a 21",
        f"SELECT COUNTIF(SAFE_CAST(caderno AS INT64) NOT BETWEEN 1 AND 21) AS valor FROM {s('alunos')}", "==", 0))

    return lista
