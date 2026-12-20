# Guia do painel para o grupo

Este guia é para quem vai revisar o projeto, gravar o vídeo ou mexer nos dados. Ele explica onde o painel está, o que cada página mostra e como atualizar os números sem estourar a cota do BigQuery.

## 1. Abrir o painel, sem instalar nada

Abra https://fase2-alfabetizacao.vercel.app no navegador.

Essa é a versão pública: um site estático com as mesmas quatro páginas do painel. Ela mostra o retrato exportado do BigQuery: os números ficam congelados na data que aparece no rodapé. Ela não grava nada: os botões do streaming só existem na versão local. O botão no canto superior direito troca o tema (sistema, claro ou escuro).

## 2. O que cada página mostra

Troque de página pelo menu do topo. O site abre na Visão geral. Para mudar entre tema claro e escuro, use o botão no canto superior direito (no painel local, o menu ⋮).

**Visão geral**
- Mostra os números principais: Brasil contra a meta, UFs na meta, municípios na meta e eventos processados pelo streaming. O ícone "?" de cada número explica o recorte.
- O mapa mostra a taxa de alfabetização por UF: quanto mais escuro, maior a taxa. Passe o mouse para ver o valor e a situação diante da meta.
- O diagrama mostra o caminho do dado, da fonte até o painel.

**Streaming ao vivo**
- Os quatro números do topo são as mensagens recebidas, válidas, inválidas (mandadas para a quarentena) e duplicadas (descartadas pelo `event_id`).
- Abaixo deles vêm a latência p50, p95 e máxima do último micro-lote, e o tempo até o evento chegar ao Gold.
- O gráfico mostra a latência de cada micro-lote.
- As tabelas listam os últimos eventos que chegaram ao Gold e a quarentena, com o motivo de cada rejeição.

**Saúde do pipeline**
- Mostra a última execução de cada etapa (bronze, silver, qualidade, gold, streaming) e o histórico.
- Quando uma etapa falhou, o erro aparece em vermelho. A falha controlada do streaming de 20/12 aparece ali.

**Indicadores (Gold)**
- Use os filtros do topo: origem, ano, rede, UF e município.
- As abas "Ranking por UF" e "Mapa" mostram a taxa de alfabetização por UF de dois jeitos.
- O gráfico de meta vs resultado mostra a barra do resultado com um traço preto na meta. Verde atingiu e vermelho não atingiu; a ordem vai de quem mais passou da meta para quem ficou mais longe. Os contadores separam os territórios em "atingiu", "não atingiu", "sem meta" e "sem resultado".
- Escolha uma UF para ver a evolução temporal.
- Origem `oficial` mostra só dados do INEP. `simulado` mostra só os eventos do streaming. `ambos` mistura os dois e mostra um aviso amarelo, porque dado simulado não é resultado oficial. Azul é sempre oficial e laranja é sempre simulado.

## 3. Roteiro curto para o vídeo

1. **Visão geral:** os quatro números (Brasil com 59,19%, abaixo da meta de 59,9%), o mapa e o diagrama do pipeline.
2. **Indicadores:** origem `oficial`, ano 2024, rede "Pública (estadual e municipal)". Mostre o ranking, a aba do mapa e o meta vs resultado (11 UFs atingiram, 13 não atingiram, 1 sem meta).
3. **Indicadores:** troque para `ambos` e a UF para SP. Mostre o aviso e a cor laranja do simulado.
4. **Streaming ao vivo:** recebidos, válidos, inválidos e duplicados, e depois a quarentena com os motivos.
5. **Saúde do pipeline:** a falha controlada e o alerta que chegou no celular (`evidencias/alerta/ntfy-falha-controlada.png`).
6. Para mostrar o streaming rodando de verdade, use a versão local com BigQuery (seção 4).

## 4. Rodar no seu computador

Preparação, uma vez só:

```bash
git clone https://github.com/gerferson-andre/fase2-alfabetizacao
cd fase2-alfabetizacao
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

**Sem internet nem credencial:** rode `streamlit run src/painel/app.py -- --demonstracao`. Mostra os mesmos números da versão pública.

**Com o BigQuery, com os botões ligados:**
1. Copie o `.env.example` para `.env` e preencha `GCP_PROJECT_ID`.
2. Rode `gcloud auth application-default login`.
3. Rode `streamlit run src/painel/app.py` e desligue o "Modo demonstração" na barra lateral.

Na página Streaming, "Gerar eventos" e "Consumir micro-lote" funcionam em dois passos. O primeiro clique roda o dry-run e mostra o que seria gravado; só o botão "Confirmar e gravar" grava. O painel atualiza sozinho a cada 10 segundos.

Para a demonstração completa pelo terminal, com produtor e consumidor rodando ao mesmo tempo, use `bash scripts/demo_streaming.sh`.

## 5. Atualizar os dados depois de mudar a Silver

Siga esta ordem. Antes de cada comando que grava, rode o `--dry-run`, confira os bytes estimados e só então rode sem ele:

```bash
python src/silver/silver.py --dry-run     # depois: python src/silver/silver.py (dono da Silver)
python src/gold/gold.py --dry-run         # depois: python src/gold/gold.py
python src/monitoramento/saude.py         # tudo deve sair OK
python src/painel/exportar_retrato.py     # novo retrato em dados/retrato/
python src/painel/exportar_site.py        # dados do site público em site/dados/ (não acessa a rede)
```

Depois, faça o commit de `dados/retrato/` e `site/dados/` e abra um PR. Quando o PR entrar no `main`, a versão pública mostra os números novos em cerca de um minuto.

**Como a versão pública se atualiza:** a Vercel está ligada ao fork `GabrielBalbine/fase2-alfabetizacao`. A cada push no `main` deste repositório, o workflow `.github/workflows/avisar-fork.yml` avisa o fork, que sincroniza na hora, e a Vercel publica. O aviso usa o segredo `TOKEN_FORK_VERCEL` (Settings > Secrets and variables > Actions), um token fine-grained do Gabriel com acesso só ao fork e permissão *Contents: Read and write*. Sem o segredo, o fork ainda sincroniza por um agendamento a cada 15 minutos, que o GitHub às vezes atrasa.

**Cuidado com o espaço:** o sandbox tem 10 GiB para a vida toda do projeto, e apagar tabela não devolve espaço. O total está perto de 7,3 GiB. Uma execução completa da Silver ainda cabe; duas, provavelmente não. Não rode a Silver "só para testar": use o `--dry-run`.

## 6. Receber o alerta de falha no celular

1. Instale o app **ntfy** (Android ou iOS).
2. Peça a quem configurou o `.env` o nome do tópico, por mensagem privada. O nome não vai para o repositório, porque qualquer pessoa que o saiba lê os alertas.
3. No app, assine o tópico.

Para testar: `python src/streaming/consumidor.py --simular-falha`. O comando termina com erro, como deve, e o alerta chega em segundos.
