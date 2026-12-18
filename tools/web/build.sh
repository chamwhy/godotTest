#!/usr/bin/env bash
# 웹 빌드 — Godot 웹 내보내기 + 안드로이드 APK + GitHub Pages에 올릴 사이트(_site/) 조립.
#
#   bash tools/web/build.sh                          → _site/ = docs/ 전체 + play/(게임) + download/(APK)
#   GODOT=/경로/Godot_v4.7-stable_linux.x86_64 bash tools/web/build.sh   → 이미 받은 Godot를 쓴다
#   APK=0 bash tools/web/build.sh                    → APK는 건너뛴다 (안드로이드 SDK가 없는 컴퓨터)
#
# APK에 필요한 것: 안드로이드 SDK(build-tools의 apksigner, ANDROID_HOME 또는 Godot 편집기 설정), 자바(keytool).
# 서명 키: ANDROID_KEYSTORE(경로)·ANDROID_KEYSTORE_PASSWORD·ANDROID_KEY_ALIAS 를 주면 그걸 쓰고,
#          없으면 $CACHE/android-key/test.keystore 를 처음 한 번 만들어 계속 쓴다 (같은 키여야 폰에서 업데이트로 깔린다).
# 버전 코드: APK_VERSION_CODE (CI는 실행 번호). 숫자가 커야 폰에서 업데이트로 깔린다.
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
APK="${APK:-1}"
APK_NAME="minotaur-can-think.apk"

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

# 2) 내보내기 템플릿 — 1.3GB 묶음에서 웹용(10MB)과 안드로이드용(105MB)만 골라 받는다
NEED=()
[ -f "$TEMPLATES/web_nothreads_release.zip" ] || NEED+=(web_nothreads_release.zip web_nothreads_debug.zip)
if [ "$APK" = 1 ] && [ ! -f "$TEMPLATES/android_release.apk" ]; then NEED+=(android_release.apk); fi
if [ ${#NEED[@]} -gt 0 ]; then
  echo "· 내보내기 템플릿 받는 중: ${NEED[*]}"
  python3 "$ROOT/tools/web/fetch_templates.py" \
    "$RELEASE/Godot_v${GODOT_VERSION}_export_templates.tpz" "$TEMPLATES" "${NEED[@]}"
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

# 5) 안드로이드 APK (테스트 배포용) → download/ — 사이트 머리글의 "APK" 버튼이 이걸 받는다
if [ "$APK" = 1 ]; then
  KEY="${ANDROID_KEYSTORE:-$CACHE/android-key/test.keystore}"
  KEY_PASS="${ANDROID_KEYSTORE_PASSWORD:-minotaur-test}"
  KEY_ALIAS="${ANDROID_KEY_ALIAS:-mct}"
  if [ ! -s "$KEY" ]; then
    echo "· 테스트용 서명 키 만드는 중 (처음 한 번만 — 이 키가 바뀌면 폰에서 지우고 다시 깔아야 한다)"
    mkdir -p "$(dirname "$KEY")"
    keytool -genkeypair -keystore "$KEY" -storepass "$KEY_PASS" -alias "$KEY_ALIAS" -keypass "$KEY_PASS" \
      -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Minotaur Can Think Test" >/dev/null 2>&1
  fi
  # 버전: 코드는 CI 실행 번호(커져야 업데이트로 깔린다), 이름은 project.godot 의 config/version + 빌드 번호
  CODE="${APK_VERSION_CODE:-1}"
  VNAME="$(sed -n 's/^config\/version="\(.*\)"/\1/p' "$ROOT/godot/project.godot")"
  [ "$CODE" = 1 ] || VNAME="$VNAME-b$CODE"
  # 내보내기 설정은 이번 빌드 동안만 바꾸고 되돌린다 (저장소에는 version/code=1 그대로)
  cp "$ROOT/godot/export_presets.cfg" "$CACHE/export_presets.cfg.bak"
  trap 'cp "$CACHE/export_presets.cfg.bak" "$ROOT/godot/export_presets.cfg"' EXIT
  sed -i "s/^version\/code=.*/version\/code=$CODE/; s/^version\/name=.*/version\/name=\"$VNAME\"/" "$ROOT/godot/export_presets.cfg"
  mkdir -p "$OUT/download"
  echo "· APK 내보내기 ($VNAME, 코드 $CODE)"
  GODOT_ANDROID_KEYSTORE_RELEASE_PATH="$KEY" GODOT_ANDROID_KEYSTORE_RELEASE_USER="$KEY_ALIAS" \
  GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD="$KEY_PASS" \
    "$GODOT" --headless --path "$ROOT/godot" --export-release "Android" "$OUT/download/$APK_NAME" \
    >"$CACHE/export-android.log" 2>&1 || { tail -40 "$CACHE/export-android.log"; exit 1; }
  cp "$CACHE/export_presets.cfg.bak" "$ROOT/godot/export_presets.cfg"
  trap - EXIT
  [ -s "$OUT/download/$APK_NAME" ] || { echo "APK가 만들어지지 않았다"; tail -40 "$CACHE/export-android.log"; exit 1; }
  rm -f "$OUT/download/$APK_NAME.idsig"   # 증분 설치용 v4 서명 — 폰 설치에는 필요 없다
  # 머리글 버튼이 읽는 정보 (버전·크기·빌드 시각). cert = 서명 인증서 SHA-256 앞 16자리 — 바뀌면 지우고 다시 깔아야 한다
  CERT="$(keytool -list -v -keystore "$KEY" -storepass "$KEY_PASS" -alias "$KEY_ALIAS" 2>/dev/null \
          | sed -n 's/^[[:space:]]*SHA256: //p' | tr -d ':' | cut -c1-16)"
  python3 - "$OUT/download" "$APK_NAME" "$VNAME" "$CODE" "${GITHUB_SHA:-$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo local)}" "$CERT" <<'PY'
import json, os, sys, datetime
d, name, vname, code, sha, cert = sys.argv[1:]
info = {"file": name, "version": vname, "code": int(code), "bytes": os.path.getsize(os.path.join(d, name)),
        "built": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "commit": sha[:7], "cert": cert}
json.dump(info, open(os.path.join(d, "apk.json"), "w"), ensure_ascii=False)
print("  ", info)
PY
fi

echo "· 완료: $OUT"
du -sh "$OUT/play"/index.wasm "$OUT/play"/index.pck
[ "$APK" = 1 ] && du -sh "$OUT/download/$APK_NAME"
exit 0
