extends CanvasLayer
## 화면 위쪽 안내 문구. 게임에서 띄우는 표시 문구는 전부 이걸로 띄운다
## (되돌리기 안내, hold to enter / exit 등).
##
## ─── 규칙 ────────────────────────────────────────────────────
##   · 한 번에 하나만 보인다. 새로 부르면 그 문구로 바뀐다 — 가장 최근 호출이 이긴다.
##   · 나타날 때·사라질 때 모두 짧게 투명도로 녹아든다(디졸브). 문구가 바뀔 때는
##     잠깐 사라졌다가 새 문구로 나타난다.
##   · show_text가 돌려준 id로 지운다. 그 사이 다른 문구가 떴으면 지우지 않는다
##     (남의 문구를 지우지 않게).
##
##   var id := Notice.show_text("hold to enter")   # 지울 때까지 떠 있다
##   Notice.show_text("saved", 1.5)                # 1.5초 뒤 저절로 사라진다
##   Notice.hide_text(id)
##
## 패널 그림은 이 씬(04_Scenes/UI/notice.tscn)의 Panel(NinePatchRect) texture를 바꾸면 된다.
## 글자 길이에 맞춰 늘어나므로 patch_margin(모서리 크기)도 그림에 맞게 바꿀 것.
## ─────────────────────────────────────────────────────────────

const FADE_IN := 0.18
const FADE_OUT := 0.16
## 화면 위 끝(노치가 있으면 안전 영역 위 끝)에서 패널까지
const TOP_MARGIN := 14.0
## 글자 둘레 여백 (좌우, 위아래)
const PADDING := Vector2(52, 20)
const MIN_WIDTH := 300.0

@onready var _panel: Control = $Root/Panel
@onready var _label: Label = $Root/Panel/Label

var _cur_id := 0     ## 지금 떠 있는(또는 떠오르는) 문구. 0이면 없음
var _last_id := 0
var _tween: Tween
var _timer: Timer


func _ready() -> void:
	_panel.modulate.a = 0.0
	_panel.visible = false
	_timer = Timer.new()
	_timer.one_shot = true
	_timer.timeout.connect(func(): hide_text(_cur_id))
	add_child(_timer)
	get_viewport().size_changed.connect(_layout)


## 문구를 띄운다. duration > 0이면 그 시간 뒤 저절로 사라진다.
func show_text(text: String, duration: float = 0.0) -> int:
	_last_id += 1
	var id := _last_id
	var replacing := _cur_id != 0 and _panel.visible and _label.text != text
	_cur_id = id
	_kill_tween()
	_tween = create_tween()
	if replacing:
		_tween.tween_property(_panel, "modulate:a", 0.0, FADE_OUT * 0.6)
		_tween.tween_callback(_apply_text.bind(text))
	else:
		_apply_text(text)
	_tween.tween_property(_panel, "modulate:a", 1.0, FADE_IN) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	if duration > 0.0:
		_timer.start(duration + FADE_IN)
	else:
		_timer.stop()
	return id


## id의 문구가 아직 떠 있으면 지운다. id를 안 주면 무엇이 떠 있든 지운다.
func hide_text(id: int = 0) -> void:
	if _cur_id == 0:
		return
	if id != 0 and id != _cur_id:
		return
	_cur_id = 0
	_timer.stop()
	_kill_tween()
	_tween = create_tween()
	_tween.tween_property(_panel, "modulate:a", 0.0, FADE_OUT) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_tween.tween_callback(func(): _panel.visible = false)


func is_showing(id: int) -> bool:
	return id != 0 and id == _cur_id


func _apply_text(text: String) -> void:
	_label.text = text
	_panel.visible = true
	_layout()


## 글자 크기에 맞춰 패널을 늘리고 화면 위 가운데에 둔다
func _layout() -> void:
	var text_size := _label.get_combined_minimum_size()
	var size := Vector2(maxf(text_size.x + PADDING.x * 2.0, MIN_WIDTH), text_size.y + PADDING.y * 2.0)
	var view := get_viewport().get_visible_rect()
	var top := maxf(view.position.y, _safe_top()) + TOP_MARGIN
	_panel.size = size
	_panel.position = Vector2(view.position.x + (view.size.x - size.x) * 0.5, top)


## 노치·펀치홀이 가리는 위쪽 (뷰포트 좌표). MyCamera._safe_rect_in_viewport와 같은 방식.
func _safe_top() -> float:
	if not OS.has_feature("mobile"):
		return 0.0
	var safe := Rect2(DisplayServer.get_display_safe_area())
	if not safe.has_area():
		return 0.0
	return (get_viewport().get_screen_transform().affine_inverse() * safe).position.y


func _kill_tween() -> void:
	if _tween != null and _tween.is_valid():
		_tween.kill()
