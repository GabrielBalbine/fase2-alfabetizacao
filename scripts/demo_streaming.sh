#!/usr/bin/env bash
# Demonstração do streaming: dry-run, confirmação, produção, consumo e resumo.
# Uso: scripts/demo_streaming.sh [quantidade]     (SIM=1 pula a confirmação)
set -euo pipefail
cd "$(dirname "$0")/.."
QUANTIDADE="${1:-60}"
ARGS=(--quantidade "$QUANTIDADE" --taxa-por-segundo 4 --taxa-invalidos 0.15 --taxa-duplicados 0.15)

echo "== Dry-run (nada é gravado)"
python src/streaming/produtor.py "${ARGS[@]}" --dry-run
if [ "${SIM:-0}" != "1" ]; then
  read -r -p "Gravar no BigQuery? [s/N] " RESPOSTA
  [ "$RESPOSTA" = "s" ] || { echo "Cancelado. Nada foi gravado."; exit 0; }
fi
echo "== Produtor e consumidor ao mesmo tempo, como num streaming"
python src/streaming/produtor.py "${ARGS[@]}" --intervalo-publicacao-s 3 &
PRODUTOR=$!
sleep 4
# Para quando passar 10 s sem mensagem nova; o TOTAL no fim é o resumo
python src/streaming/consumidor.py --tamanho-lote 30 --tempo-limite-s 10 --intervalo-s 2
wait "$PRODUTOR"
