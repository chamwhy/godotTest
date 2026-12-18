extends Unit
class_name Player

func reset() -> void:
	PlayerRegistry.register_player(self)
	super.reset()


func apply_data(data: Dictionary):
	super.apply_data(data)
	# 연출이 없거나 끊긴 턴(애니메이션 도중 리셋 등)에도 턴이 끝나면 곡 상태를 다시 맞춘다
	if not ActionManager.turn_finished.is_connected(_sync_bgm):
		ActionManager.turn_finished.connect(_sync_bgm)

#region Emotion

enum PlayerEmotion {
	CALM,   # 평온 (기본 상태)
	ANGRY,  # 화남 (중간 단계: 불만이나 짜증이 섞인 상태)
	RAGE    # 격노 (최종 단계: 폭발하거나 통제 불능인 상태)
}

signal player_emotion_changed(emotion: PlayerEmotion)
var cur_emotion: PlayerEmotion = PlayerEmotion.CALM

func set_player_emotion(emotion: PlayerEmotion) -> void:
	if emotion != cur_emotion:
		cur_emotion = emotion
		player_emotion_changed.emit(cur_emotion)

## 최대 체력 3: 3 평온 / 2 화남 / 1 격노
func get_player_emotion(hp: int) -> PlayerEmotion:
	if 3 <= hp:
		return PlayerEmotion.CALM
	elif 2 == hp:
		return PlayerEmotion.ANGRY
	else:
		return PlayerEmotion.RAGE

func get_atk_power_by_emotion(emotion: PlayerEmotion) -> int:
	return 1 if emotion == PlayerEmotion.CALM else 2

func get_move_speed_by_emotion(emotion: PlayerEmotion) -> int:
	return 2 if emotion == PlayerEmotion.RAGE else 1

#endregion

signal player_hp_changed(int)

func _set_hp(v):
	super._set_hp(v)
	var em = get_player_emotion(v)
	set_player_emotion(em)
	atk_pow = get_atk_power_by_emotion(em)
	move_speed = get_move_speed_by_emotion(em)
	player_hp_changed.emit(_cur_hp)

func on_hit(atk_data: AtkData) -> bool:
	
	ActionManager.record_new(self, atk_data.tick, "on_damaged")
	show_hit_number(atk_data)
	return super.on_hit(atk_data)


#region animation

func _register_animations() -> void:
	super._register_animations()
	


func _set_look(vel: Position) -> void:
	if vel.x != 0:
		animSprite2D.flip_h = vel.x < 0


func _anim_move(tween: Tween, data: Dictionary) -> void:
	var from: Position = data.get("from", Position.ZERO())
	var to: Position = data.get("to", Position.ZERO())
	var vel = to.subtract(from)
	_set_look(vel)
	var spd = data.get("spd", 1)
	LogUtil.write("move!!!!!!!!!!!!")
	if spd > 1:
		AudioManager.play_sfx("move-2")
	else:
		AudioManager.play_sfx("move-1")
	_anim_move_base(tween, data, Tween.EASE_IN)


func _anim_move_reverse(tween: Tween, data: Dictionary) -> void:
	_anim_move_base(tween, data, Tween.EASE_OUT)
	animSprite2D.flip_h = not data.get("pre_look", look_right)

func _anim_attack(tween: Tween, data: Dictionary) -> void:
	_set_look(data["dir"])
	super._anim_attack(tween, data)

func _undo_anim_attack(tween: Tween, data: Dictionary) -> void:
	animSprite2D.flip_h = not data.get("pre_look", look_right)
	super._undo_anim_attack(tween, data)

func _anim_falling(tween: Tween, data: Dictionary) -> void:
	_sync_bgm()
	super._anim_falling(tween, data)

func _anim_undo_falling(tween: Tween, data: Dictionary) -> void:
	_sync_bgm()
	super._anim_undo_falling(tween, data)

func _anim_died(tween: Tween, data: Dictionary) -> void:
	_sync_bgm()
	super._anim_died(tween, data)

func _undo_anim_died(tween: Tween, data: Dictionary) -> void:
	_sync_bgm()
	super._undo_anim_died(tween, data)


## BGM은 "플레이어가 죽었거나 떨어졌으면 멈춤"을 그대로 따른다.
## 예전엔 연출마다 멈춤/재개를 따로 걸어서, 죽음과 낙하가 겹친 턴을 되돌리면
## 한쪽만 풀리거나(곡이 계속 멈춤) 아직 죽어 있는데 곡이 다시 나오는 틈이 있었다.
## 연출이 재생될 때는 논리 상태가 이미 확정돼 있으므로(정방향·되돌리기 모두) 상태를 본다.
func _sync_bgm() -> void:
	AudioManager.set_bgm_paused(is_dead or is_fallen)
#endregion
