extends Element
class_name HubExit
## 월드 허브의 출구. 위에 서서 길게 누르면(상호작용) 가장 위 메인 허브(0-0)로 나간다.
##
## ─── 규칙 ────────────────────────────────────────────────────
##   · 밟기만 해서는 아무 일도 없다. 허브를 돌아다니다 실수로 나가지 않게,
##     이미 깬 스테이지 포탈처럼 "멈춰서 길게 누르기"로만 나간다.
##   · 막지 않고(is_block = false), 맞지도 않는다(hitable = false). 바닥 장식처럼 지나다닐 수 있다.
##   · 나가면 0-0에서 이 월드의 포탈 위에 선다. 그 포탈은 밟아서 들어가는 포탈이지만
##     스폰은 '멈춤'이 아니라서 바로 다시 들어가지 않는다.
##   · 허브의 시작 칸에 둔다. 0-0에서 들어온 자리가 곧 나가는 자리다.
## 월드 포탈(WorldPortal)과는 하는 일이 달라 따로 둔다. 그림도 임시(코드로 그린 표식)다.
## ─────────────────────────────────────────────────────────────

const HOLD_HINT := "hold to exit"


func apply_data(data: Dictionary) -> void:
	super.apply_data(data)
	is_block = false
	hitable = false
	GridManager.element_interacted.connect(_on_interacted)
	queue_redraw()


## 이 칸에 멈춰 있으면 띄울 안내 (HoldHint가 묻는다)
func hold_hint() -> String:
	return HOLD_HINT


func _on_interacted(pos: Position, elm: Element, tick: int) -> void:
	if not in_map: return
	if not (elm is Player): return
	if not pos.equals(cur_position): return
	StageContext.request_map_change({
		"world": 0,
		"stage": 0,
		"out_of": true,
		"out_of_w": StageContext.world,
		"out_of_s": 0,
	})
	ActionManager.record_presentation(self, tick, "exit_hub")


#region animation
func _register_animations() -> void:
	super._register_animations()
	_anim_handlers["exit_hub"] = _anim_exit_hub

func _anim_exit_hub(tween: Tween, _data: Dictionary) -> void:
	# enter_stage는 StageDirector.load_stage가 울린다
	tween.tween_interval(0.0)
#endregion


#region 임시 그림 (그림이 생기면 AnimatedSprite2D에 넣고 이 부분을 지운다)
const DRAW_RADIUS := 78.0
const DRAW_FILL := Color(0.96, 0.95, 0.92, 0.95)
const DRAW_LINE := Color(0.1, 0.1, 0.1)

func _draw() -> void:
	if animSprite2D != null and animSprite2D.sprite_frames != null:
		return
	draw_circle(Vector2.ZERO, DRAW_RADIUS, DRAW_FILL)
	draw_arc(Vector2.ZERO, DRAW_RADIUS, 0.0, TAU, 48, DRAW_LINE, 8.0, true)
	# 위로 나가는 화살표
	var w := 10.0
	draw_line(Vector2(0, 40), Vector2(0, -36), DRAW_LINE, w, true)
	draw_line(Vector2(-28, -8), Vector2(0, -38), DRAW_LINE, w, true)
	draw_line(Vector2(28, -8), Vector2(0, -38), DRAW_LINE, w, true)
#endregion
