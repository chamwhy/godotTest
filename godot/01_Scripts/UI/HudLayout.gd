## HudLayout.gd
## 화면 위 HUD(왼쪽 되돌리기·오른쪽 메뉴 버튼) 자리를 한 곳에서 정한다.
## 폰은 화면 모서리가 둥글고 위에 펀치홀이 있어서, 버튼을 화면 끝에 딱 붙이면
## 모서리가 잘려 보인다 (특히 상태 표시줄까지 가리는 APK 전체 화면).
## 그래서 화면 끝에서 EDGE만큼 띄우고, 노치·펀치홀이 그보다 안쪽까지 들어오면
## 안전 영역 끝에서 SAFE_GAP만큼 띄운다.
## 버튼(HudButtons)과 카메라(MyCamera — 보드가 버튼과 겹치지 않게)가 같은 값을 쓴다.
class_name HudLayout
extends RefCounted

## 화면 끝에서 띄우는 거리 (뷰포트 좌표, 기준 폭 1080). 둥근 모서리에 버튼 모서리가 안 걸릴 만큼.
const EDGE := 40.0
## 노치·펀치홀 안전 영역 끝에서 띄우는 거리
const SAFE_GAP := 16.0


## 화면 끝에서 HUD까지의 거리 {top, left, right} (뷰포트 좌표)
static func margins(vp: Viewport) -> Dictionary:
	var view := vp.get_visible_rect()
	var top := EDGE
	var left := EDGE
	var right := EDGE
	var safe := safe_rect_in_viewport(vp)
	if safe.has_area():
		top = maxf(top, safe.position.y - view.position.y + SAFE_GAP)
		left = maxf(left, safe.position.x - view.position.x + SAFE_GAP)
		right = maxf(right, view.end.x - safe.end.x + SAFE_GAP)
	return {"top": top, "left": left, "right": right}


## HUD 버튼 윗변의 y (뷰포트 좌표)
static func top_y(vp: Viewport) -> float:
	return vp.get_visible_rect().position.y + margins(vp)["top"]


## 노치·펀치홀·시스템 바를 뺀 영역 (뷰포트 좌표). 모르면 빈 Rect2.
static func safe_rect_in_viewport(vp: Viewport) -> Rect2:
	# 데스크톱에선 "작업 표시줄을 뺀 모니터 영역"이 돌아와 창과 무관하다. 모바일에서만 쓴다.
	# (웹은 브라우저가 상태 표시줄 밖에 캔버스를 두므로 해당 없음)
	if not OS.has_feature("mobile"):
		return Rect2()
	var safe := Rect2(DisplayServer.get_display_safe_area())
	# 안드로이드는 창 인셋을 아직 못 받았으면 0 크기를 돌려준다
	if not safe.has_area():
		return Rect2()
	# 창 픽셀 → 뷰포트 좌표. 스트레치 배율과 검은 띠 여백이 이 변환에 들어 있다.
	return vp.get_screen_transform().affine_inverse() * safe
