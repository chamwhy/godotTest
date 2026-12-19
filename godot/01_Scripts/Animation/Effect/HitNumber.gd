## HitNumber.gd
## 맞은 개체 위로 잠깐 떠올랐다 사라지는 작은 피해 숫자.
## 들어간 공격은 빨간색, 막힌 공격(패링·벽·돌의 면역)은 같은 숫자를 회색으로 띄운다.
## 눈에 띄는 연출이 아니라 "얼마나 들어갔는지"만 알려주는 작은 글씨다.
##
## 맞은 개체가 아니라 그 부모(맵)에 붙인다 — 맞고 바로 사라지는 개체(부서진 항아리,
## 쓰러진 고블린)도 숫자는 끝까지 보여야 하고, 맞은 칸에 머물러야 하기 때문이다.
extends Label
class_name HitNumber

const FONT_SIZE := 90          # 타일 256px 기준 — 5칸 맵 폰 화면에서 글자 높이 약 20px
## 손글씨 폰트는 획이 가늘어 작게 띄우면 "1"이 실선처럼 보인다 — 굵게 만들어 쓴다
const EMBOLDEN := 1.2
const OUTLINE_SIZE := 14       # 흰 테두리: 흰 바닥에선 안 보이고 구멍·발판 위에서만 글자를 띄워 준다
const HIT_COLOR := Color("d8343a")
const BLOCKED_COLOR := Color("8f8f8f")
const OUTLINE_COLOR := Color(1, 1, 1, 0.92)

const START_OFFSET := Vector2(0, -70)   # 칸 가운데보다 조금 위에서 시작
const RISE := 70.0
const POP_DUR := 0.12
const DUR := 0.9
const FADE_DUR := 0.3
## 다른 모든 개체·이펙트 위에 그린다 (개체 z = y*10 + n 이라 맵 크기와 상관없이 충분히 크다)
const Z := 2000


const BASE_FONT := preload("res://fonts/JustMeAgainDownHere-Regular.ttf")
static var _font: FontVariation


static func spawn(parent: Node, world_pos: Vector2, value: int, blocked: bool) -> void:
	if parent == null or not is_instance_valid(parent):
		return
	if _font == null:
		_font = FontVariation.new()
		_font.base_font = BASE_FONT
		_font.variation_embolden = EMBOLDEN
	var n := HitNumber.new()
	n.text = str(value)
	n.mouse_filter = Control.MOUSE_FILTER_IGNORE
	n.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	n.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	n.add_theme_font_override("font", _font)
	n.add_theme_font_size_override("font_size", FONT_SIZE)
	n.add_theme_color_override("font_color", BLOCKED_COLOR if blocked else HIT_COLOR)
	n.add_theme_color_override("font_outline_color", OUTLINE_COLOR)
	n.add_theme_constant_override("outline_size", OUTLINE_SIZE)
	# 프로젝트 기본 필터가 nearest라, 카메라가 줄여 보여주는 글씨가 깨진다
	n.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	n.z_as_relative = false
	n.z_index = Z
	parent.add_child(n)
	n._play(world_pos + START_OFFSET)


func _play(center: Vector2) -> void:
	reset_size()
	pivot_offset = size * 0.5
	position = center - size * 0.5
	scale = Vector2(0.6, 0.6)

	var t := create_tween()
	t.set_parallel(true)
	t.tween_property(self, "scale", Vector2.ONE, POP_DUR) \
		.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(self, "position:y", position.y - RISE, DUR) \
		.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	t.tween_property(self, "modulate:a", 0.0, FADE_DUR).set_delay(DUR - FADE_DUR)
	t.set_parallel(false)
	t.tween_callback(queue_free)
