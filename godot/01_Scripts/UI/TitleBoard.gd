extends Node2D
class_name TitleBoard
## 타이틀 화면 가운데의 장식용 미니 보드 (메인화면 A안).
## 실제 바닥 타일(tile.tscn — 이웃에 따라 테두리가 바뀌는 그 타일)과 게임 개체 그림(SpriteFrames)으로
## 그리므로 게임 화면과 똑같이 일렁인다. 규칙·격자 매니저와는 상관없는 그림일 뿐이라 apply_data는 부르지 않는다.
## 노드의 원점이 보드 한가운데다.

const TILE := 256
const TILE_SCENE := preload("res://04_Scenes/Entities/tile.tscn")

## 1 = 바닥, 0 = 구멍
const LAYOUT := [
	[0, 1, 1, 1, 0],
	[1, 1, 1, 1, 1],
	[0, 1, 1, 1, 0],
]

## [칸, 그림]. 위쪽 줄부터 그려야 아래 개체가 위 개체를 덮는다.
const PIECES := [
	[Vector2i(1, 0), preload("res://06_Animation/SpriteFrames/Obstacle/pillar_frames.tres")],
	[Vector2i(3, 0), preload("res://06_Animation/SpriteFrames/Obstacle/jar_frames.tres")],
	[Vector2i(0, 1), preload("res://06_Animation/SpriteFrames/Player/playerFrames-1.tres")],
	[Vector2i(1, 1), preload("res://06_Animation/SpriteFrames/Stone/stone_frames.tres")],
	[Vector2i(4, 1), preload("res://06_Animation/SpriteFrames/Portal/clearPortal_frames.tres")],
	[Vector2i(2, 2), preload("res://06_Animation/SpriteFrames/Trap/trap-3_frames.tres")],
	[Vector2i(3, 2), preload("res://06_Animation/SpriteFrames/Cookie/cookie_frames.tres")],
]


func _ready() -> void:
	var tiles := Node2D.new()
	tiles.name = "Tiles"
	add_child(tiles)
	for y in LAYOUT.size():
		for x in LAYOUT[y].size():
			if _floor_at(x, y) == 0:
				continue
			var tile: Tile = TILE_SCENE.instantiate()
			tile.position = _cell_center(x, y)
			tiles.add_child(tile)
			tile.set_surround(_surround(x, y))
			# 게임에선 바닥 조각이 z -1로 개체 밑에 깔린다. 여기선 UI 배경(z 0) 밑으로 숨어버리므로
			# 0으로 올리고, 그리는 순서(바닥 → 개체)로 겹침을 맞춘다.
			for quad in [tile.ul_animSprite, tile.ur_animSprite, tile.dl_animSprite, tile.dr_animSprite]:
				quad.z_index = 0

	var pieces := Node2D.new()
	pieces.name = "Pieces"
	add_child(pieces)
	for piece in PIECES:
		var sprite := AnimatedSprite2D.new()
		sprite.sprite_frames = piece[1]
		sprite.position = _cell_center(piece[0].x, piece[0].y)
		pieces.add_child(sprite)
		sprite.play(&"default")


func _floor_at(x: int, y: int) -> int:
	if y < 0 or y >= LAYOUT.size() or x < 0 or x >= LAYOUT[y].size():
		return 0
	return LAYOUT[y][x]


## Tile.set_surround 가 받는 3x3 이웃 표 ([행][열], 가운데가 자기 칸)
func _surround(x: int, y: int) -> Array:
	var out := []
	for dy in range(-1, 2):
		var row := []
		for dx in range(-1, 2):
			row.append(_floor_at(x + dx, y + dy))
		out.append(row)
	return out


func _cell_center(x: int, y: int) -> Vector2:
	var w: int = LAYOUT[0].size()
	var h: int = LAYOUT.size()
	return Vector2((x - (w - 1) * 0.5) * TILE, (y - (h - 1) * 0.5) * TILE)
