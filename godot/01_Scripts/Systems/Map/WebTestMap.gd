# WebTestMap.gd
# ─── 역할 ────────────────────────────────────────────────────
# 웹 빌드 전용 "이 맵 플레이". 레벨 에디터(docs/editor.html)가 브라우저 localStorage에
# 넣어 둔 맵 JSON으로 게임을 연다. 주소에 ?test 가 붙어 있을 때만 켜진다 (play/?test).
#
#   · 켜지면 어떤 스테이지를 불러도 이 맵이 나온다 — 리셋·홈·클리어 모두 이 맵을 처음부터 다시 연다.
#   · 타이틀 화면을 건너뛴다 (GameStarter).
#   · 세이브 파일에 쓰지 않는다 (SaveManager) — 평소 진행도와 섞이지 않게. 읽기는 한다.
# 에디터·플레이 페이지는 같은 GitHub Pages 주소라 localStorage를 같이 쓴다.
# ─────────────────────────────────────────────────────────────
class_name WebTestMap
extends RefCounted

## 에디터와 맞춘 localStorage 키
const STORAGE_KEY := "mct.testMap"

static var active := false
static var raw: Dictionary = {}
static var _checked := false


## 테스트 모드인지 한 번만 알아보고 기억한다. 웹이 아니면 늘 false.
static func check() -> bool:
	if _checked:
		return active
	_checked = true
	if not OS.has_feature("web"):
		return false
	var wants = JavaScriptBridge.eval("new URLSearchParams(location.search).has('test')", true)
	if not wants:
		return false
	var text = JavaScriptBridge.eval(
		"(function(){try{return localStorage.getItem('%s')||''}catch(e){return ''}})()" % STORAGE_KEY, true)
	if typeof(text) != TYPE_STRING or text == "":
		push_warning("[WebTestMap] ?test 인데 에디터 맵이 없다 — 평소처럼 시작한다")
		return false
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY or not parsed.has("tile_map"):
		push_warning("[WebTestMap] 에디터 맵 JSON을 못 읽었다 — 평소처럼 시작한다")
		return false
	raw = parsed
	active = true
	LogUtil.write("[WebTestMap] 에디터 맵으로 시작: ", raw.get("map_name", ""))
	return true
