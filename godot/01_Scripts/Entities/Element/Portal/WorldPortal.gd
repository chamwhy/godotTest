extends Portal
class_name WorldPortal

@export var number_sprite: Sprite2D
@export var number_textures: Array[Texture2D]

#region element 별 특성
#@export var is_block: bool = false  # 막힘 판정 여부
#@export var hitable: bool = true
var num := 1
var cleared := false
## 아직 안 열린 월드로 가는 포탈. 밟아도 안 들어가고 어둡게 보인다 (StageManager.is_world_unlocked)
var locked := false
#endregion


func apply_data(data: Dictionary) -> void:
	super.apply_data(data)
	num = data.get("num", to_stage)
	StageContext.register_worldPortal_position(
		to_world * StageContext.WORLD_ID_MULTIPLY + to_stage,
		cur_position
	)
	cleared = StageManager.is_cleared(to_world, to_stage)
	locked = to_stage == 0 and not StageManager.is_world_unlocked(to_world)
	update_sprite()


## 이 칸에 멈춰 있으면 띄울 안내 (HoldHint가 묻는다). 이미 깬 포탈만 길게 눌러 들어간다.
func hold_hint() -> String:
	return "hold to enter" if cleared else ""


func update_sprite() -> void:
	number_sprite.texture = number_textures[num]
	number_sprite.modulate.a = 0.45 if locked else 1.0
	if locked:
		animSprite2D.modulate = Color(0.42, 0.42, 0.42)
	elif cleared:
		animSprite2D.modulate = Color("a5b3a1ff")
	else:
		animSprite2D.modulate = Color("#8dc977")

func _connect_check_pos():
	GridManager.element_settled.connect(func (pos: Position, elm: Element, tick: int):
		if not cleared and not locked:
			_check_pos(pos, elm, tick)
	)
	GridManager.element_interacted.connect(func (pos: Position, elm: Element, tick: int):
		if cleared:
			_check_pos(pos, elm, tick)
	)

#region animation

func _anim_move_map(tween: Tween, data: Dictionary) -> void:
	# enter_stage는 StageDirector.load_stage가 울린다. 여기서 또 울리면 두 번 난다.
	tween.tween_interval(0.0)
	# 실제 동작이 아닌 액션적인 무빙만 보여주는 섹션. 말그대로 애니메이션

#endregion
