extends Unit
class_name Stone
## 돌. 맞은 힘만큼 굴러가고(이동력 = 공격력 = 맞은 힘), 굴러간 칸수만큼 힘이 준다.
## 플레이어와 똑같은 이동·공격 규칙으로 움직인다. 체력이 없어 부서지지 않고, 구멍에 멈추면 떨어진다.

#region element 별 특성
#@export var is_block: bool = false  # 막힘 판정 여부
#@export var hitable: bool = true

#@export var move_speed := 1
#@export var atk_pow := 1
#@export var max_hp: int = 1

#endregion

func _set_hp(v):
	# hp가 바뀌지 않음.
	pass

func apply_data(data: Dictionary) -> void:
	super.apply_data(data)
	is_block = true
	hitable = true
	# TODO: 상태에 따른 이미지 업데이트


func on_hit(atk_data: AtkData) -> bool:
	var dir: Position = cur_position.subtract(atk_data.from).normalized()
	# 방향이 없는 "맞음"은 가시·칠리가 자기 칸에 들어온 돌에게 주는 것이다(from = 돌이 선 칸).
	# 돌은 그 힘으로 움직이지 않고, 힘(move_speed·atk_pow)도 바꾸지 않는다.
	# 예전엔 값을 먼저 덮어써서, 굴러가는 도중에 가시를 밟으면 Unit.action2가 이동 뒤에 읽는
	# atk_pow가 민 힘 대신 가시 개수가 됐다 — 힘 1로 민 돌이 가시 3 위에 멈추면 앞 칸을 힘 2로 쳤다.
	if dir.is_zero() or not dir.is_straight():
		show_hit_number(atk_data, true)
		return true
	show_hit_number(atk_data)   # 굴러가기 전 칸에 띄운다 (action_dir이 cur_position을 옮긴다)
	move_speed = atk_data.dmg
	atk_pow = atk_data.dmg
	action_dir(dir, atk_data.tick)
	return true
