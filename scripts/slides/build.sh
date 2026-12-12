#!/usr/bin/env bash
# Rebuild reports/presentation.pptx, and the PDF when an exporter is available,
# from pipeline_output/. Run the notebook and scripts/make_results.py first:
# the slides use the figures that make_results.py copies to reports/figures/.
#
# usage: bash scripts/slides/build.sh   (from the repository root, venv active)
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
pptx="$repo/reports/presentation.pptx"
pdf="$repo/reports/presentation.pdf"

[ -d "$here/node_modules/pptxgenjs" ] || npm --prefix "$here" ci --silent

python "$here/deck_data.py" --repo "$repo"
node "$here/build_deck.js" "$repo/pipeline_output/deck_data.json" "$repo/reports/figures" "$pptx"
# pptxgenjs also writes folder entries into the zip; PowerPoint does not, and
# removing them keeps the file in the form PowerPoint itself would save.
zip -dq "$pptx" '*/' || true

if command -v soffice >/dev/null 2>&1; then
  soffice --headless --convert-to pdf --outdir "$repo/reports" "$pptx" >/dev/null
elif [ "$(uname)" = Darwin ] && [ -d "/Applications/Microsoft PowerPoint.app" ]; then
  rm -f "$pdf"
  osascript <<OSA
tell application "Microsoft PowerPoint"
  open POSIX file "$pptx"
  delay 3
  save active presentation in POSIX file "$pdf" as save as PDF
  delay 2
  close active presentation saving no
end tell
OSA
else
  echo "No PDF exporter found (LibreOffice or Microsoft PowerPoint); $pdf not updated." >&2
fi
echo "wrote $pptx"
