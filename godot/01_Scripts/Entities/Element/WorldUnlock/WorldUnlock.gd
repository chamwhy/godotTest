extends Element
class_name WorldUnlock
## 다음 월드 열쇠. 월드 허브에 하나 둔다(그 월드 마지막 포탈 뒤 — 마지막 스테이지를 깨야 닿는다).
##
## ─── 규칙 ────────────────────────────────────────────────────
##   · 밟으면(그 칸에 멈추면) world 월드가 열리고, 메인 허브(0-0)로 가서
##     방금 열린 월드 포탈 위에 선다. 지나가기만 하면 발동하지 않는다(포탈과 같다).
##   · 이미 열려 있어도 밟으면 0-0으로 간다. 그림만 흐리게(깬 포탈처럼) 보인다.
##   · 막지 않고 맞지도 않는다.
##   · 열린 월드는 세이브에 남는다(StageManager). 되돌리기로 닫히지 않는다.
##   · 마지막 월드(3월드)에는 두지 않는다 — 열 다음 월드가 없다.
##   {"x": 6, "y": 2, "obj_type": "worldUnlock", "world": 2}
## ─────────────────────────────────────────────────────────────

var world := 0


func apply_data(data: Dictionary) -> void:
	super.apply_data(data)
	is_block = false
	hitable = false
	world = int(data.get("world", StageContext.world + 1))
	GridManager.element_settled.connect(_on_settled)
	queue_redraw()


func _on_settled(pos: Position, elm: Element, tick: int) -> void:
	if not in_map: return
	if not (elm is Player): return
	if not pos.equals(cur_position): return
	StageManager.unlock_world(world)
	# 0-0에서 방금 열린 월드 포탈 위에 세운다 (포탈 키 = world * 100 + 0)
	StageContext.request_map_change({
		"world": 0,
		"stage": 0,
		"out_of": true,
		"out_of_w": world,
		"out_of_s": 0,
	})
	ActionManager.record_presentation(self, tick, "unlock")


#region animation
func _register_animations() -> void:
	super._register_animations()
	_anim_handlers["unlock"] = _anim_unlock

func _anim_unlock(tween: Tween, _data: Dictionary) -> void:
	# enter_stage는 StageDirector.load_stage가 울린다
	tween.tween_interval(0.0)
#endregion


#region 임시 그림 (열쇠 — 그림이 생기면 AnimatedSprite2D에 넣고 이 부분을 지운다)
const DRAW_LINE := Color(0.1, 0.1, 0.1)
const DRAW_FILL := Color(0.98, 0.86, 0.45)
const DRAW_FILL_OPEN := Color(0.8, 0.8, 0.76)

func _draw() -> void:
	if animSprite2D != null and animSprite2D.sprite_frames != null:
		return
	var fill := DRAW_FILL_OPEN if StageManager.is_world_unlocked(world) else DRAW_FILL
	var w := 9.0
	# 손잡이(고리)
	draw_circle(Vector2(-38, 0), 34.0, fill)
	draw_arc(Vector2(-38, 0), 34.0, 0.0, TAU, 40, DRAW_LINE, w, true)
	draw_circle(Vector2(-38, 0), 11.0, DRAW_LINE)
	# 몸통과 이빨
	var body := PackedVector2Array([Vector2(-6, -11), Vector2(70, -11), Vector2(70, 11), Vector2(-6, 11)])
	draw_colored_polygon(body, fill)
	draw_polyline(PackedVector2Array([Vector2(-6, -11), Vector2(70, -11), Vector2(70, 11), Vector2(-6, 11)]), DRAW_LINE, w, true)
	draw_line(Vector2(48, 11), Vector2(48, 34), DRAW_LINE, w, true)
	draw_line(Vector2(66, 11), Vector2(66, 28), DRAW_LINE, w, true)
#endregion
