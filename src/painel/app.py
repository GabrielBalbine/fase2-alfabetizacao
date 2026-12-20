"""Painel local do pipeline: streaming ao vivo, saúde e indicadores do Gold.

Uso:
    streamlit run src/painel/app.py
    streamlit run src/painel/app.py -- --demonstracao   # sem internet, lendo dados/retrato

Somente leitura, exceto os dois botões do streaming, que mostram o dry-run e pedem confirmação.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from comum.execucoes import execucoes, ultima  # noqa: E402
from painel import dados  # noqa: E402

AZUL, LARANJA, VERDE, TINTA = "#257de0", "#f47230", "#00b894", "#191919"
COR_ORIGEM = alt.Scale(domain=["oficial", "simulado"], range=[AZUL, LARANJA])  # a cor segue a origem, sempre
REDES = {"0": "Total", "1": "Federal", "2": "Estadual", "3": "Municipal", "4": "Privada",
         "5": "Pública (estadual e municipal)", "6": "Pública (com federal)"}
ETAPAS = ["bronze", "silver_staging", "qualidade", "silver", "gold", "streaming"]
SITUACOES = {"atingiu": "✅ atingiu", "não atingiu": "❌ não atingiu", "sem meta": "⚪ sem meta",
             "sem resultado": "❔ sem resultado"}
FUSO = "America/Sao_Paulo"
ATUALIZACAO_S = 10


@st.cache_data(ttl=ATUALIZACAO_S - 1, show_spinner=False)
def ler_vivo(nome, demonstracao):
    return dados.ler_retrato(nome) if demonstracao else dados.ler_bigquery(nome)


@st.cache_data(ttl=300, show_spinner="Lendo o Gold...")
def ler_gold(nome, demonstracao):
    return dados.ler_retrato(nome) if demonstracao else dados.ler_bigquery(nome)


def rodape(**consultas):
    partes = [f"{nome}: {n:,} bytes".replace(",", ".") for nome, n in consultas.items()]
    st.caption("Bytes processados por consulta: " + " | ".join(partes))


def hora_local(tabela, *colunas):
    tabela = tabela.copy()
    for c in colunas:
        tabela[c] = tabela[c].dt.tz_convert(FUSO).dt.strftime("%d/%m/%Y %H:%M:%S")
    return tabela


def numero(valor, casas=1, unidade=""):
    if pd.isna(valor):
        return "-"
    return f"{valor:,.{casas}f}".replace(",", "x").replace(".", ",").replace("x", ".") + unidade


# ---------- Streaming ao vivo ----------

def rodar(script, argumentos):
    """Os scripts rodam em outro processo, do mesmo jeito que no terminal."""
    if os.getenv("PAINEL_SOMENTE_RETRATO") == "1":
        raise RuntimeError("Versão pública do painel: nenhum script é executado.")
    r = subprocess.run([sys.executable, str(dados.RAIZ / "src" / "streaming" / script), *argumentos],
                       cwd=dados.RAIZ, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout, r.stderr


def acao(rotulo, script, argumentos, chave, desativada):
    """Botão em dois passos: o primeiro clique mostra o dry-run; só a confirmação grava."""
    if desativada:  # a trava vale no servidor, não só na tela
        st.button(rotulo, key=f"{chave}_dry", disabled=True)
        return
    if st.button(rotulo, key=f"{chave}_dry", disabled=desativada):
        with st.spinner("Dry-run..."):
            st.session_state[chave] = (argumentos, *rodar(script, [*argumentos, "--dry-run"]))
    if chave in st.session_state:
        previstos, codigo, saida, erro = st.session_state[chave]
        st.code(saida or erro[-1500:], language=None)
        if codigo:
            st.error("O dry-run falhou. Nada foi gravado.")
        elif st.button("Confirmar e gravar", key=f"{chave}_ok", type="primary"):
            with st.spinner("Executando no BigQuery..."):
                codigo, saida, erro = rodar(script, previstos)
            del st.session_state[chave]
            ler_vivo.clear()
            ler_gold.clear()
            st.code(saida or erro[-1500:], language=None)
            if codigo:
                st.error("A execução falhou. O detalhe está na página Saúde do pipeline.")


def pagina_streaming(demonstracao):
    st.header("Streaming ao vivo")
    st.caption("Eventos simulados, processados em micro-lotes e gravados com origem = simulado.")
    if demonstracao:
        st.info("Modo demonstração: os botões ficam desligados e os números vêm do retrato exportado.")
    esquerda, direita = st.columns(2)
    with esquerda:
        c1, c2 = st.columns(2)
        quantidade = c1.number_input("Quantidade de mensagens", 1, 500, 50)
        taxa = c2.number_input("Mensagens por segundo", 0.5, 100.0, 5.0)
        invalidos = c1.slider("Inválidos (%)", 0, 50, 10)
        duplicados = c2.slider("Duplicados (%)", 0, 50, 10)
        acao("Gerar eventos", "produtor.py",
             ["--quantidade", str(quantidade), "--taxa-por-segundo", str(taxa),
              "--taxa-invalidos", str(invalidos / 100), "--taxa-duplicados", str(duplicados / 100)],
             "produzir", demonstracao)
    with direita:
        tamanho = st.number_input("Tamanho máximo do micro-lote", 1, 500, 100)
        acao("Consumir micro-lote", "consumidor.py",
             ["--max-lotes", "1", "--tamanho-lote", str(tamanho), "--tempo-limite-s", "0"], "consumir", demonstracao)
    st.fragment(numeros_streaming, run_every=None if demonstracao else ATUALIZACAO_S)(demonstracao)


def numeros_streaming(demonstracao):
    lotes, b_lotes = ler_vivo("lotes", demonstracao)
    eventos, b_eventos = ler_vivo("eventos", demonstracao)
    quarentena, b_quarentena = ler_vivo("quarentena", demonstracao)
    if lotes.empty:
        st.info("Nenhum micro-lote processado ainda.")
    else:
        for coluna, (rotulo, campo) in zip(st.columns(4), [
                ("Recebidos", "recebidos"), ("Válidos", "validos"), ("Inválidos", "invalidos"),
                ("Duplicados", "duplicados")]):
            coluna.metric(rotulo, numero(lotes[campo].sum(), 0))
        com_latencia = lotes.dropna(subset=["latencia_p50_ms"])
        if not com_latencia.empty:
            atual = com_latencia.iloc[-1]
            for coluna, (rotulo, campo) in zip(st.columns(4), [
                    ("Latência p50, último lote", "latencia_p50_ms"), ("Latência p95, último lote", "latencia_p95_ms"),
                    ("Latência máxima, último lote", "latencia_max_ms"),
                    ("Até o Gold (p50), último lote", "latencia_gold_p50_ms")]):
                coluna.metric(rotulo, numero(atual[campo] / 1000, 1, " s"))
            grafico_latencia(com_latencia)

    st.subheader("Últimos eventos que chegaram ao Gold")
    if eventos.empty:
        st.info("Nenhum evento no Gold ainda.")
    else:
        st.dataframe(hora_local(eventos, "produced_at", "ingested_at"), hide_index=True)

    st.subheader("Quarentena")
    if quarentena.empty:
        st.info("Nenhum evento rejeitado.")
    else:
        motivos = quarentena["motivo"].value_counts().rename_axis("motivo").reset_index(name="eventos")
        c1, c2 = st.columns([1, 2])
        c1.dataframe(motivos, hide_index=True)
        c2.dataframe(hora_local(quarentena, "ingested_at"), hide_index=True)
    rodape(lotes=b_lotes, eventos=b_eventos, quarentena=b_quarentena)


def grafico_latencia(lotes):
    st.subheader("Latência por micro-lote (da produção ao consumo)")
    nomes = {"latencia_p50_ms": "p50", "latencia_p95_ms": "p95", "latencia_max_ms": "máxima"}
    longos = lotes.tail(30).assign(
        lote=lambda d: d["processado_em"].dt.tz_convert(FUSO).dt.strftime("%d/%m %H:%M:%S")
        + " (" + d["lote_id"].str[:4] + ")")  # dois lotes podem cair no mesmo segundo
    longos = longos.melt(["lote", "recebidos"], list(nomes), "medida", "ms")
    longos["medida"], longos["segundos"] = longos["medida"].map(nomes), longos["ms"] / 1000
    grafico = alt.Chart(longos).mark_line(point=alt.OverlayMarkDef(size=64), strokeWidth=2).encode(
        x=alt.X("lote:O", title="Micro-lote (hora do processamento)", sort=None),
        y=alt.Y("segundos:Q", title="Latência (segundos)", scale=alt.Scale(zero=True)),
        color=alt.Color("medida:N", title="Medida", sort=None,
                        scale=alt.Scale(domain=["p50", "p95", "máxima"], range=[AZUL, LARANJA, VERDE])),
        tooltip=["lote", "medida", alt.Tooltip("segundos:Q", format=".2f"), "recebidos"])
    st.altair_chart(grafico, width="stretch")


# ---------- Saúde do pipeline ----------

def pagina_saude(demonstracao):
    st.header("Saúde do pipeline")
    metricas, lidos = ler_vivo("metricas", demonstracao)
    if metricas.empty:
        st.info("Nenhuma métrica registrada.")
        return
    limpas = metricas.astype(object).where(metricas.notna(), None)
    rodadas = execucoes(list(limpas.itertuples(index=False)))
    linhas = metricas.groupby(["run_id", "etapa"])[["linhas_entrada", "linhas_saida"]].sum()

    def descrever(r):
        entrada, saida = linhas.loc[(r.run_id, r.etapa)]
        return {"Etapa": r.etapa, "Status": "✅ SUCESSO" if r.status == "SUCESSO" else "❌ FALHA",
                "Término": pd.Timestamp(r.fim).tz_convert(FUSO).strftime("%d/%m/%Y %H:%M:%S"),
                "Duração (s)": round(r.duracao_s, 1), "Linhas lidas": int(entrada), "Linhas gravadas": int(saida),
                "Erro": r.erro or "", "Execução": r.run_id[:8]}

    ultimas = [u for e in ETAPAS if (u := ultima(rodadas, e))]
    falhas = [u for u in ultimas if u.status != "SUCESSO"]
    for u in falhas:
        st.error(f"A última execução de **{u.etapa}** ({u.run_id[:8]}) falhou: {u.erro}")
    if not falhas:
        st.success("A última execução de todas as etapas registradas terminou com sucesso.")
    st.subheader("Última execução de cada etapa")
    st.dataframe(pd.DataFrame(map(descrever, ultimas)), hide_index=True)
    faltam = [e for e in ETAPAS if not ultima(rodadas, e)]
    if faltam:
        st.caption("Sem execução registrada: " + ", ".join(faltam))
    st.subheader("Histórico")
    etapa = st.selectbox("Etapa", ["Todas", *ETAPAS])
    st.dataframe(pd.DataFrame([descrever(r) for r in reversed(rodadas) if etapa in ("Todas", r.etapa)]),
                 hide_index=True)
    st.caption("A verificação completa, com atualização da fonte e expiração das tabelas, é "
               "`python src/monitoramento/saude.py`.")
    rodape(metricas=lidos)


# ---------- Indicadores (Gold) ----------

def pagina_indicadores(demonstracao):
    st.header("Indicadores de alfabetização")
    ind, b_ind = ler_gold("indicadores", demonstracao)
    metas, b_metas = ler_gold("metas", demonstracao)
    if ind.empty or metas.empty:
        st.info("O Gold ainda não foi publicado: rode `python src/gold/gold.py`.")
        return

    c1, c2, c3, c4, c5 = st.columns(5)
    origem = c1.selectbox("Origem", ["oficial", "simulado", "ambos"])
    origens = ["oficial", "simulado"] if origem == "ambos" else [origem]
    anos = sorted(ind["ano"].unique(), reverse=True)
    oficiais = ind.loc[ind["origem"] == "oficial", "ano"]
    ano = c2.selectbox("Ano", anos, index=anos.index(oficiais.max()) if len(oficiais) else 0)
    redes = sorted(ind["rede"].unique())
    rede = c3.selectbox("Rede", redes, index=redes.index("5") if "5" in redes else 0,
                        format_func=lambda r: REDES.get(r, r))
    uf = c4.selectbox("UF", ["Todas", *sorted(ind["sigla_uf"].dropna().unique())])
    da_uf = ind[(ind["nivel"] == "municipio") & (ind["sigla_uf"] == uf)]
    municipio = c5.selectbox("Município (código IBGE)", ["Todos", *sorted(da_uf["id_territorio"].unique())],
                             disabled=uf == "Todas")
    if origem != "oficial":
        st.warning("Esta visão inclui dados **simulados**, gerados para a demonstração. Eles não são resultado oficial.")

    ind = ind[ind["origem"].isin(origens) & (ind["rede"] == rede)]
    metas = metas[metas["origem"].isin(origens) & (metas["rede"] == rede)]
    ranking(ind[(ind["nivel"] == "uf") & (ind["ano"] == ano)], ano, rede)
    meta_vs_resultado(metas[metas["ano"] == ano], ano, rede, uf, municipio)
    evolucao(ind, metas, rede, uf, municipio)
    rodape(indicadores=b_ind, metas=b_metas)


def ranking(ufs, ano, rede):
    st.subheader(f"Taxa de alfabetização por UF, {ano}, rede {REDES.get(rede, rede)}")
    ufs = ufs.dropna(subset=["taxa_alfabetizacao"])
    if ufs.empty:
        st.info("Nenhuma UF com resultado neste recorte.")
        return
    grafico = alt.Chart(ufs).mark_bar(cornerRadiusEnd=4).encode(
        y=alt.Y("sigla_uf:N", title="UF", sort=alt.EncodingSortField("taxa_alfabetizacao", op="max", order="descending")),
        yOffset=alt.YOffset("origem:N") if ufs["origem"].nunique() > 1 else alt.Undefined,
        x=alt.X("taxa_alfabetizacao:Q", title="Alunos alfabetizados (%)", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("origem:N", title="Origem", scale=COR_ORIGEM),
        tooltip=["sigla_uf", "origem", alt.Tooltip("taxa_alfabetizacao:Q", format=".2f"),
                 alt.Tooltip("taxa_ponderada:Q", format=".2f"), "alunos_avaliados"])
    st.altair_chart(grafico, width="stretch")


def meta_vs_resultado(metas, ano, rede, uf, municipio):
    nivel = "uf" if uf == "Todas" else "municipio"
    st.subheader(f"Meta vs resultado por {'UF' if nivel == 'uf' else 'município de ' + uf}, {ano}")
    recorte = metas[metas["nivel"] == nivel]
    if uf != "Todas":
        recorte = recorte[recorte["sigla_uf"] == uf]
    if municipio != "Todos":
        recorte = recorte[recorte["id_territorio"] == municipio]
    for coluna, (situacao, rotulo) in zip(st.columns(4), SITUACOES.items()):
        coluna.metric(rotulo, numero((recorte["situacao"] == situacao).sum(), 0))
    if recorte.empty:
        st.info("Nenhum território neste recorte.")
        return
    if not recorte["meta"].notna().any():
        st.info("Nenhum território deste recorte tem meta. A fonte só publica metas da rede municipal para "
                "municípios e da rede pública (estadual e municipal) para UFs, a partir de 2024. "
                "“Sem meta” não significa que a meta deixou de ser atingida.")
    com_meta = recorte.dropna(subset=["meta", "resultado"])
    if 0 < len(com_meta) <= 60:
        base = alt.Chart(com_meta).encode(y=alt.Y("id_territorio:N", title="Território"))
        barras = base.mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("resultado:Q", title="Alunos alfabetizados (%)", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("origem:N", title="Resultado", scale=COR_ORIGEM),
            yOffset=alt.YOffset("origem:N") if com_meta["origem"].nunique() > 1 else alt.Undefined,
            tooltip=["id_territorio", "origem", "resultado", "meta", "distancia_pp", "situacao"])
        traco = base.mark_tick(thickness=3, size=16, color=TINTA).encode(
            x="meta:Q", yOffset=alt.YOffset("origem:N") if com_meta["origem"].nunique() > 1 else alt.Undefined,
            tooltip=["id_territorio", "origem", "meta", "ano_referencia_meta", "origem_meta"])
        st.altair_chart(barras + traco, width="stretch")
        st.caption("Barra: resultado. Traço preto: meta do ano.")
    st.dataframe(recorte.assign(situacao=recorte["situacao"].map(SITUACOES)).sort_values("id_territorio")[
        ["origem", "id_territorio", "resultado", "meta", "distancia_pp", "situacao", "ano_referencia_meta",
         "origem_resultado", "origem_meta"]], hide_index=True)


def evolucao(ind, metas, rede, uf, municipio):
    if uf == "Todas":
        nome = "Brasil (média ponderada dos municípios)"
        serie = metas[metas["nivel"] == "brasil"].rename(columns={"resultado": "taxa"})
    else:
        territorio = uf if municipio == "Todos" else municipio
        nome = uf if municipio == "Todos" else f"município {municipio}"
        serie = ind[ind["id_territorio"] == territorio].rename(columns={"taxa_alfabetizacao": "taxa"})
    st.subheader(f"Evolução temporal: {nome}, rede {REDES.get(rede, rede)}")
    serie = serie.dropna(subset=["taxa"]).sort_values("ano")
    if serie.empty:
        st.info("Sem resultado para este território na rede escolhida.")
        return
    grafico = alt.Chart(serie).mark_line(point=alt.OverlayMarkDef(size=80), strokeWidth=2).encode(
        x=alt.X("ano:O", title="Ano", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("taxa:Q", title="Alunos alfabetizados (%)", scale=alt.Scale(domain=[0, 100])),
        color=alt.Color("origem:N", title="Origem", scale=COR_ORIGEM),
        tooltip=["ano", "origem", alt.Tooltip("taxa:Q", format=".2f")]
        + (["ano_anterior", "variacao_pp"] if "variacao_pp" in serie else []))
    st.altair_chart(grafico, width="stretch")


def main():
    st.set_page_config(page_title="Pipeline de alfabetização", page_icon="📚", layout="wide")
    st.sidebar.title("Pipeline de alfabetização")
    pagina = st.sidebar.radio("Página", ["Streaming ao vivo", "Saúde do pipeline", "Indicadores (Gold)"])
    if os.getenv("PAINEL_SOMENTE_RETRATO") == "1":  # versão hospedada: sem credenciais e sem gravar nada
        demonstracao = True
        st.sidebar.info("Versão pública: só leitura, com o retrato exportado do BigQuery.")
    else:
        demonstracao = st.sidebar.toggle("Modo demonstração (sem internet)", value="--demonstracao" in sys.argv)
    if demonstracao:
        exportado = dados.data_do_retrato()
        if exportado is None:
            st.error("Não há retrato exportado. Com acesso ao BigQuery, rode `python src/painel/exportar_retrato.py`.")
            return
        st.sidebar.caption(f"Retrato exportado em {exportado}")
    {"Streaming ao vivo": pagina_streaming, "Saúde do pipeline": pagina_saude,
     "Indicadores (Gold)": pagina_indicadores}[pagina](demonstracao)


main()
