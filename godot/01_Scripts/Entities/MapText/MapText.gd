extends Entity
class_name MapText
## 맵 바닥에 박아 두는 글자 (예: 3-0의 "coming soon"). 규칙에는 끼지 않는 장식이다.
## Element가 아니라서 격자(GridManager)에 들어가지 않는다 — 막지도, 맞지도, 발판을 누르지도 않는다.
##   {"x": 3, "y": 2, "obj_type": "text", "text": "coming soon", "size": 140}
##   x, y : 글자 한가운데가 놓일 칸
##   size : 글자 크기(맵 기준 px, 기본 140). 화면에서는 맵 줌만큼 작아진다.

const DEFAULT_SIZE := 140
const COLOR := Color(0.16, 0.15, 0.15)

@onready var _label: Label = $Label


func apply_data(data: Dictionary) -> void:
	super.apply_data(data)
	z_index = ZIndexer.calc(cur_position.y, ZIndexer.ZID_ELEMENT)
	_label.text = str(data.get("text", ""))
	_label.add_theme_font_size_override("font_size", int(data.get("size", DEFAULT_SIZE)))
	_label.add_theme_color_override("font_color", COLOR)
	_label.reset_size()
	_label.position = -_label.size * 0.5   # 칸 한가운데에 글자 한가운데
