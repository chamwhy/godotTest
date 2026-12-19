extends Control
class_name HudButtons
## 위쪽 버튼 줄(되돌리기·메뉴)을 화면 끝과 노치·펀치홀에서 띄워 둔다 (HudLayout).
## 화면 크기가 바뀌거나 안드로이드 창 인셋이 늦게 들어오면 다시 맞춘다.

var _sig: Array = []


func _ready() -> void:
	_layout()


func _process(_delta: float) -> void:
	# 안드로이드 인셋은 첫 프레임 뒤에 들어오기도 해서 size_changed만으로는 모자란다
	var vp := get_viewport()
	var sig := [vp.get_visible_rect(), vp.get_screen_transform(),
		DisplayServer.get_display_safe_area() if OS.has_feature("mobile") else Rect2i()]
	if sig != _sig:
		_layout()


func _layout() -> void:
	var vp := get_viewport()
	_sig = [vp.get_visible_rect(), vp.get_screen_transform(),
		DisplayServer.get_display_safe_area() if OS.has_feature("mobile") else Rect2i()]
	var m := HudLayout.margins(vp)
	offset_top = m["top"]
	offset_bottom = m["top"]
	offset_left = m["left"]
	offset_right = -m["right"]
