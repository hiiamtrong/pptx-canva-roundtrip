#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -f dist/pptx-canva-roundtrip.zip
find skills/pptx-canva-roundtrip -name '__pycache__' -type d -prune -exec rm -rf {} +
(cd skills && zip -qr "$OLDPWD/dist/pptx-canva-roundtrip.zip" pptx-canva-roundtrip -x '*.pyc' -x '*__pycache__*')
unzip -l dist/pptx-canva-roundtrip.zip
