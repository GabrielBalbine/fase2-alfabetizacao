// Site público do pipeline: lê os JSON de site/dados (gerados por src/painel/exportar_site.py) e desenha as
// quatro páginas. Só leitura e sem servidor: abre na hora e não depende de conexão aberta, como o Streamlit.

const AZUL = "#257de0", LARANJA = "#f47230", VERDE = "#00b894", VERMELHO = "#d63031";
const REDES = { "0": "Total", "1": "Federal", "2": "Estadual", "3": "Municipal", "4": "Privada",
                "5": "Pública (estadual e municipal)", "6": "Pública (com federal)" };
const SITUACOES = { "atingiu": ["check_circle", "atingiu", "verde"], "não atingiu": ["cancel", "não atingiu", "vermelho"],
                    "sem meta": ["remove_circle", "sem meta", "cinza"], "sem resultado": ["help", "sem resultado", "cinza"] };
const ETAPAS = ["bronze", "silver_staging", "qualidade", "silver", "gold", "streaming"];
const main = document.getElementById("conteudo");

// ---------- dados ----------

const cache = new Map();
function carregar(nome) {
  if (!cache.has(nome)) {
    cache.set(nome, fetch(`dados/${nome}`).then((r) => {
      if (!r.ok) throw new Error(`não foi possível ler dados/${nome} (HTTP ${r.status})`);
      return r.json();
    }));
  }
  return cache.get(nome);
}
// O exportador grava em colunas para encolher os arquivos; aqui as linhas voltam a ser objetos
const registros = (t) => t.linhas.map((l) => Object.fromEntries(t.colunas.map((c, i) => [c, l[i]])));

// ---------- formatação ----------

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
function num(v, casas = 1, unidade = "") {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  return new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas }).format(v) + unidade;
}
const dataHora = (iso) => (iso ? iso.replace(/^(\d{4})-(\d{2})-(\d{2})T(.*)$/, "$3/$2/$1 $4") : "—");
const icone = (nome) => `<span class="icone" aria-hidden="true">${nome}</span>`;
const unicos = (lista) => [...new Set(lista)];

function numero({ rotulo, valor, detalhe = "", icon = "", classe = "" }) {
  return `<div class="cartao numero ${classe}">
    <div class="rotulo">${icon ? icone(icon) : ""}${esc(rotulo)}</div>
    <div class="valor">${esc(valor)}</div>${detalhe ? `<div class="detalhe">${detalhe}</div>` : ""}</div>`;
}
const aviso = (tipo, texto, icon = "info") => `<div class="aviso ${tipo}" role="status">${icone(icon)}<div>${texto}</div></div>`;

// colunas: [{ campo, titulo, num: casas decimais (opcional), fmt: função (opcional) }]
function tabela(linhas, colunas) {
  if (!linhas.length) return aviso("info", "Nada para mostrar neste recorte.");
  const cab = colunas.map((c) => `<th scope="col" class="${c.num !== undefined ? "num" : ""}">${esc(c.titulo)}</th>`).join("");
  const corpo = linhas.map((l) => "<tr>" + colunas.map((c) => {
    const v = l[c.campo];
    const texto = c.fmt ? c.fmt(v, l) : c.num !== undefined ? num(v, c.num) : esc(v ?? "—");
    return `<td class="${c.num !== undefined ? "num" : ""}">${texto}</td>`;
  }).join("") + "</tr>").join("");
  return `<div class="tabela" tabindex="0"><table><thead><tr>${cab}</tr></thead><tbody>${corpo}</tbody></table></div>`;
}

// ---------- tema ----------

const TEMAS = { sistema: ["contrast", "Sistema"], claro: ["light_mode", "Claro"], escuro: ["dark_mode", "Escuro"] };
const botaoTema = document.getElementById("tema");
function aplicarTema() {
  const escolha = localStorage.getItem("tema") || "sistema";
  const escuro = escolha === "escuro" || (escolha === "sistema" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.tema = escuro ? "escuro" : "claro";
  const [ic, nome] = TEMAS[escolha];
  botaoTema.innerHTML = `${icone(ic)}<span class="tema-nome">${nome}</span>`;
  botaoTema.setAttribute("aria-label", `Tema: ${nome}. Clique para trocar`);
}
botaoTema.addEventListener("click", () => {
  const ordem = Object.keys(TEMAS);
  const atual = localStorage.getItem("tema") || "sistema";
  localStorage.setItem("tema", ordem[(ordem.indexOf(atual) + 1) % ordem.length]);
  aplicarTema();
  mostrar();  // os gráficos leem as cores do tema na hora de desenhar
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { aplicarTema(); mostrar(); });

function cor(variavel) { return getComputedStyle(document.documentElement).getPropertyValue(variavel).trim(); }

// ---------- gráficos (Vega-Lite) ----------

const LOCALE = { decimal: ",", thousands: ".", grouping: [3], currency: ["R$ ", ""] };
async function desenhar(alvo, spec) {
  const el = typeof alvo === "string" ? document.getElementById(alvo) : alvo;
  if (!el) return;
  if (!window.vegaEmbed) { el.innerHTML = aviso("erro", "Não foi possível carregar a biblioteca de gráficos."); return; }
  const texto2 = cor("--texto-2"), grade = cor("--grade"), borda = cor("--borda");
  const config = {
    background: null, font: "Inter, sans-serif", view: { stroke: null },
    axis: { labelColor: texto2, titleColor: texto2, gridColor: grade, domainColor: borda, tickColor: borda,
            labelFontSize: 11, titleFontSize: 12, titleFontWeight: 500 },
    legend: { labelColor: texto2, titleColor: texto2, labelFontSize: 12, titleFontSize: 12, titleFontWeight: 500 },
  };
  await window.vegaEmbed(el, {
    $schema: "https://vega.github.io/schema/vega-lite/v6.json", width: "container",
    autosize: { type: "fit-x", contains: "padding" }, config, ...spec,
  }, { actions: false, renderer: "svg", formatLocale: LOCALE });
}

const COR_ORIGEM = { domain: ["oficial", "simulado"], range: [AZUL, LARANJA] };
// A cor segue a origem; a legenda só aparece quando há as duas na tela
const corOrigem = (dados, titulo = "Origem") => ({ field: "origem", title: titulo, scale: COR_ORIGEM,
  ...(unicos(dados.map((d) => d.origem)).length > 1 ? {} : { legend: null }) });

function specMapa(valores, altura = 440) {
  const malha = { url: "dados/uf.topojson", format: { type: "topojson", feature: "BRUF" } };
  const borda = cor("--cartao");
  return {
    height: altura, projection: { type: "mercator" },
    layer: [
      { data: malha, mark: { type: "geoshape", fill: "#94a3b8", stroke: borda, strokeWidth: 1 },
        encoding: { tooltip: [{ field: "properties.sigla_uf", title: "UF" }] } },
      { data: malha,
        transform: [{ calculate: "datum.properties.sigla_uf", as: "sigla_uf" },
                    { lookup: "sigla_uf", from: { data: { values: valores }, key: "sigla_uf", fields: ["taxa", "situacao"] } },
                    { filter: "isValid(datum.taxa)" }],
        mark: { type: "geoshape", stroke: borda, strokeWidth: 1 },
        encoding: {
          color: { field: "taxa", type: "quantitative", title: "Alfabetizados (%)", scale: { scheme: "blues" },
                   legend: { orient: "bottom", gradientLength: 260 } },
          tooltip: [{ field: "sigla_uf", title: "UF" }, { field: "taxa", title: "Alfabetizados (%)", format: ".1f" },
                    { field: "situacao", title: "Situação diante da meta" }],
        } },
    ],
  };
}

// ---------- página: visão geral ----------

function diagrama() {
  const nos = [
    ["inep", 10, 20, 190, "Base dos Dados", "INEP, BigQuery público", ""],
    ["bronze", 240, 20, 190, "Bronze", "cópia fiel, com histórico", ""],
    ["qualidade", 240, 95, 190, "Qualidade", "regras bloqueantes", "amarelo"],
    ["silver", 470, 58, 200, "Silver", "limpa, padronizada, testada", ""],
    ["produtor", 240, 170, 190, "Produtor", "eventos simulados", "quente"],
    ["fila", 470, 170, 200, "Fila + micro-lotes", "dedup e quarentena", "quente"],
    ["gold", 710, 110, 210, "Gold", "indicadores, metas, Fase 3", "gold"],
    ["painel", 960, 110, 130, "Painel e site", "o que você vê aqui", "painel"],
  ];
  const caixa = Object.fromEntries(nos.map(([id, x, y, w]) => [id, { x, y, w, h: 52 }]));
  const liga = (a, b, tracejado = false) => {
    const x1 = caixa[a].x + caixa[a].w, y1 = caixa[a].y + 26, x2 = caixa[b].x - 4, y2 = caixa[b].y + 26;
    const meio = (x1 + x2) / 2;
    return `<path class="${tracejado ? "tracejado" : ""}" marker-end="url(#seta)" d="M${x1},${y1} C${meio},${y1} ${meio},${y2} ${x2},${y2}"/>`;
  };
  return `<div style="overflow-x:auto"><svg class="fluxo" viewBox="0 0 1100 235" style="min-width:720px" role="img"
    aria-label="Fluxo: Base dos Dados para Bronze, Silver e Gold; regras de qualidade bloqueiam a Silver; produtor e fila de micro-lotes alimentam o Gold; o Gold alimenta o painel e o site">
    <defs><marker id="seta" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"/></marker></defs>
    ${liga("inep", "bronze")}${liga("bronze", "silver")}${liga("qualidade", "silver", true)}${liga("silver", "gold")}
    ${liga("produtor", "fila")}${liga("fila", "gold")}${liga("gold", "painel")}
    ${nos.map(([id, x, y, w, titulo, sub, classe]) => `<g class="no ${classe}"><rect x="${x}" y="${y}" width="${w}" height="52" rx="10"/>
      <text x="${x + w / 2}" y="${y + 22}" text-anchor="middle">${esc(titulo)}</text>
      <text class="sub" x="${x + w / 2}" y="${y + 39}" text-anchor="middle">${esc(sub)}</text></g>`).join("")}
  </svg></div>`;
}

async function paginaInicio() {
  const [resumo, uf] = await Promise.all([carregar("resumo.json"), carregar("uf.json")]);
  const c = resumo.capa, b = c.brasil, ano = c.ano;
  const pctMun = c.municipios.com_meta ? (100 * c.municipios.atingiu) / c.municipios.com_meta : null;
  main.innerHTML = `
    <section class="cabecalho">
      <h1>${icone("menu_book")} Alfabetização no Brasil</h1>
      <div class="selos">
        <span class="selo azul">${icone("database")}BigQuery</span><span class="selo verde">${icone("savings")}custo zero</span>
        <span class="selo laranja">${icone("bolt")}streaming</span><span class="selo violeta">${icone("layers")}Bronze · Silver · Gold</span>
        <span class="selo cinza">${icone("school")}dados do INEP</span>
      </div>
      <p class="sub">Pipeline de dados do <strong>Indicador Criança Alfabetizada</strong>, do dado bruto ao indicador:
        ingestão em lote, camadas <strong>Bronze → Silver → Gold</strong> no BigQuery, regras de qualidade que bloqueiam a
        publicação, monitoramento com alerta de falha e um <strong>streaming</strong> de eventos simulados que chega à
        camada analítica em micro-lotes.</p>
    </section>
    <div class="grade">
      ${b ? numero({ rotulo: `Brasil, ${ano}`, valor: num(b.resultado, 2, "%"), icon: "flag",
                     detalhe: `<span class="selo ${b.distancia_pp >= 0 ? "verde" : "vermelho"}">${icone(b.distancia_pp >= 0 ? "arrow_upward" : "arrow_downward")}${num(b.distancia_pp, 2)} pp da meta (${num(b.meta, 1, "%")})</span>
                               <br>Rede pública, média dos municípios ponderada pelo peso amostral` }) : ""}
      ${numero({ rotulo: "UFs na meta", valor: `${c.ufs.atingiu} de ${c.ufs.com_meta}`, icon: "map",
                 detalhe: `Rede pública (estadual e municipal)${c.ufs.sem_meta ? `. ${c.ufs.sem_meta} UF sem meta publicada` : ""}` })}
      ${numero({ rotulo: "Municípios na meta", valor: num(pctMun, 0, "%"), icon: "location_city",
                 detalhe: `Rede municipal: ${num(c.municipios.atingiu, 0)} de ${num(c.municipios.com_meta, 0)} municípios com meta e resultado` })}
      ${c.streaming ? numero({ rotulo: "Eventos no streaming", valor: num(c.streaming.recebidos, 0), icon: "bolt",
                 detalhe: `${num(c.streaming.validos, 0)} válidos, ${num(c.streaming.invalidos, 0)} na quarentena e ${num(c.streaming.duplicados, 0)} duplicados descartados` }) : ""}
    </div>
    <div class="grade lados" style="margin-top:1rem">
      <section class="cartao" aria-labelledby="t-mapa">
        <h2 id="t-mapa">${icone("public")} Alfabetização por UF, ${ano}</h2>
        <div id="mapa-capa" class="grafico"></div>
        <p class="legenda">Rede pública (estadual e municipal), dado oficial do INEP. Cinza: UF sem taxa publicada nesse recorte. Malha: IBGE.</p>
      </section>
      <section aria-labelledby="t-explore">
        <h2 id="t-explore" style="margin:.2rem 0 .8rem">${icone("explore")} Explore</h2>
        <div class="atalhos">
          <a class="cartao atalho" href="#/indicadores"><strong>${icone("insights")} Indicadores</strong><span class="legenda">Ranking, mapa, meta vs resultado e evolução por UF e município.</span></a>
          <a class="cartao atalho" href="#/streaming"><strong>${icone("bolt")} Streaming</strong><span class="legenda">Micro-lotes, latência e a quarentena dos eventos inválidos.</span></a>
          <a class="cartao atalho" href="#/saude"><strong>${icone("monitor_heart")} Saúde do pipeline</strong><span class="legenda">Última execução de cada etapa, com as falhas em destaque.</span></a>
          <a class="cartao atalho" href="https://github.com/gerferson-andre/fase2-alfabetizacao"><strong>${icone("code")} Código no GitHub</strong><span class="legenda">README com a arquitetura, as decisões e as evidências de cada execução.</span></a>
        </div>
      </section>
    </div>
    <section class="cartao" aria-labelledby="t-fluxo">
      <h2 id="t-fluxo">${icone("account_tree")} Como os dados fluem</h2>
      ${diagrama()}
    </section>`;
  const ind = registros(uf.indicadores), metas = registros(uf.metas);
  const situacao = Object.fromEntries(metas.filter((m) => m.origem === "oficial" && m.nivel === "uf" && m.ano === ano && m.rede === "5")
    .map((m) => [m.sigla_uf, m.situacao]));
  const valores = ind.filter((i) => i.origem === "oficial" && i.nivel === "uf" && i.ano === ano && i.rede === "5")
    .map((i) => ({ sigla_uf: i.sigla_uf, taxa: i.taxa_alfabetizacao, situacao: situacao[i.sigla_uf] ?? "—" }));
  await desenhar("mapa-capa", specMapa(valores));
}

// ---------- página: indicadores ----------

const estado = { origem: "oficial", ano: null, rede: "5", uf: "Todas", municipio: "Todos", aba: "ranking" };

function select(id, rotulo, opcoes, atual, { desativado = false, nome = (v) => v } = {}) {
  return `<label class="campo" for="${id}">${esc(rotulo)}<select id="${id}" ${desativado ? "disabled" : ""}>
    ${opcoes.map((o) => `<option value="${esc(o)}" ${String(o) === String(atual) ? "selected" : ""}>${esc(nome(o))}</option>`).join("")}
  </select></label>`;
}

async function paginaIndicadores() {
  const uf = await carregar("uf.json");
  let ind = registros(uf.indicadores), metas = registros(uf.metas);
  if (estado.uf !== "Todas") {
    const mun = await carregar(`municipios/${estado.uf}.json`).catch(() => null);
    if (mun) { ind = ind.concat(registros(mun.indicadores)); metas = metas.concat(registros(mun.metas)); }
  }
  const anos = unicos(ind.map((i) => i.ano)).sort((a, b) => b - a);
  if (estado.ano === null) estado.ano = Math.max(...ind.filter((i) => i.origem === "oficial").map((i) => i.ano));
  const redes = unicos(ind.map((i) => i.rede)).sort();
  const ufs = unicos(ind.filter((i) => i.nivel === "uf").map((i) => i.sigla_uf)).sort();
  const municipios = unicos(ind.filter((i) => i.nivel === "municipio" && i.sigla_uf === estado.uf).map((i) => i.id_territorio)).sort();
  const origens = estado.origem === "ambos" ? ["oficial", "simulado"] : [estado.origem];
  const { ano, rede } = estado;
  const indF = ind.filter((i) => origens.includes(i.origem) && i.rede === rede);
  const metasF = metas.filter((m) => origens.includes(m.origem) && m.rede === rede);
  const ufsAno = indF.filter((i) => i.nivel === "uf" && i.ano === ano);

  main.innerHTML = `
    <section class="cabecalho">
      <h1>${icone("insights")} Indicadores de alfabetização</h1>
      <p class="sub">Camada Gold: taxa de alfabetização, metas e evolução, por UF e município.</p>
    </section>
    <form class="cartao filtros" aria-label="Filtros" onsubmit="return false">
      ${select("f-origem", "Origem", ["oficial", "simulado", "ambos"], estado.origem)}
      ${select("f-ano", "Ano", anos, ano)}
      ${select("f-rede", "Rede", redes, rede, { nome: (r) => REDES[r] ?? r })}
      ${select("f-uf", "UF", ["Todas", ...ufs], estado.uf)}
      ${select("f-municipio", "Município (código IBGE)", ["Todos", ...municipios], estado.municipio, { desativado: estado.uf === "Todas" })}
    </form>
    ${estado.origem !== "oficial" ? aviso("alerta", "Esta visão inclui dados <strong>simulados</strong>, gerados para a demonstração. Eles não são resultado oficial.", "warning") : ""}
    <section class="cartao" aria-labelledby="t-uf">
      <div class="abas" role="tablist">
        <button role="tab" id="aba-ranking" aria-selected="${estado.aba === "ranking"}">${icone("bar_chart")}Ranking por UF</button>
        <button role="tab" id="aba-mapa" aria-selected="${estado.aba === "mapa"}">${icone("map")}Mapa</button>
      </div>
      <h2 id="t-uf">${icone(estado.aba === "mapa" ? "map" : "bar_chart")} Taxa de alfabetização por UF, ${ano}</h2>
      <p class="legenda">Rede ${esc(REDES[rede] ?? rede)}${estado.aba === "mapa" && estado.origem === "ambos" ? ". O mapa mostra uma origem por vez: aqui, a oficial." : ""}</p>
      <div id="g-uf" class="grafico"></div>
    </section>
    <section class="cartao" id="meta" aria-labelledby="t-meta"></section>
    <section class="cartao" aria-labelledby="t-evolucao" id="evolucao"></section>`;

  const ligar = (id, campo, depois = () => {}) => document.getElementById(id).addEventListener("change", (e) => {
    estado[campo] = campo === "ano" ? Number(e.target.value) : e.target.value;
    depois();
    redesenhar(id);
  });
  ligar("f-origem", "origem"); ligar("f-ano", "ano"); ligar("f-rede", "rede");
  ligar("f-uf", "uf", () => { estado.municipio = "Todos"; }); ligar("f-municipio", "municipio");
  for (const aba of ["ranking", "mapa"]) {
    document.getElementById(`aba-${aba}`).addEventListener("click", () => { estado.aba = aba; redesenhar(`aba-${aba}`); });
  }

  // UF: ranking ou mapa
  const comTaxa = ufsAno.filter((i) => i.taxa_alfabetizacao !== null);
  if (estado.aba === "mapa") {
    await desenhar("g-uf", specMapa(ufsAno.filter((i) => i.origem === origens[0])
      .map((i) => ({ sigla_uf: i.sigla_uf, taxa: i.taxa_alfabetizacao, situacao: "—" })), 520));
  } else if (!comTaxa.length) {
    document.getElementById("g-uf").innerHTML = aviso("info", "Nenhuma UF com resultado neste recorte.");
  } else {
    const duas = unicos(comTaxa.map((i) => i.origem)).length > 1;
    await desenhar("g-uf", {
      data: { values: comTaxa }, height: { step: duas ? 26 : 20 },
      mark: { type: "bar", cornerRadiusEnd: 4 },
      encoding: {
        y: { field: "sigla_uf", type: "nominal", title: "UF", sort: { field: "taxa_alfabetizacao", op: "max", order: "descending" } },
        ...(duas ? { yOffset: { field: "origem" } } : {}),
        x: { field: "taxa_alfabetizacao", type: "quantitative", title: "Alunos alfabetizados (%)", scale: { domain: [0, 100] } },
        color: corOrigem(comTaxa),
        tooltip: [{ field: "sigla_uf", title: "UF" }, { field: "origem" }, { field: "taxa_alfabetizacao", title: "taxa (%)", format: ".2f" },
                  { field: "alunos_avaliados", title: "alunos avaliados", format: ",.0f" }],
      },
    });
  }

  await metaVsResultado(metasF.filter((m) => m.ano === ano));
  await evolucao(indF, metasF);
}

async function metaVsResultado(metas) {
  const nivel = estado.uf === "Todas" ? "uf" : "municipio";
  let recorte = metas.filter((m) => m.nivel === nivel);
  if (estado.uf !== "Todas") recorte = recorte.filter((m) => m.sigla_uf === estado.uf);
  if (estado.municipio !== "Todos") recorte = recorte.filter((m) => m.id_territorio === estado.municipio);
  const conta = (s) => recorte.filter((m) => m.situacao === s).length;
  const comMeta = recorte.filter((m) => m.meta !== null && m.resultado !== null);
  const el = document.getElementById("meta");
  el.innerHTML = `
    <h2 id="t-meta">${icone("flag")} Meta vs resultado por ${nivel === "uf" ? "UF" : `município de ${esc(estado.uf)}`}, ${estado.ano}</h2>
    <div class="contagens">${Object.entries(SITUACOES).map(([s, [ic, nome, classe]]) =>
      `<div class="numero"><div class="rotulo"><span class="selo ${classe}">${icone(ic)}${nome}</span></div><div class="valor">${num(conta(s), 0)}</div></div>`).join("")}</div>
    ${recorte.length && !recorte.some((m) => m.meta !== null) ? aviso("info", "Nenhum território deste recorte tem meta. A fonte só publica metas da rede municipal para municípios e da rede pública (estadual e municipal) para UFs, a partir de 2024. “Sem meta” não significa que a meta deixou de ser atingida.") : ""}
    ${!recorte.length ? aviso("info", "Nenhum território neste recorte.") : ""}
    ${comMeta.length > 0 && comMeta.length <= 60 ? `<div id="g-meta" class="grafico"></div>` : ""}
    ${comMeta.length > 60 ? `<p class="legenda">São ${num(comMeta.length, 0)} territórios com meta: o gráfico aparece com até 60; escolha um município ou veja a tabela.</p>` : ""}
    ${recorte.length ? tabela([...recorte].sort((a, b) => a.id_territorio.localeCompare(b.id_territorio)), [
      { campo: "origem", titulo: "Origem" }, { campo: "id_territorio", titulo: "Território" },
      { campo: "resultado", titulo: "Resultado (%)", num: 2 }, { campo: "meta", titulo: "Meta (%)", num: 1 },
      { campo: "distancia_pp", titulo: "Distância (pp)", num: 2 },
      { campo: "situacao", titulo: "Situação", fmt: (v) => { const s = SITUACOES[v]; return s ? `<span class="selo ${s[2]}">${icone(s[0])}${s[1]}</span>` : esc(v); } },
      { campo: "ano_referencia_meta", titulo: "Meta definida em", fmt: (v) => esc(v ?? "—") },
      { campo: "origem_resultado", titulo: "Fonte do resultado" }, { campo: "origem_meta", titulo: "Fonte da meta" },
    ]) : ""}`;
  if (comMeta.length > 0 && comMeta.length <= 60) {
    const duas = unicos(comMeta.map((m) => m.origem)).length > 1;
    // Ordem explícita: o sort por campo não vale entre as camadas do gráfico
    const ordem = unicos([...comMeta].sort((a, b) => b.distancia_pp - a.distancia_pp).map((m) => m.id_territorio));
    const y = { field: "id_territorio", type: "nominal", title: "Território", axis: { labelOverlap: false },
                sort: ordem };
    const dica = [{ field: "id_territorio", title: "território" }, { field: "origem" }, { field: "resultado", format: ".2f" },
                  { field: "meta" }, { field: "distancia_pp", title: "distância (pp)", format: "+.2f" }, { field: "situacao" }];
    const off = duas ? { yOffset: { field: "origem" } } : {};
    await desenhar("g-meta", {
      data: { values: comMeta }, height: { step: duas ? 26 : 22 },
      encoding: { y, ...off },
      layer: [
        { mark: { type: "bar", cornerRadiusEnd: 4 }, encoding: {
          x: { field: "resultado", type: "quantitative", title: "Alunos alfabetizados (%)", scale: { domain: [0, 100] } },
          color: duas ? corOrigem(comMeta, "Resultado")
                      : { field: "situacao", title: "Situação", scale: { domain: ["atingiu", "não atingiu"], range: [VERDE, VERMELHO] } },
          tooltip: dica } },
        // Traço branco com contorno escuro: aparece sobre barra verde ou vermelha e em fundo claro ou escuro
        { mark: { type: "tick", thickness: 5, size: 20, color: "#0f172a" }, encoding: { x: { field: "meta", type: "quantitative" }, tooltip: dica } },
        { mark: { type: "tick", thickness: 2, size: 16, color: "#ffffff" }, encoding: { x: { field: "meta", type: "quantitative" }, tooltip: dica } },
      ],
    });
    document.getElementById("g-meta").insertAdjacentHTML("afterend",
      `<p class="legenda">Ordem: de quem mais passou da meta para quem ficou mais longe. Barra: resultado. Traço branco: meta do ano.</p>`);
  }
}

async function evolucao(ind, metas) {
  let nome, serie;
  if (estado.uf === "Todas") {
    nome = "Brasil (média ponderada dos municípios)";
    serie = metas.filter((m) => m.nivel === "brasil").map((m) => ({ ...m, taxa: m.resultado }));
  } else {
    const territorio = estado.municipio === "Todos" ? estado.uf : estado.municipio;
    nome = estado.municipio === "Todos" ? estado.uf : `município ${estado.municipio}`;
    serie = ind.filter((i) => i.id_territorio === territorio).map((i) => ({ ...i, taxa: i.taxa_alfabetizacao }));
  }
  serie = serie.filter((s) => s.taxa !== null).sort((a, b) => a.ano - b.ano);
  const el = document.getElementById("evolucao");
  el.innerHTML = `<h2 id="t-evolucao">${icone("timeline")} Evolução: ${esc(nome)}</h2>
    <p class="legenda">Rede ${esc(REDES[estado.rede] ?? estado.rede)}</p><div id="g-evolucao" class="grafico"></div>`;
  if (!serie.length) { document.getElementById("g-evolucao").innerHTML = aviso("info", "Sem resultado para este território na rede escolhida."); return; }
  await desenhar("g-evolucao", {
    data: { values: serie }, height: 260,
    mark: { type: "line", point: { size: 80 }, strokeWidth: 2 },
    encoding: {
      x: { field: "ano", type: "ordinal", title: "Ano", axis: { labelAngle: 0 } },
      y: { field: "taxa", type: "quantitative", title: "Alunos alfabetizados (%)", scale: { domain: [0, 100] } },
      color: corOrigem(serie),
      tooltip: [{ field: "ano" }, { field: "origem" }, { field: "taxa", title: "taxa (%)", format: ".2f" }],
    },
  });
}

// Redesenha a página e devolve o foco ao controle usado, para quem navega pelo teclado não se perder
async function redesenhar(idFoco) {
  await mostrar(false);
  document.getElementById(idFoco)?.focus();
}

// ---------- página: streaming ----------

async function paginaStreaming() {
  const s = await carregar("streaming.json");
  const lotes = registros(s.lotes), eventos = registros(s.eventos), quarentena = registros(s.quarentena);
  const soma = (c) => lotes.reduce((t, l) => t + (l[c] ?? 0), 0);
  const comLatencia = lotes.filter((l) => l.latencia_p50_ms !== null);
  const ultimo = comLatencia[comLatencia.length - 1];
  main.innerHTML = `
    <section class="cabecalho">
      <h1>${icone("bolt")} Streaming</h1>
      <p class="sub">Eventos simulados, processados em micro-lotes e gravados no Gold com origem = simulado.</p>
    </section>
    ${aviso("info", "No painel local, conectado ao BigQuery, esta página tem dois botões: um gera eventos e o outro consome um micro-lote, sempre com dry-run antes de gravar. Aqui você vê o resultado da última execução real.")}
    ${lotes.length ? `
    <div class="grade" style="--colunas:4">
      ${numero({ rotulo: "Recebidos", valor: num(soma("recebidos"), 0), icon: "move_to_inbox" })}
      ${numero({ rotulo: "Válidos", valor: num(soma("validos"), 0), icon: "check_circle" })}
      ${numero({ rotulo: "Inválidos", valor: num(soma("invalidos"), 0), icon: "block", detalhe: "foram para a quarentena" })}
      ${numero({ rotulo: "Duplicados", valor: num(soma("duplicados"), 0), icon: "content_copy", detalhe: "descartados pelo event_id" })}
    </div>
    ${ultimo ? `<p class="legenda" style="margin-top:1rem">Latência do último micro-lote, da produção do evento até o consumo</p>
    <div class="grade" style="--colunas:4">
      ${numero({ rotulo: "p50", valor: num(ultimo.latencia_p50_ms / 1000, 1, " s"), icon: "timer" })}
      ${numero({ rotulo: "p95", valor: num(ultimo.latencia_p95_ms / 1000, 1, " s"), icon: "timer" })}
      ${numero({ rotulo: "Máxima", valor: num(ultimo.latencia_max_ms / 1000, 1, " s"), icon: "timer" })}
      ${numero({ rotulo: "Até o Gold (p50)", valor: num(ultimo.latencia_gold_p50_ms / 1000, 1, " s"), icon: "timer" })}
    </div>
    <section class="cartao" aria-labelledby="t-lat"><h2 id="t-lat">${icone("timer")} Latência por micro-lote, da produção ao consumo</h2>
      <div id="g-latencia" class="grafico"></div>
      <p class="legenda">Quando p95 e máxima coincidem, a linha tracejada fica sobre a contínua.</p></section>` : ""}`
    : aviso("info", "Nenhum micro-lote processado ainda.")}
    <section class="cartao" aria-labelledby="t-ev"><h2 id="t-ev">${icone("inbox")} Últimos eventos que chegaram ao Gold</h2>
      ${tabela(eventos, [
        { campo: "produced_at", titulo: "Produzido em", fmt: dataHora }, { campo: "ingested_at", titulo: "Ingerido em", fmt: dataHora },
        { campo: "tipo_evento", titulo: "Tipo de evento" }, { campo: "id_territorio", titulo: "Território" }, { campo: "sigla_uf", titulo: "UF" },
        { campo: "ano", titulo: "Ano" }, { campo: "rede", titulo: "Rede" }, { campo: "valor", titulo: "Valor (%)", num: 2 },
        { campo: "origem", titulo: "Origem" }, { campo: "event_id", titulo: "ID do evento" }])}
    </section>
    <section class="cartao" aria-labelledby="t-q"><h2 id="t-q">${icone("block")} Quarentena</h2>
      <p class="legenda">Eventos rejeitados na validação, com o motivo. Nenhum deles chega ao Gold.</p>
      <div class="grade lados" style="grid-template-columns:minmax(0,1fr) minmax(0,2fr)">
        ${tabela(s.motivos, [{ campo: "motivo", titulo: "Motivo" }, { campo: "eventos", titulo: "Eventos", num: 0 }])}
        ${tabela(quarentena, [{ campo: "ingested_at", titulo: "Ingerido em", fmt: dataHora }, { campo: "motivo", titulo: "Motivo" },
                              { campo: "tipo_evento", titulo: "Tipo de evento" }, { campo: "event_id", titulo: "ID do evento" }])}
      </div>
    </section>`;
  if (ultimo) {
    const nomes = { latencia_p50_ms: "p50", latencia_p95_ms: "p95", latencia_max_ms: "máxima" };
    const longos = comLatencia.slice(-30).flatMap((l) => Object.entries(nomes).map(([c, medida]) => ({
      hora: l.processado_em, lote: l.lote_id.slice(0, 8), recebidos: l.recebidos, medida, segundos: l[c] / 1000 })));
    const medidas = ["p50", "p95", "máxima"];
    await desenhar("g-latencia", {
      data: { values: longos }, height: 280,
      mark: { type: "line", point: { size: 64 }, strokeWidth: 2 },
      encoding: {
        x: { field: "hora", type: "temporal", title: "Hora do processamento do micro-lote", axis: { format: "%H:%M:%S", labelAngle: 0, tickCount: 6 } },
        y: { field: "segundos", type: "quantitative", title: "Latência (segundos)", scale: { zero: true } },
        color: { field: "medida", title: "Medida", sort: medidas, scale: { domain: medidas, range: [AZUL, "#64748b", VERDE] }, legend: { symbolType: "stroke", symbolStrokeWidth: 2 } },
        strokeDash: { field: "medida", title: "Medida", sort: medidas, scale: { domain: medidas, range: [[1, 0], [1, 0], [6, 4]] } },
        tooltip: [{ field: "hora", type: "temporal", title: "processado em", format: "%d/%m %H:%M:%S" }, { field: "lote" },
                  { field: "medida" }, { field: "segundos", format: ".2f" }, { field: "recebidos" }],
      },
    });
  }
}

// ---------- página: saúde ----------

let etapaHistorico = "Todas";
async function paginaSaude() {
  const s = await carregar("saude.json");
  const ok = (u) => u.Status.includes("SUCESSO");
  const falhas = s.ultimas.filter((u) => !ok(u));
  const colunas = [{ campo: "Etapa", titulo: "Etapa" },
    { campo: "Status", titulo: "Status", fmt: (v) => ok({ Status: v }) ? `<span class="selo verde">${icone("check_circle")}sucesso</span>` : `<span class="selo vermelho">${icone("error")}falha</span>` },
    { campo: "Término", titulo: "Término" }, { campo: "Duração (s)", titulo: "Duração (s)", num: 1 },
    { campo: "Linhas lidas", titulo: "Linhas lidas", num: 0 }, { campo: "Linhas gravadas", titulo: "Linhas gravadas", num: 0 },
    { campo: "Erro", titulo: "Erro" }, { campo: "Execução", titulo: "Execução" }];
  main.innerHTML = `
    <section class="cabecalho">
      <h1>${icone("monitor_heart")} Saúde do pipeline</h1>
      <p class="sub">Cada etapa grava uma métrica por execução: início, fim, linhas e status. Uma falha em etapa crítica dispara o alerta.</p>
    </section>
    ${falhas.length ? falhas.map((u) => aviso("erro", `A última execução de <strong>${esc(u.Etapa)}</strong> (${esc(u["Execução"])}) falhou: ${esc(u.Erro)}`, "error")).join("")
                    : aviso("ok", "A última execução de todas as etapas registradas terminou com sucesso.", "check_circle")}
    <div class="grade" style="--colunas:3">
      ${s.ultimas.map((u) => numero({ rotulo: u.Etapa, valor: ok(u) ? "OK" : "Falhou", icon: ok(u) ? "check_circle" : "error",
                                       classe: ok(u) ? "ok" : "falha", detalhe: `Terminou em ${esc(u["Término"])}` })).join("")}
    </div>
    <section class="cartao" aria-labelledby="t-ult"><h2 id="t-ult">${icone("checklist")} Última execução de cada etapa</h2>
      ${tabela(s.ultimas, colunas)}
      ${s.faltam.length ? `<p class="legenda">Sem execução registrada: ${esc(s.faltam.join(", "))}</p>` : ""}
    </section>
    <section class="cartao" aria-labelledby="t-hist"><h2 id="t-hist">${icone("history")} Histórico</h2>
      <div style="max-width:280px;margin-top:.5rem">${select("f-etapa", "Etapa", ["Todas", ...ETAPAS], etapaHistorico)}</div>
      ${tabela(s.historico.filter((h) => etapaHistorico === "Todas" || h.Etapa === etapaHistorico), colunas)}
    </section>`;
  document.getElementById("f-etapa").addEventListener("change", (e) => { etapaHistorico = e.target.value; redesenhar("f-etapa"); });
}

// ---------- navegação ----------

const PAGINAS = { inicio: [paginaInicio, "Visão geral"], indicadores: [paginaIndicadores, "Indicadores"],
                  streaming: [paginaStreaming, "Streaming"], saude: [paginaSaude, "Saúde do pipeline"] };

async function mostrar(rolar = true) {
  const hash = location.hash;
  if (hash && !hash.startsWith("#/")) return;  // âncoras internas, como o "pular para o conteúdo"
  const nome = PAGINAS[hash.slice(2)] ? hash.slice(2) : "inicio";
  for (const a of document.querySelectorAll(".topo nav a")) {
    if (a.dataset.pagina === nome) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  const [funcao, titulo] = PAGINAS[nome];
  document.title = `${titulo} · Alfabetização no Brasil`;
  try {
    await funcao();
  } catch (erro) {
    main.innerHTML = aviso("erro", `Não foi possível montar esta página: ${esc(erro.message)}`, "error");
  }
  if (rolar) window.scrollTo(0, 0);
}

aplicarTema();
addEventListener("hashchange", () => mostrar());
carregar("resumo.json").then((r) => { document.getElementById("retrato").textContent = `Dados exportados do BigQuery em ${r.exportado_em}`; })
  .catch(() => {});
mostrar();
