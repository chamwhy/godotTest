# Tile.gd
# 움직이거나 규칙에 영향을 받지 않는 고정된 배경 요소 (선택 사항)
extends Entity
class_name Tile

const ShowRatio := 0.5

## tile_map 값. 0은 구멍(타일 없음).
const ID_FLOOR := 1
const ID_PLATE := 2   ## 발판 바닥 — 바닥의 속성이라 그 위에 가시·칠리 등 다른 개체를 같이 놓을 수 있다

@export var dust: Sprite2D
@export var dust_texture: Array[Texture2D]

@export var ul_animSprite: AnimatedSprite2D
@export var ur_animSprite: AnimatedSprite2D
@export var dl_animSprite: AnimatedSprite2D
@export var dr_animSprite: AnimatedSprite2D


@export var ul_frames: Array[SpriteFrames]
@export var ur_frames: Array[SpriteFrames]
@export var dl_frames: Array[SpriteFrames]
@export var dr_frames: Array[SpriteFrames]

var tile_id: int	# 해당 타일 id
var preset: TilePreset  # 해당 타일 프리셋
var surround: Array

func set_surround(tile_data: Array) -> void:
	surround = tile_data
	update_tile_sprites()
	set_random_dust()
	
func update_tile_sprites() -> void:
	# 배치 규칙.
	# 시계방향 기준으로 오름차순 순서. 
	# 세자리 이진배열로 진행.
	# 예) 좌상: 시계방향으로 유무 판단 = 왼쪽 -> 왼쪽상단 -> 상단 으로 판단.
	# 따라서 [상][좌상][좌] -> 010 이진 코드 -> 10진수로 변환으로 해서 순서 정하기
	
	# 좌상
	var ul_index = \
		surround[0][1] * 4 + \
		surround[0][0] * 2 + \
		surround[1][0]
	ul_animSprite.sprite_frames = ul_frames[ul_index]
	ul_animSprite.animation = "default"
	ul_animSprite.play()
	
	# 우상
	var ur_index = \
		surround[1][2] * 4 + \
		surround[0][2] * 2 + \
		surround[0][1]
	ur_animSprite.sprite_frames = ur_frames[ur_index]
	ur_animSprite.animation = "default"
	ur_animSprite.play()
	
	# 좌하
	var dl_index = \
		surround[1][0] * 4 + \
		surround[2][0] * 2 + \
		surround[2][1]
	dl_animSprite.sprite_frames = dl_frames[dl_index]
	dl_animSprite.animation = "default"
	dl_animSprite.play()
	
	# 우하
	var dr_index = \
		surround[2][1] * 4 + \
		surround[2][2] * 2 + \
		surround[1][2]
	dr_animSprite.sprite_frames = dr_frames[dr_index]
	dr_animSprite.animation = "default"
	dr_animSprite.play()
	
func set_random_dust() -> void:
	if randf() < ShowRatio:
		var random_texture: Texture2D = dust_texture[randi() % dust_texture.size()]
		dust.texture = random_texture

func apply_data(data: Dictionary):
	super.apply_data(data)
	z_index = ZIndexer.calc(cur_position.y, ZIndexer.ZID_TILE)
	tile_id = data.get("id", 1)	# tile id는 기본이 1, 0은 없음을 나타냄.
	GridManager.register_tile(cur_position, tile_id)
	# TODO: id에 따라 preset 가져오기 + preset에 따라 타일 리셋
	if tile_id == ID_PLATE:
		_setup_plate()


#region 발판 (바닥 속성)
## ─── 언제 눌리나 ────────────────────────────────────────────
##   그 칸 위에 "무게"가 있으면 눌린다. 무게 = 칸 위의 개체 중
##     · 가시(trap)가 아닌 것 — 가시는 바닥에 박힌 함정이라 발판과 같이 놓는 재료다
##     · 클리어 포탈(실타래)은 켜져 있을 때만
##     · 유닛(플레이어·돌·고블린)은 죽거나 떨어지지 않은 것
##   플레이어·돌·고블린·벽·항아리·기둥·고치·칠리·쿠키 모두 무게다.
##   판정은 무언가 그 칸에서 멈췄을 때(settled)와 나갔을 때(exited)만 한다.
##   그래서 격노가 2칸 이동으로 지나가기만 하면 안 눌린다.
## 스테이지의 모든 발판이 눌려야(그리고 고치가 다 깨져야) 클리어 포탈이 켜진다 (StageContext).
## ─────────────────────────────────────────────────────────────

## 발판 그림 — 칸 네 귀퉁이의 꺾쇠, 눌리면 안쪽에 옅은 초록이 깔린다.
## 위에 돌·미노타우로스가 올라가도 칸 가장자리는 보이므로 상태가 가려지지 않는다.
## 두 겹 모두 흰색으로 그린 SpriteFrames이고 색은 modulate로 입힌다(바닥처럼 3프레임으로 일렁인다).
## 그림을 바꾸려면 03_Resources/Tile/Plate/plate-corner_*.png, plate-fill_*.png 를 흰색으로 다시 그려 덮어쓴다.
@export var plate_corner_frames: SpriteFrames
@export var plate_fill_frames: SpriteFrames

const PLATE_CORNER_OFF := Color("a6a39a")                 ## 안 눌림 — 차분한 회색 꺾쇠
const PLATE_CORNER_ON := Color("5e9e4c")                  ## 눌림 — 쨍하지 않은 초록 꺾쇠
const PLATE_FILL_OFF := Color(0.77, 0.89, 0.71, 0.0)      ## 안 눌림 — 안쪽은 바닥 그대로
const PLATE_FILL_ON := Color(0.77, 0.89, 0.71, 0.6)       ## 눌림 — 안쪽에 옅은 초록
const PLATE_FADE := 0.25

var is_plate := false
var plate_pressed := false   ## 논리 상태 (눌림)
var _plate_pad: Node2D
var _plate_fill: AnimatedSprite2D
var _plate_corners: AnimatedSprite2D
var _plate_tween: Tween
var _plate_shown := false    ## 그림이 향하고 있는 상태


func _setup_plate() -> void:
	is_plate = true
	_plate_pad = Node2D.new()
	_plate_pad.name = "PlatePad"
	add_child(_plate_pad)
	_plate_fill = _add_plate_layer("Fill", plate_fill_frames)
	_plate_corners = _add_plate_layer("Corners", plate_corner_frames)
	_set_plate_look(false)
	StageContext.register_plate(self)
	GridManager.element_settled.connect(_on_plate_cell_event)
	GridManager.element_exited.connect(_on_plate_cell_event)


func _add_plate_layer(layer_name: String, frames: SpriteFrames) -> AnimatedSprite2D:
	var sprite := AnimatedSprite2D.new()
	sprite.name = layer_name
	sprite.sprite_frames = frames
	_plate_pad.add_child(sprite)
	if frames != null:
		sprite.play(&"default")
	return sprite


func _set_plate_look(on: bool) -> void:
	_plate_corners.modulate = PLATE_CORNER_ON if on else PLATE_CORNER_OFF
	_plate_fill.modulate = PLATE_FILL_ON if on else PLATE_FILL_OFF


## 지금 이 칸에 무게가 있는가. include_portal = 켜진 클리어 포탈도 무게로 칠지.
func plate_has_weight(include_portal: bool) -> bool:
	for elm in GridManager.get_elements(cur_position):
		if not is_instance_valid(elm) or not elm.in_map:
			continue
		if elm is Trap:
			continue
		if elm is ClearPortal:
			if include_portal and elm.active:
				return true
			continue
		if elm is Unit and (elm.is_dead or elm.is_fallen):
			continue
		return true
	return false


func _on_plate_cell_event(pos: Position, _elm: Element, tick: int) -> void:
	if pos.equals(cur_position):
		update_plate(tick)


## 무게를 다시 보고 바뀌었으면 연출을 기록하고 게이트를 갱신한다 (턴 안에서).
func update_plate(tick: int) -> void:
	var now := plate_has_weight(true)
	if now == plate_pressed:
		return
	plate_pressed = now
	if now:
		ActionManager.record_new(self, tick, "plate_on", {}, "plate_off", {})
	else:
		ActionManager.record_new(self, tick, "plate_off", {}, "plate_on", {})
	StageContext.refresh_gate(tick)


## 연출 없이 지금 상태로 맞춘다 (스폰 직후·되돌리기 직후). 게이트는 부르는 쪽이 맞춘다.
func sync_plate_logic() -> void:
	plate_pressed = plate_has_weight(true)


func sync_plate_visual() -> void:
	# 이미 맞는 쪽으로 번지는 중이면 그대로 둔다(되돌리기 끝에 툭 끊기지 않게)
	var fading := _plate_tween != null and _plate_tween.is_valid()
	if fading and _plate_shown == plate_pressed:
		return
	if fading:
		_plate_tween.kill()
	_plate_shown = plate_pressed
	_set_plate_look(plate_pressed)


func _register_animations() -> void:
	super._register_animations()
	_anim_handlers["plate_on"] = _anim_plate.bind(true)
	_anim_handlers["plate_off"] = _anim_plate.bind(false)


func _anim_plate(tween: Tween, _data: Dictionary, on: bool) -> void:
	if _plate_tween != null and _plate_tween.is_valid():
		_plate_tween.kill()
	_plate_shown = on
	# 꺾쇠 색과 안쪽 초록만 부드럽게 바꾼다. 턴 진행을 기다리게 하지 않도록 따로 돌린다.
	_plate_tween = create_tween().set_parallel(true)
	_plate_tween.tween_property(_plate_corners, "modulate", PLATE_CORNER_ON if on else PLATE_CORNER_OFF, PLATE_FADE) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_plate_tween.tween_property(_plate_fill, "modulate", PLATE_FILL_ON if on else PLATE_FILL_OFF, PLATE_FADE) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	tween.tween_interval(0.0)


#endregion
	
