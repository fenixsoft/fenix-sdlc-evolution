#!/usr/bin/env bash
# Compile one or all papers. Prefers a host latexmk; falls back to the texlive/texlive container.
# Usage: ./build.sh [t7-arxiv|t1-fse2027-industry|t2-ase2027|all]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ZH=0; if [ "${1:-}" = "zh" ]; then ZH=1; shift; fi
TARGETS=("$@"); [ ${#TARGETS[@]} -eq 0 ] && TARGETS=(t7-arxiv t1-fse2027-industry t2-ase2027)
[ "${TARGETS[0]}" = "all" ] && TARGETS=(t7-arxiv t1-fse2027-industry t2-ase2027)

build_host()   { if [ "$ZH" = 1 ]; then (cd "$HERE/$1/zh" && latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex)
                 else (cd "$HERE/$1" && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex); fi; }
build_docker() { docker run --rm -v "$HERE:/work" -w "/work/$1" texlive/texlive:latest \
                   latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex; }

if command -v latexmk >/dev/null 2>&1; then MODE=host; else MODE=docker; fi
echo "mode: $MODE${ZH:+ (zh: xelatex + xeCJK)}"
for t in "${TARGETS[@]}"; do
  echo "=== building $t ==="
  if "build_$MODE" "$t" >/tmp/build-$t.log 2>&1; then
    out="$HERE/$t/main.pdf"; [ "$ZH" = 1 ] && out="$HERE/$t/zh/main.pdf"
    pages=""; command -v pdfinfo >/dev/null 2>&1 && pages=$(pdfinfo "$out" 2>/dev/null | awk '/^Pages/{print $2}'); echo "OK   ${out#$HERE/}${pages:+ ($pages pages)}"
  else
    echo "FAIL $t — last errors:"; grep -n -E "^!|Error|Undefined|not found" /tmp/build-$t.log | head -15; exit 1
  fi
done
