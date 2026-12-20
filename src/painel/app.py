"""Painel local do pipeline: streaming ao vivo, saúde e indicadores do Gold.

Uso:
    streamlit run src/painel/app.py
    streamlit run src/painel/app.py -- --demonstracao   # sem internet, lendo dados/retrato

Somente leitura, exceto os dois botões do streaming, que mostram o dry-run e pedem confirmação.
"""
import json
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

AZUL, LARANJA, VERDE = "#257de0", "#f47230", "#00b894"
NEUTRO = "#64748b"  # contraste suficiente no fundo claro e no escuro: o painel não sabe qual tema está ativo
COR_ORIGEM = alt.Scale(domain=["oficial", "simulado"], range=[AZUL, LARANJA])  # a cor segue a origem, sempre
REDES = {"0": "Total", "1": "Federal", "2": "Estadual", "3": "Municipal", "4": "Privada",
         "5": "Pública (estadual e municipal)", "6": "Pública (com federal)"}
ETAPAS = ["bronze", "silver_staging", "qualidade", "silver", "gold", "streaming"]
SITUACOES = {"atingiu": "✅ atingiu", "não atingiu": "❌ não atingiu", "sem meta": "⚪ sem meta",
             "sem resultado": "❔ sem resultado"}
FUSO = "America/Sao_Paulo"
ATUALIZACAO_S = 10
PUBLICA = os.getenv("PAINEL_SOMENTE_RETRATO") == "1"  # versão hospedada: sem credenciais e sem gravar nada
COR_SITUACAO = alt.Scale(domain=["atingiu", "não atingiu"], range=[VERDE, "#d63031"])
REPOSITORIO = "https://github.com/gerferson-andre/fase2-alfabetizacao"
MAPA_UF = dados.RAIZ / "dados" / "mapa" / "uf_ibge.topojson"


@st.cache_data(ttl=ATUALIZACAO_S - 1, show_spinner=False)
def ler_vivo(nome, demonstracao):
    return dados.ler_retrato(nome) if demonstracao else dados.ler_bigquery(nome)


@st.cache_data(ttl=300, show_spinner="Lendo o Gold...")
def ler_gold(nome, demonstracao):
    return dados.ler_retrato(nome) if demonstracao else dados.ler_bigquery(nome)


def rodape(**consultas):
    partes = [f"{nome}: {n:,} bytes".replace(",", ".") for nome, n in consultas.items()]
    st.caption("Bytes processados por consulta: " + " | ".join(partes))


ROTULOS = {"produced_at": "Produzido em", "ingested_at": "Ingerido em", "tipo_evento": "Tipo de evento",
           "nivel": "Nível", "id_territorio": "Território", "sigla_uf": "UF", "ano": "Ano", "rede": "Rede",
           "valor": "Valor (%)", "origem": "Origem", "event_id": "ID do evento", "motivo": "Motivo",
           "eventos": "Eventos", "payload": "Mensagem recebida"}


def tabela_legivel(tabela):
    """Mostra a tabela com cabeçalhos em português e traço no lugar de vazio."""
    st.dataframe(tabela.astype(object).where(tabela.notna(), "—"), hide_index=True,
                 column_config={c: ROTULOS[c] for c in tabela.columns if c in ROTULOS})


def hora_local(tabela, *colunas):
    tabela = tabela.copy()
    for c in colunas:
        tabela[c] = tabela[c].dt.tz_convert(FUSO).dt.strftime("%d/%m/%Y %H:%M:%S")
    return tabela


@st.cache_data(show_spinner=False)
def malha_uf():
    return json.loads(MAPA_UF.read_text(encoding="utf-8"))


def mapa_uf(ufs, campo, titulo, altura=520):
    """Mapa das UFs pintado por `campo` (uma linha por sigla_uf); UF sem valor fica cinza."""
    malha = alt.Data(values=malha_uf(), format=alt.DataFormat(type="topojson", feature="BRUF"))
    colunas = ["sigla_uf", campo] + [c for c in ufs.columns if c.startswith("_")]
    busca = alt.LookupData(ufs[colunas], "sigla_uf", colunas[1:])
    base = alt.Chart(malha).transform_calculate(sigla_uf="datum.properties.sigla_uf").transform_lookup(
        lookup="sigla_uf", from_=busca).project("mercator").properties(height=altura)
    borda = "#ffffff"
    fundo = base.mark_geoshape(fill="#94a3b8", stroke=borda, strokeWidth=1).encode(
        tooltip=[alt.Tooltip("sigla_uf:N", title="UF")])
    cores = base.transform_filter(f"isValid(datum['{campo}'])").mark_geoshape(stroke=borda, strokeWidth=1).encode(
        color=alt.Color(f"{campo}:Q", title=titulo, scale=alt.Scale(scheme="blues"),
                        legend=alt.Legend(orient="bottom", gradientLength=260)),
        tooltip=[alt.Tooltip("sigla_uf:N", title="UF"), alt.Tooltip(f"{campo}:Q", title=titulo, format=".1f")]
        + [alt.Tooltip(f"{c}:N", title=c[1:]) for c in colunas[2:]])
    return fundo + cores


def numero(valor, casas=1, unidade=""):
    if pd.isna(valor):
        return "-"
    return f"{valor:,.{casas}f}".replace(",", "x").replace(".", ",").replace("x", ".") + unidade


# ---------- Visão geral ----------

def pagina_capa(demonstracao):
    st.title(":material/menu_book: Alfabetização no Brasil")
    st.markdown(":blue-badge[:material/database: BigQuery] :green-badge[:material/savings: custo zero] "
                ":orange-badge[:material/bolt: streaming] :violet-badge[:material/layers: Bronze · Silver · Gold] "
                ":gray-badge[:material/school: dados do INEP]")
    st.markdown(
        "Pipeline de dados do **Indicador Criança Alfabetizada**, do dado bruto ao indicador: ingestão em lote, "
        "camadas **Bronze → Silver → Gold** no BigQuery, regras de qualidade que bloqueiam a publicação, "
        "monitoramento com alerta de falha e um **streaming** de eventos simulados que chega à camada analítica "
        "em micro-lotes.")
    ind, _ = ler_gold("indicadores", demonstracao)
    metas, _ = ler_gold("metas", demonstracao)
    lotes, _ = ler_vivo("lotes", demonstracao)
    if ind.empty or metas.empty:
        st.info("O Gold ainda não foi publicado: rode `python src/gold/gold.py`.")
        return
    oficial = metas[metas["origem"] == "oficial"]
    ano = int(oficial.loc[oficial["meta"].notna(), "ano"].max())
    brasil = oficial[(oficial["nivel"] == "brasil") & (oficial["rede"] == "5") & (oficial["ano"] == ano)]
    ufs = oficial[(oficial["nivel"] == "uf") & (oficial["ano"] == ano) & (oficial["rede"] == "5")]
    muns = oficial[(oficial["nivel"] == "municipio") & (oficial["ano"] == ano) & (oficial["rede"] == "3")]

    (c1, c2), (c3, c4) = st.columns(2), st.columns(2)  # 2x2: com 4 por linha, os números cortam em telas médias
    if not brasil.empty:
        b = brasil.iloc[0]
        c1.metric(f"Brasil, {ano}", numero(b["resultado"], 2, "%"), icon=":material/flag:", border=True,
                  delta=f"{numero(b['distancia_pp'], 2)} pp da meta ({numero(b['meta'], 1, '%')})",
                  help="Rede pública (estadual e municipal): média dos municípios ponderada pelo peso amostral.")
    com_meta = ufs[ufs["meta"].notna()]
    sem_meta = len(ufs) - len(com_meta)
    c2.metric("UFs na meta", f"{(com_meta['situacao'] == 'atingiu').sum()} de {len(com_meta)}",
              icon=":material/map:", border=True,
              help="Rede pública (estadual e municipal)."
                   + (f" {sem_meta} UF(s) sem meta publicada." if sem_meta else ""))
    m_meta = muns[muns["meta"].notna() & muns["resultado"].notna()]
    atingiram = (m_meta["situacao"] == "atingiu").sum()
    c3.metric("Municípios na meta", numero(100 * atingiram / max(len(m_meta), 1), 0, "%"),
              icon=":material/location_city:", border=True,
              help=f"Rede municipal: {numero(atingiram, 0)} de {numero(len(m_meta), 0)} municípios com meta "
                   "e resultado.")
    if not lotes.empty:
        c4.metric("Eventos no streaming", numero(lotes["recebidos"].sum(), 0), icon=":material/bolt:", border=True,
                  help=f"{numero(lotes['validos'].sum(), 0)} válidos, {numero(lotes['invalidos'].sum(), 0)} na "
                       f"quarentena e {numero(lotes['duplicados'].sum(), 0)} duplicados descartados.")

    esquerda, direita = st.columns([3, 2], gap="large")
    with esquerda, st.container(border=True):
        st.subheader(f":material/public: Alfabetização por UF, {ano}")
        taxa = ind[(ind["origem"] == "oficial") & (ind["nivel"] == "uf") & (ind["ano"] == ano) & (ind["rede"] == "5")]
        taxa = taxa.merge(ufs[["sigla_uf", "situacao"]].rename(columns={"situacao": "_situação"}),
                          on="sigla_uf", how="left")
        st.altair_chart(mapa_uf(taxa, "taxa_alfabetizacao", "Alfabetizados (%)", altura=440), width="stretch")
        st.caption("Rede pública (estadual e municipal), dado oficial do INEP. Cinza: UF sem taxa publicada "
                   "nesse recorte. Malha: IBGE.")
    with direita:
        st.subheader(":material/explore: Explore")
        for pagina, texto in [
                (PAGINAS.get("indicadores"), "Ranking, mapa, meta vs resultado e evolução por UF e município."),
                (PAGINAS.get("streaming"), "Micro-lotes, latência e a quarentena dos eventos inválidos."),
                (PAGINAS.get("saude"), "Última execução de cada etapa, com as falhas em destaque.")]:
            with st.container(border=True):
                if pagina:
                    st.page_link(pagina)
                st.caption(texto)
        with st.container(border=True):
            st.page_link(REPOSITORIO, label="Código no GitHub", icon=":material/code:")
            st.caption("README com a arquitetura, as decisões e as evidências de cada execução.")
    with st.container(border=True):
        st.subheader(":material/account_tree: Como os dados fluem")
        st.graphviz_chart(diagrama(), width="stretch")


def diagrama():
    # Cartões claros com texto escuro: ficam legíveis tanto no tema claro quanto no escuro
    no, borda, texto, seta = "#f4f8fd", "#c8d6e5", "#191919", "#8395a7"
    quente, borda_quente, amarelo, borda_amarela = "#fff1ea", "#f4a37a", "#fff6e5", "#f5c16c"
    return f"""
digraph {{
  rankdir=LR; bgcolor="transparent"; nodesep=0.3; ranksep=0.45;
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=13, color="{borda}",
        fillcolor="{no}", fontcolor="{texto}", margin="0.15,0.06"];
  edge [color="{seta}", arrowsize=0.7];
  inep [label="Base dos Dados\n(INEP, BigQuery público)"];
  bronze [label="Bronze\ncópia fiel, com histórico"];
  silver [label="Silver\nlimpa, padronizada, testada"];
  qual [label="Qualidade\nregras bloqueantes", fillcolor="{amarelo}", color="{borda_amarela}"];
  gold [label="Gold\nindicadores, metas, Fase 3", fillcolor="{AZUL}", fontcolor="white", color="{AZUL}"];
  prod [label="Produtor\neventos simulados", fillcolor="{quente}", color="{borda_quente}"];
  fila [label="Fila + micro-lotes\ndedup e quarentena", fillcolor="{quente}", color="{borda_quente}"];
  painel [label="Painel", fillcolor="{NEUTRO}", fontcolor="white", color="{NEUTRO}"];
  inep -> bronze -> silver -> gold -> painel;
  qual -> silver [style=dashed, arrowhead=tee];
  prod -> fila -> gold;
}}
"""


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
    st.title(":material/bolt: Streaming ao vivo")
    st.caption("Eventos simulados, processados em micro-lotes e gravados com origem = simulado.")
    if PUBLICA:
        st.info("Na versão local, conectada ao BigQuery, esta página tem dois botões: um gera eventos e o outro "
                "consome um micro-lote, sempre com dry-run antes de gravar. Aqui você vê o resultado da última "
                "execução real.")
        numeros_streaming(demonstracao)
        return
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
        for coluna, (rotulo, campo, icone) in zip(st.columns(4), [
                ("Recebidos", "recebidos", ":material/move_to_inbox:"),
                ("Válidos", "validos", ":material/check_circle:"),
                ("Inválidos", "invalidos", ":material/block:"),
                ("Duplicados", "duplicados", ":material/content_copy:")]):
            coluna.metric(rotulo, numero(lotes[campo].sum(), 0), icon=icone, border=True)
        com_latencia = lotes.dropna(subset=["latencia_p50_ms"])
        if not com_latencia.empty:
            atual = com_latencia.iloc[-1]
            st.caption("Latência do último micro-lote, da produção do evento até o consumo")
            for coluna, (rotulo, campo) in zip(st.columns(4), [
                    ("p50", "latencia_p50_ms"), ("p95", "latencia_p95_ms"), ("Máxima", "latencia_max_ms"),
                    ("Até o Gold (p50)", "latencia_gold_p50_ms")]):
                coluna.metric(rotulo, numero(atual[campo] / 1000, 1, " s"), icon=":material/timer:", border=True)
            with st.container(border=True):
                grafico_latencia(com_latencia)

    with st.container(border=True):
        st.subheader(":material/inbox: Últimos eventos que chegaram ao Gold")
        if eventos.empty:
            st.info("Nenhum evento no Gold ainda.")
        else:
            tabela_legivel(hora_local(eventos, "produced_at", "ingested_at"))

    with st.container(border=True):
        st.subheader(":material/block: Quarentena")
        if quarentena.empty:
            st.info("Nenhum evento rejeitado.")
        else:
            motivos = quarentena["motivo"].value_counts().rename_axis("motivo").reset_index(name="eventos")
            c1, c2 = st.columns([1, 2])
            with c1:
                tabela_legivel(motivos)
            with c2:
                tabela_legivel(hora_local(quarentena, "ingested_at"))
    rodape(lotes=b_lotes, eventos=b_eventos, quarentena=b_quarentena)


def grafico_latencia(lotes):
    st.subheader(":material/timer: Latência por micro-lote, da produção ao consumo")
    nomes = {"latencia_p50_ms": "p50", "latencia_p95_ms": "p95", "latencia_max_ms": "máxima"}
    longos = lotes.tail(30).assign(
        hora=lambda d: d["processado_em"].dt.tz_convert(FUSO).dt.tz_localize(None),
        lote=lambda d: d["lote_id"].str[:8])
    longos = longos.melt(["hora", "lote", "recebidos"], list(nomes), "medida", "ms")
    longos["medida"], longos["segundos"] = longos["medida"].map(nomes), longos["ms"] / 1000
    medidas = ["p50", "p95", "máxima"]
    grafico = alt.Chart(longos).mark_line(point=alt.OverlayMarkDef(size=64), strokeWidth=2).encode(
        x=alt.X("hora:T", title="Hora do processamento do micro-lote", axis=alt.Axis(format="%H:%M:%S", labelAngle=0, tickCount=6)),
        y=alt.Y("segundos:Q", title="Latência (segundos)", scale=alt.Scale(zero=True)),
        color=alt.Color("medida:N", title="Medida", sort=medidas,
                        scale=alt.Scale(domain=medidas, range=[AZUL, NEUTRO, VERDE])),
        # p95 e máxima costumam coincidir em lotes pequenos: o tracejado deixa as duas visíveis
        strokeDash=alt.StrokeDash("medida:N", sort=medidas, legend=None,
                                  scale=alt.Scale(domain=medidas, range=[[1, 0], [1, 0], [6, 4]])),
        tooltip=[alt.Tooltip("hora:T", title="processado em", format="%d/%m %H:%M:%S"), "lote", "medida",
                 alt.Tooltip("segundos:Q", format=".2f"), "recebidos"])
    st.altair_chart(grafico, width="stretch")


# ---------- Saúde do pipeline ----------

def pagina_saude(demonstracao):
    st.title(":material/monitor_heart: Saúde do pipeline")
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
    if ultimas:
        colunas = [c for _ in range(0, len(ultimas), 3) for c in st.columns(3)]  # 3 por linha: nomes cabem
        for coluna, u in zip(colunas, ultimas):
            ok = u.status == "SUCESSO"
            coluna.metric(u.etapa, "OK" if ok else "Falhou", border=True,
                          icon=":material/check_circle:" if ok else ":material/error:",
                          help=f"Terminou em {pd.Timestamp(u.fim).tz_convert(FUSO):%d/%m/%Y %H:%M}, "
                               f"execução {u.run_id[:8]}.")
    with st.container(border=True):
        st.subheader(":material/checklist: Última execução de cada etapa")
        st.dataframe(pd.DataFrame(map(descrever, ultimas)), hide_index=True)
        faltam = [e for e in ETAPAS if not ultima(rodadas, e)]
        if faltam:
            st.caption("Sem execução registrada: " + ", ".join(faltam))
    with st.container(border=True):
        st.subheader(":material/history: Histórico")
        etapa = st.selectbox("Etapa", ["Todas", *ETAPAS])
        st.dataframe(pd.DataFrame([descrever(r) for r in reversed(rodadas) if etapa in ("Todas", r.etapa)]),
                     hide_index=True)
    st.caption("A verificação completa, com atualização da fonte e expiração das tabelas, é "
               "`python src/monitoramento/saude.py`.")
    rodape(metricas=lidos)


# ---------- Indicadores (Gold) ----------

def pagina_indicadores(demonstracao):
    st.title(":material/insights: Indicadores de alfabetização")
    st.caption("Camada Gold: taxa de alfabetização, metas e evolução, por UF e município.")
    ind, b_ind = ler_gold("indicadores", demonstracao)
    metas, b_metas = ler_gold("metas", demonstracao)
    if ind.empty or metas.empty:
        st.info("O Gold ainda não foi publicado: rode `python src/gold/gold.py`.")
        return

    filtros = st.container(border=True)
    c1, c2, c3, c4, c5 = filtros.columns([1, 0.8, 1.7, 0.8, 1.3])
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
    ufs_ano = ind[(ind["nivel"] == "uf") & (ind["ano"] == ano)]
    aba_ranking, aba_mapa = st.container(border=True).tabs(
        [":material/bar_chart: Ranking por UF", ":material/map: Mapa"])
    with aba_ranking:
        ranking(ufs_ano, ano, rede)
    with aba_mapa:
        st.subheader(f":material/map: Taxa de alfabetização por UF, {ano}")
        st.caption(f"Rede {REDES.get(rede, rede)}")
        if origem == "ambos":
            st.caption("O mapa mostra uma origem por vez: aqui, a oficial.")
        so_uma = ufs_ano[ufs_ano["origem"] == origens[0]]
        st.altair_chart(mapa_uf(so_uma, "taxa_alfabetizacao", "Alfabetizados (%)"), width="stretch")
    with st.container(border=True):
        meta_vs_resultado(metas[metas["ano"] == ano], ano, rede, uf, municipio)
    with st.container(border=True):
        evolucao(ind, metas, rede, uf, municipio)
    rodape(indicadores=b_ind, metas=b_metas)


def ranking(ufs, ano, rede):
    st.subheader(f":material/bar_chart: Taxa de alfabetização por UF, {ano}")
    st.caption(f"Rede {REDES.get(rede, rede)}")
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
    st.subheader(f":material/flag: Meta vs resultado por {'UF' if nivel == 'uf' else 'município de ' + uf}, {ano}")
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
        duas = com_meta["origem"].nunique() > 1
        # Com uma origem só, a cor diz a situação; com as duas, a cor continua sendo a origem
        cor = (alt.Color("origem:N", title="Resultado", scale=COR_ORIGEM) if duas
               else alt.Color("situacao:N", title="Situação", scale=COR_SITUACAO))
        ordem = alt.EncodingSortField("distancia_pp", op="max", order="descending")
        base = alt.Chart(com_meta).encode(y=alt.Y("id_territorio:N", title="Território", sort=ordem,
                                                 axis=alt.Axis(labelOverlap=False)),
                                          yOffset=alt.YOffset("origem:N") if duas else alt.Undefined)
        dica = ["id_territorio", "origem", alt.Tooltip("resultado:Q", format=".2f"), "meta",
                alt.Tooltip("distancia_pp:Q", title="distância (pp)", format="+.2f"), "situacao"]
        barras = base.mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("resultado:Q", title="Alunos alfabetizados (%)", scale=alt.Scale(domain=[0, 100])),
            color=cor, tooltip=dica)
        # Traço branco com contorno escuro: aparece sobre barra verde ou vermelha e em fundo claro ou escuro
        contorno = base.mark_tick(thickness=5, size=20, color="#0f172a").encode(x="meta:Q", tooltip=dica)
        traco = base.mark_tick(thickness=2, size=16, color="#ffffff").encode(x="meta:Q", tooltip=dica)
        st.altair_chart((barras + contorno + traco).properties(height=alt.Step(26 if duas else 22)), width="stretch")
        st.caption("Ordem: de quem mais passou da meta para quem ficou mais longe. Barra: resultado. "
                   "Traço branco: meta do ano.")
    tabela = recorte.assign(situacao=recorte["situacao"].map(SITUACOES)).sort_values("id_territorio")[
        ["origem", "id_territorio", "resultado", "meta", "distancia_pp", "situacao", "ano_referencia_meta",
         "origem_resultado", "origem_meta"]]
    tabela["ano_referencia_meta"] = tabela["ano_referencia_meta"].astype("Int64")
    st.dataframe(tabela.astype(object).where(tabela.notna(), "—"), hide_index=True, column_config={
        "origem": "Origem", "id_territorio": "Território", "resultado": "Resultado (%)", "meta": "Meta (%)",
        "distancia_pp": "Distância (pp)", "situacao": "Situação", "ano_referencia_meta": "Meta definida em",
        "origem_resultado": "Fonte do resultado", "origem_meta": "Fonte da meta"})


def evolucao(ind, metas, rede, uf, municipio):
    if uf == "Todas":
        nome = "Brasil (média ponderada dos municípios)"
        serie = metas[metas["nivel"] == "brasil"].rename(columns={"resultado": "taxa"})
    else:
        territorio = uf if municipio == "Todos" else municipio
        nome = uf if municipio == "Todos" else f"município {municipio}"
        serie = ind[ind["id_territorio"] == territorio].rename(columns={"taxa_alfabetizacao": "taxa"})
    st.subheader(f":material/timeline: Evolução: {nome}")
    st.caption(f"Rede {REDES.get(rede, rede)}")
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


PAGINAS = {}  # preenchido em main(); a capa usa para os atalhos


def main():
    st.set_page_config(page_title="Alfabetização no Brasil · pipeline de dados", page_icon=":material/menu_book:",
                       layout="wide")
    st.logo(dados.RAIZ / "src" / "painel" / "logo.svg", size="large", link=REPOSITORIO)
    if PUBLICA:
        demonstracao = True
        st.sidebar.info("Versão pública: só leitura, com o retrato exportado do BigQuery.", icon=":material/lock:")
    else:
        demonstracao = st.sidebar.toggle("Modo demonstração (sem internet)", value="--demonstracao" in sys.argv)
    if demonstracao:
        exportado = dados.data_do_retrato()
        if exportado is None:
            st.error("Não há retrato exportado. Com acesso ao BigQuery, rode `python src/painel/exportar_retrato.py`.")
            return
        quando = pd.Timestamp(exportado)
        quando = quando.tz_convert(FUSO) if quando.tzinfo else quando
        st.sidebar.caption(f":material/schedule: Dados exportados em {quando:%d/%m/%Y, %H:%M}")
    st.sidebar.caption(":material/dark_mode: Tema claro ou escuro: menu ⋮, no canto superior direito.")
    st.sidebar.divider()
    st.sidebar.caption(f"**Tech Challenge, Fase 2** · [código no GitHub]({REPOSITORIO})\n\n"
                       "Gabriel Balbine de Andrades\n\nGerferson André Silva Costa\n\nGiulliano Alves Souza Machado")

    def pagina(funcao, titulo, icone, caminho, **extra):
        return st.Page(lambda: funcao(demonstracao), title=titulo, icon=icone, url_path=caminho, **extra)

    PAGINAS.update(
        inicio=pagina(pagina_capa, "Visão geral", ":material/home:", "inicio", default=True),
        indicadores=pagina(pagina_indicadores, "Indicadores", ":material/insights:", "indicadores"),
        streaming=pagina(pagina_streaming, "Streaming", ":material/bolt:", "streaming"),
        saude=pagina(pagina_saude, "Saúde do pipeline", ":material/monitor_heart:", "saude"))
    st.navigation(list(PAGINAS.values()), position="top").run()


main()
