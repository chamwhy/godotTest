# HoldHint.gd
## 길게 눌러야 들어가는 칸에 멈춰 서 있으면 안내를 띄운다.
##   · 이미 깬 스테이지 포탈  → "hold to enter"
##   · 월드 허브 출구          → "hold to exit"
## 어떤 칸이 안내를 갖는지는 그 칸의 개체가 hold_hint()로 알려준다.
##
## ─── 언제 띄우나 ────────────────────────────────────────────
## 밟으면 바로 들어가는 포탈에 익숙한 사람은, 멈췄는데 아무 일도 없으면
## 1초 안쪽에서 "왜 안 되지?"를 느낀다. 그 전에 답이 보여야 한다.
## 이동 연출이 끝난 뒤 SHOW_DELAY만큼 서 있으면 띄운다 — 지나가는 걸음마다
## 깜빡이지 않을 만큼은 기다리되, 의문이 생기기 전에 보이게.
## 다시 움직이거나(턴 시작) 칸을 떠나면 바로 거둔다.
## ─────────────────────────────────────────────────────────────
extends Node

const SHOW_DELAY := 0.5

var _timer: Timer
var _pending := ""
var _notice_id := 0


func _ready() -> void:
	_timer = Timer.new()
	_timer.one_shot = true
	_timer.wait_time = SHOW_DELAY
	_timer.timeout.connect(_show)
	add_child(_timer)

	ActionManager.turn_started.connect(_hide)
	ActionManager.turn_finished.connect(_refresh)
	StageDirector.stage_loaded.connect(_refresh)
	GameManager.state_changed.connect(func(_s): _refresh())


func _refresh() -> void:
	var text := _hint_here()
	if text == "":
		_hide()
		return
	if Notice.is_showing(_notice_id) and _pending == text:
		return   # 이미 같은 안내가 떠 있다
	_hide()
	_pending = text
	_timer.start()


## 플레이어가 선 칸의 안내. 없으면 빈 문자열.
func _hint_here() -> String:
	if GameManager.cur_state != GameManager.GameState.PLAYING:
		return ""
	var player: Player = PlayerRegistry.get_player()
	if player == null or not is_instance_valid(player):
		return ""
	if player.is_dead or player.is_fallen or not player.in_map:
		return ""
	for elm in GridManager.get_elements(player.cur_position):
		if elm == player or not elm.in_map or not elm.has_method("hold_hint"):
			continue
		var text: String = elm.hold_hint()
		if text != "":
			return text
	return ""


func _show() -> void:
	# 기다리는 사이 상황이 바뀌었을 수 있다
	if _hint_here() != _pending:
		return
	_notice_id = Notice.show_text(_pending)


func _hide() -> void:
	_timer.stop()
	if _notice_id != 0:
		Notice.hide_text(_notice_id)
		_notice_id = 0
