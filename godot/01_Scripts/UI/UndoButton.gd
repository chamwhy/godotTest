extends TextureButton
class_name UndoButton
## 왼쪽 위 되돌리기 버튼 (오른쪽 위 메뉴 버튼과 같은 크기).
## 키보드 Z·더블 탭과 똑같이 InputBuffer.push_back()을 부른다 — 이동 중이면 버퍼에 쌓였다가 처리된다.
## 게임 중(PLAYING)이고 입력을 받을 때만 먹는다: 설정창·확인창·팁·엔딩 중에는 무시.
## ui_blocker 그룹이라 이 버튼 위에서 시작한 터치는 스와이프·탭 제스처로 세지 않는다 (InputManager._is_over_ui).


func _pressed() -> void:
	if not InputManager.can_interact:
		return
	if GameManager.cur_state != GameManager.GameState.PLAYING:
		return
	InputBuffer.push_back()
