extends Node
## 안드로이드 뒤로 가기 버튼: 바로 끄지 않는다.
## 한 번 누르면 폰 기본 토스트("한 번 더 누르면 꺼져요")를 띄우고,
## 토스트가 떠 있는 동안(2초) 한 번 더 누르면 그때 끈다.
## 토스트는 Godot 4.4+ 내장 AndroidRuntime 플러그인 + JavaClassWrapper로 안드로이드 API를 직접 부른다.
## 안드로이드가 아니면(웹·데스크톱) 아무것도 하지 않는다 — 뒤로 가기 요청 자체가 오지 않는다.

const WINDOW_MS := 2000   # Toast.LENGTH_SHORT(2초)와 맞춘다
const MESSAGE := "뒤로 가기를 한 번 더 누르면 게임이 꺼져요"

var _last_press_ms := -100000


func _ready() -> void:
	if OS.get_name() == "Android":
		# 기본값(true)이면 엔진이 첫 번째 뒤로 가기에서 바로 끈다
		get_tree().quit_on_go_back = false


func _notification(what: int) -> void:
	if what != NOTIFICATION_WM_GO_BACK_REQUEST or OS.get_name() != "Android":
		return
	var now := Time.get_ticks_msec()
	if now - _last_press_ms <= WINDOW_MS:
		get_tree().quit()   # 저장은 SaveManager가 뒤로 가기·트리 종료 때 한다
		return
	_last_press_ms = now
	_show_toast(MESSAGE)


func _show_toast(text: String) -> void:
	var runtime = Engine.get_singleton("AndroidRuntime") if Engine.has_singleton("AndroidRuntime") else null
	if runtime == null:
		Notice.show_text(text, WINDOW_MS / 1000.0)   # 혹시 플러그인이 없으면 게임 안 알림으로
		return
	var activity = runtime.getActivity()
	# 토스트는 안드로이드 UI 스레드에서 만들어야 한다
	var make_toast := func():
		var toast_class = JavaClassWrapper.wrap("android.widget.Toast")
		toast_class.makeText(activity, text, toast_class.LENGTH_SHORT).show()
	activity.runOnUiThread(runtime.createRunnableFromGodotCallable(make_toast))
