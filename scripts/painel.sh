#!/usr/bin/env bash
# Abre o painel local. Use "scripts/painel.sh --demonstracao" para rodar sem internet.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python -m streamlit run src/painel/app.py -- "$@"
