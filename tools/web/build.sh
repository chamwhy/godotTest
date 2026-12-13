#!/usr/bin/env bash
# 웹 빌드 — Godot 웹 내보내기 + GitHub Pages에 올릴 사이트(_site/) 조립.
#
#   bash tools/web/build.sh                          → _site/ = docs/ 전체 + play/(게임)
#   GODOT=/경로/Godot_v4.7-stable_linux.x86_64 bash tools/web/build.sh   → 이미 받은 Godot를 쓴다
#
# GitHub Actions(.github/workflows/pages.yml)가 푸시마다 이걸 돌리고, main일 때만 Pages에 올린다.
# Godot와 웹 템플릿은 .web-cache/ 와 Godot 템플릿 폴더에 받아 두고 다음부터 다시 쓴다.
# _site/ 와 .web-cache/ 는 저장소에 올리지 않는다(.gitignore).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GODOT_VERSION="4.7-stable"
RELEASE="https://github.com/godotengine/godot-builds/releases/download/${GODOT_VERSION}"
CACHE="${CACHE:-$ROOT/.web-cache}"
OUT="${OUT:-$ROOT/_site}"
TEMPLATES="${XDG_DATA_HOME:-$HOME/.local/share}/godot/export_templates/${GODOT_VERSION/-/.}"

mkdir -p "$CACHE"

# 1) Godot 실행 파일 (리눅스, 에디터 겸용)
if [ -z "${GODOT:-}" ]; then
  GODOT="$CACHE/Godot_v${GODOT_VERSION}_linux.x86_64"
  if [ ! -x "$GODOT" ]; then
    echo "· Godot ${GODOT_VERSION} 받는 중"
    curl -fsSL --retry 3 -o "$CACHE/godot.zip" "$RELEASE/Godot_v${GODOT_VERSION}_linux.x86_64.zip"
    unzip -o -q "$CACHE/godot.zip" -d "$CACHE"
    rm -f "$CACHE/godot.zip"
    chmod +x "$GODOT"
  fi
fi

# 2) 웹 내보내기 템플릿 — 1.3GB 묶음에서 웹용 10MB만 골라 받는다
if [ ! -f "$TEMPLATES/web_nothreads_release.zip" ]; then
  echo "· 웹 내보내기 템플릿 받는 중"
  python3 "$ROOT/tools/web/fetch_web_template.py" \
    "$RELEASE/Godot_v${GODOT_VERSION}_export_templates.tpz" "$TEMPLATES"
fi

# 3) 임포트(.godot/ 캐시 만들기) → 웹 내보내기 (export_presets.cfg 의 "Web")
echo "· 임포트"
"$GODOT" --headless --editor --quit --path "$ROOT/godot" >"$CACHE/import.log" 2>&1 || true
rm -rf "$OUT"
mkdir -p "$OUT/play"
echo "· 내보내기"
"$GODOT" --headless --path "$ROOT/godot" --export-release "Web" "$OUT/play/index.html" \
  >"$CACHE/export.log" 2>&1 || { tail -40 "$CACHE/export.log"; exit 1; }
for f in index.html index.js index.wasm index.pck; do
  [ -s "$OUT/play/$f" ] || { echo "내보내기 결과에 $f 가 없다"; tail -40 "$CACHE/export.log"; exit 1; }
done

# 4) 사이트 조립 — 레벨 시트·에디터(docs/) + 게임 페이지 곁 파일
cp -R "$ROOT/docs/." "$OUT/"
cp "$ROOT/godot/web/icon-180.png" "$ROOT/godot/web/icon-192.png" "$ROOT/godot/web/icon-512.png" \
   "$ROOT/godot/web/icon-maskable-512.png" "$OUT/play/"
# 웹앱(PWA): Godot가 만든 index.manifest.json(셸의 $GODOT_HEAD_INCLUDE가 링크함)을 우리 것으로 덮는다.
# 이름·짧은 이름·아이콘·범위(사이트 전체)를 우리가 정하려고. 오프라인 캐시는 Godot의 index.service.worker.js가 맡는다.
cp "$ROOT/godot/web/manifest.webmanifest" "$OUT/play/index.manifest.json"
[ -s "$OUT/play/index.service.worker.js" ] || { echo "PWA 서비스 워커가 없다 — export_presets.cfg 의 progressive_web_app/enabled 확인"; exit 1; }
cp "$ROOT/godot/03_Resources/UI/Logo/ui-logo_1.png" "$OUT/play/logo.png"

echo "· 완료: $OUT"
du -sh "$OUT/play"/index.wasm "$OUT/play"/index.pck
