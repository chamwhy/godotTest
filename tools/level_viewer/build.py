"""레벨 디자인 시트 데이터 생성기.

    python3 tools/level_viewer/build.py

하는 일
  1. 엔티티 씬(.tscn) → SpriteFrames(.tres) → PNG 를 추적해 '오브젝트별 리소스' 목록을 만든다.
  2. 쓰이는 PNG 를 docs/viewer/res/ 로 복사한다 (03_Resources 아래 경로 그대로).
  3. 맵 JSON 을 읽고 tools/level_sim 으로 최단 해답·난이도 지표를 계산한다.
  4. docs/viewer/data.js (window.LEVEL_DATA) 를 쓴다.

맵을 고치거나 리소스를 바꾸면 이 스크립트를 다시 돌리면 된다. 게임 코드는 읽기만 한다.
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from collections import deque
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GODOT = os.path.join(ROOT, "godot")
MAPS = os.path.join(GODOT, "05_Data", "01_MapData")
LEGACY = {"v1_": os.path.join(MAPS, "legacy", "world2_v1"),
          "v2_": os.path.join(MAPS, "legacy", "world2_v2"),
          "v3_": os.path.join(MAPS, "legacy", "world2_v3"),
          "w3_": os.path.join(MAPS, "legacy", "world3_v1")}
OUT = os.path.join(ROOT, "docs", "viewer")

sys.path.insert(0, os.path.join(ROOT, "tools", "level_sim"))
sys.path.insert(0, HERE)
import sim            # noqa: E402
import analyze        # noqa: E402
import deadend        # noqa: E402
import hub            # noqa: E402
from descriptions import DESC, WORLDS  # noqa: E402


# ─────────────────────────────────────────── Godot 리소스 파싱
EXT_RE = re.compile(r'\[ext_resource ([^\]]*)\]')
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
NODE_RE = re.compile(r'^\[node ([^\]]*)\]\s*$')
PROP_RE = re.compile(r'^([\w/]+) = (.*)$')
EXTREF_RE = re.compile(r'ExtResource\("([^"]+)"\)')


def res_path(p):
    """res://a/b → godot/a/b 상대경로 (godot 폴더 기준)"""
    return p.replace("res://", "")


def parse_godot_file(path):
    """tscn/tres → (ext: id→(type, path), sections: [(header_attrs, props)])"""
    txt = open(os.path.join(GODOT, path), encoding="utf-8").read()
    ext = {}
    for m in EXT_RE.finditer(txt):
        a = dict(ATTR_RE.findall(m.group(1)))
        if "id" in a and "path" in a:
            ext[a["id"]] = (a.get("type", ""), res_path(a["path"]))
    sections = []
    cur = None
    for line in txt.split("\n"):
        mn = NODE_RE.match(line)
        if mn:
            cur = (dict(ATTR_RE.findall(mn.group(1))), {})
            sections.append(cur)
            continue
        if line.startswith("["):
            cur = None
            continue
        if cur is not None:
            mp = PROP_RE.match(line)
            if mp:
                cur[1][mp.group(1)] = mp.group(2)
    return ext, sections, txt


def resolve_refs(value, ext):
    """프로퍼티 값 안의 ExtResource 들을 경로 리스트로 (null 은 None)"""
    if value.startswith("Array["):
        inner = value[value.index("([") + 2: value.rindex("])")]
        out = []
        for tok in [t.strip() for t in inner.split(",") if t.strip()]:
            m = EXTREF_RE.search(tok)
            out.append(ext[m.group(1)][1] if m else None)
        return out
    m = EXTREF_RE.search(value)
    return ext[m.group(1)][1] if m else None


def sprite_frames_pngs(tres_path):
    """SpriteFrames .tres → 첫 애니메이션의 프레임 PNG 리스트"""
    ext, _, txt = parse_godot_file(tres_path)
    frames = []
    for m in re.finditer(r'"texture": ExtResource\("([^"]+)"\)', txt):
        frames.append(ext[m.group(1)][1])
    return frames


def script_chain(script_path):
    """스크립트의 extends 체인 (class_name 기준)"""
    classes = {}
    for dp, _, fs in os.walk(os.path.join(GODOT, "01_Scripts")):
        for f in fs:
            if f.endswith(".gd"):
                p = os.path.join(dp, f)
                t = open(p, encoding="utf-8").read()
                m = re.search(r'^class_name (\w+)', t, re.M)
                if m:
                    classes[m.group(1)] = os.path.relpath(p, GODOT)
    chain = []
    cur = script_path
    while cur:
        chain.append(cur)
        t = open(os.path.join(GODOT, cur), encoding="utf-8").read()
        m = re.search(r'^extends (\w+)', t, re.M)
        cur = classes.get(m.group(1)) if m else None
    return chain


def sfx_in(script):
    t = open(os.path.join(GODOT, script), encoding="utf-8").read()
    keys = []
    for m in re.finditer(r'play_sfx\("([^"]+)"', t):
        k = m.group(1)
        if "%d" in k:
            keys += [k.replace("%d", "1"), k.replace("%d", "2")]
        else:
            keys.append(k)
    return keys


# 오브젝트별 사람이 읽는 설명 (변형이 언제 쓰이는지는 코드 근거로 적는다)
OBJECT_INFO = {
    "player": {"name": "플레이어", "art": "흰 캐릭터 — 감정에 따라 뿔·표정이 바뀐다",
               "frames": [("frame1", "평온 (체력 3) · 이동 1 / 공격 1"),
                          ("frame2", "화남 (체력 2) · 이동 1 / 공격 2"),
                          ("frame3", "격노 (체력 1) · 이동 2 / 공격 2")],
               "code": "PlayerAnimator._on_emotion_changed — 감정이 바뀔 때 frame1/2/3 교체"},
    "trap": {"name": "가시", "art": "가시 개수 = 피해량",
             "frames": [("trap_frames[0]", "가시 1 (atk 1)"),
                        ("trap_frames[1]", "가시 2 (atk 2)"),
                        ("trap_frames[2]", "가시 3 (atk ≥ 3) — 4 이상도 이 그림")],
             "code": "Trap.update_sprite — trap_frames[min(atk-1, 2)]. 사라지지 않는다"},
    "chili": {"name": "칠리", "art": "고추 그림(Chili)", "frames": [("sprite_frames", "칠리 — 3프레임")],
              "code": "Chili — 밟으면 체력 -1(항상 1) 후 사라짐. 때리면 먹지 않고 부서짐. 돌이 밟아도 먹힘"},
    "wall": {"name": "벽 (부서지지 않음)", "art": "바위 2종 무작위",
             "frames": [("random_wall_frames[0]", "바위 A (무작위)"),
                        ("random_wall_frames[1]", "바위 B (무작위)")],
             "code": "Wall — 어떤 힘으로 때려도 튕김"},
    "obstacle": {"name": "장애물 — 항아리 / 기둥", "art": "ma 1 = 항아리, ma 2 = 기둥",
                 "frames": [("obstacle_frames[0]", "항아리 (ma 1 — 공격력 1로 파괴)"),
                            ("obstacle_frames[1]", "기둥 (ma 2 — 공격력 2로 파괴)")],
                 "code": "Obstacle.update_sprite — obstacle_frames[min(ma-1, 1)]. ma 이상으로 맞으면 파괴"},
    "cocoon": {"name": "누에고치", "art": "초록 줄무늬 고치",
               "frames": [("texture", "기본 텍스처 (TextureRect)"), ("sprite_frames", "AnimatedTextureRect 프레임")],
               "code": "Cocoon — 1 이상 맞으면 파괴, 전부 깨면 실타래 활성",
               "warn": "파괴음은 항아리 소리(broken_jar)를 임시로 쓴다 — 전용 음원 필요(QA R-1)."},
    "stone": {"name": "돌", "art": "돌 그림(Stone)", "frames": [("sprite_frames", "돌 — 3프레임")],
                "code": "Stone.on_hit — 맞은 힘만큼 날아가고, 날아간 거리만큼 힘이 준다"},
    "cookie": {"name": "쿠키", "art": "쿠키 그림(Cookie)", "frames": [("sprite_frames", "쿠키 — 3프레임")],
               "code": "Cookie — 체력 +heal. 들어온 개체가 무엇이든 소멸 (효과는 on_heal 이 있을 때만). 맞으면 회복 없이 부서짐"},
    "plate": {"name": "발판 (바닥 속성, tile_map 2)", "art": "칸 네 귀퉁이의 꺾쇠 + 안쪽 채움 (흰색 그림에 코드가 색을 입힘: 안 눌림 회색 꺾쇠 → 눌림 초록 꺾쇠 + 옅은 초록, 0.25초)",
              "frames": [("plate_corner_frames", "꺾쇠 — 3프레임 (흰색)"), ("plate_fill_frames", "안쪽 채움 — 3프레임 (흰색, 눌리면 옅은 초록)")],
              "code": "Tile 발판 — 가시 아닌 무게(플레이어·돌·벽·항아리·칠리·쿠키·켜진 실타래 등)가 멈춰 있으면 눌림. 전부 눌려야(고치도 전멸해야) 목표 포탈이 켜짐",
              "warn": "임시 그림(코드로 만든 3프레임). 03_Resources/Tile/Plate/plate-corner_*.png · plate-fill_*.png 를 흰색으로 다시 그려 덮어쓰면 바뀐다."},
    "clear": {"name": "목표 포탈 (실타래)", "art": "초록 실타래(wool)", "frames": [("sprite_frames", "실타래 — 3프레임")],
              "code": "ClearPortal — 누에고치가 남았거나 발판이 안 눌렸으면 알파 0.5(꺼짐), 조건이 맞으면 1.0",
              "warn": "활성화 효과음이 없다(QA R-2)."},
    "worldPortal": {"name": "월드 포탈 (허브)", "art": "초록 원형 배경 + 숫자",
                    "frames": [("sprite_frames", "포탈 배경 — 3프레임 (안 깬 곳 #8dc977, 깬 곳 #a5b3a1 틴트)"),
                               ("number_textures", "숫자 n_1~n_15 (num 0 = 숫자 없음 → 월드 출구 표시)")],
                    "code": "WorldPortal.update_sprite"},
    "hubExit": {"name": "월드 허브 출구", "art": "임시 — 코드로 그린 동그라미 + 위 화살표", "frames": [],
                "code": "HubExit — 밟아도 아무 일 없음. 위에서 길게 누르면 0-0으로, 0-0에서는 그 월드 포탈 위에 선다",
                "warn": "전용 그림이 없다. hub_exit.tscn 의 AnimatedSprite2D 에 그림을 넣으면 임시 그림은 안 그려진다."},
    "worldUnlock": {"name": "다음 월드 열쇠", "art": "임시 — 코드로 그린 열쇠 (이미 열렸으면 회색)", "frames": [],
                    "code": "WorldUnlock — 밟으면(멈추면) world 월드를 열고 0-0으로, 방금 열린 월드 포탈 위에 선다. 3월드에는 없다",
                    "warn": "전용 그림이 없다. world_unlock.tscn 의 AnimatedSprite2D 에 그림을 넣으면 임시 그림은 안 그려진다."},
    "goblin": {"name": "고블린 (3월드 · 움직이는 적)", "art": "임시 — 누에고치 그림에 색만 입힘 (순찰 연두 / 추적 붉은색)",
               "frames": [("sprite_frames", "누에고치 프레임 재사용 (플레이스홀더) — modulate 로 종류 구분")],
               "code": "Goblin._apply_kind_look — patrol 이면 순찰 색, chase 면 추적 색. 플레이어 1행동마다 1칸",
               "warn": "전용 스프라이트가 없다. 순찰형은 바라보는 방향이 보여야 주기를 셀 수 있다(12 문서 5절). "
                       "이 뷰어의 화살표는 dir 값을 보여 주는 표시일 뿐 게임 화면에는 없다."},
    "tile": {"name": "바닥 타일", "art": "흰 물결 바닥 — 128×128 조각 4개를 주변 8칸에 맞춰 조립",
             "frames": [("ul_frames", "좌상 조각 (상·좌상·좌 3비트)"), ("ur_frames", "우상 조각"),
                        ("dl_frames", "좌하 조각"), ("dr_frames", "우하 조각"), ("dust_texture", "먼지 장식 (50% 확률)")],
             "code": "Tile.update_tile_sprites — 시계방향 3비트 코드로 8종 중 선택"},
}
OBJECT_ORDER = ["tile", "player", "trap", "chili", "cookie", "wall", "obstacle", "cocoon", "stone", "plate", "goblin",
                "clear", "worldPortal", "hubExit", "worldUnlock"]

COMMON_SFX_NOTE = "모든 개체 공통(Element): 맞을 때 hit-1 · 막힐 때 parry · 떨어질 때 falling"


def goblin_tints():
    """Goblin._apply_kind_look 의 modulate 색 (순찰, 추적). 못 찾으면 None"""
    t = open(os.path.join(GODOT, "01_Scripts/Entities/Element/Goblin/Goblin.gd"), encoding="utf-8").read()
    m = re.search(r'modulate = Color\("(#[0-9a-fA-F]+)"\) if move_kind == KIND_PATROL else Color\("(#[0-9a-fA-F]+)"\)', t)
    return {"patrol": m.group(1), "chase": m.group(2)} if m else None


def entity_scenes():
    _, _, txt = parse_godot_file("05_Data/09_Util/exported_resources.tres")
    ext, _, _ = parse_godot_file("05_Data/09_Util/exported_resources.tres")
    out = {}
    m = re.search(r'entityScenes = Dictionary\[String, PackedScene\]\(\{(.*?)\}\)', txt, re.S)
    for k, rid in re.findall(r'"(\w+)": ExtResource\("([^"]+)"\)', m.group(1)):
        out[k] = ext[rid][1]
    return out


def build_objects():
    scenes = entity_scenes()
    objects, used_png = [], set()
    for typ in OBJECT_ORDER:
        # 발판은 개체가 아니라 바닥의 속성이라 자기 씬이 없다 — 타일 씬(Tiles.gd)에 있다
        scene = scenes[typ] if typ in scenes else scenes["tile"]
        ext, sections, _ = parse_godot_file(scene)
        info = OBJECT_INFO[typ]
        script = None
        frame_sets = {}       # 프로퍼티 이름 → [ [png...], ... ] 또는 [png...]
        for hdr, props in sections:
            for k, v in props.items():
                if k == "script" and script is None:
                    script = resolve_refs(v, ext)
                ref = resolve_refs(v, ext) if "ExtResource" in v else None
                if ref is None:
                    continue
                key = k
                if key in frame_sets:
                    continue
                if isinstance(ref, list):
                    frame_sets[key] = [(sprite_frames_pngs(r) if r and r.endswith(".tres") else ([r] if r else []))
                                       for r in ref]
                    frame_sets[key + "#src"] = ref
                elif ref.endswith(".tres") and ext and any(t == "SpriteFrames" and p == ref for t, p in ext.values()):
                    frame_sets[key] = sprite_frames_pngs(ref)
                    frame_sets[key + "#src"] = ref
                elif ref.endswith(".png"):
                    frame_sets[key] = [ref]
                    frame_sets[key + "#src"] = ref
        variants = []
        for prop, label in info["frames"]:
            base = prop.split("[")[0]
            idx = int(prop.split("[")[1].rstrip("]")) if "[" in prop else None
            fs = frame_sets.get(base)
            src = frame_sets.get(base + "#src")
            if fs is None:
                continue
            if idx is not None:
                pngs, srcp = fs[idx], src[idx]
            elif fs and isinstance(fs[0], list):     # 배열 전체 (타일 조각 / 숫자)
                pngs = []
                for f in fs:
                    for p in f:
                        if p not in pngs:
                            pngs.append(p)
                srcp = "배열 %d개" % len(fs)
            else:
                pngs, srcp = fs, src
            used_png.update(pngs)
            variants.append({"label": label, "prop": prop, "src": srcp, "pngs": pngs})
        sfx_own, chain = [], []
        if script:
            chain = script_chain(script)
            for sc in chain:
                if sc.endswith(("Element.gd", "Entity.gd")):
                    continue
                for k in sfx_in(sc):
                    if k not in sfx_own:
                        sfx_own.append(k)
        if typ == "obstacle":
            sfx_own += ["broken_jar (항아리 파괴)", "broken_pillar (기둥 파괴)"]
        if typ in ("stone", "goblin"):          # Unit.died 의 사망음은 도달 불가 (돌은 체력 없음, 고블린은 Goblin._die 로 사라짐)
            sfx_own = [k for k in sfx_own if k != "death"]
        objects.append({
            "type": typ, "name": info["name"], "art": info["art"], "scene": scene,
            "scripts": chain, "variants": variants, "sfx": sfx_own,
            "code": info["code"], "warn": info.get("warn"),
        })
    # 뷰어가 그릴 때 쓰는 표 (타입/조건 → png 목록)
    def fs(typ, key):
        ext, sections, _ = parse_godot_file(scenes[typ])
        for hdr, props in sections:
            if key in props:
                r = resolve_refs(props[key], ext)
                if isinstance(r, list):
                    return [(sprite_frames_pngs(x) if x and x.endswith(".tres") else ([x] if x else [])) for x in r]
                return sprite_frames_pngs(r) if r.endswith(".tres") else [r]
        return None
    draw = {
        "player": fs("player", "frame1") and [fs("player", "frame1"), fs("player", "frame2"), fs("player", "frame3")],
        "trap": fs("trap", "trap_frames"), "chili": fs("chili", "sprite_frames"),
        "wall": fs("wall", "random_wall_frames"), "obstacle": fs("obstacle", "obstacle_frames"),
        "cocoon": fs("cocoon", "sprite_frames"), "stone": fs("stone", "sprite_frames"),
        "goblin": fs("goblin", "sprite_frames"), "goblinTint": goblin_tints(),
        "cookie": fs("cookie", "sprite_frames"), "clear": fs("clear", "sprite_frames"),
        "worldPortal": fs("worldPortal", "sprite_frames"), "numbers": fs("worldPortal", "number_textures"),
        "tile": {q: fs("tile", q + "_frames") for q in ("ul", "ur", "dl", "dr")},
        "dust": [x[0] for x in fs("tile", "dust_texture")],
    }
    for k, v in draw.items():
        if k == "goblinTint":
            continue
        for p in _flatten(v):
            used_png.add(p)
    return objects, draw, used_png


def _flatten(v):
    if v is None:
        return []
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [p for x in v.values() for p in _flatten(x)]
    return [p for x in v for p in _flatten(x)]


def unreferenced_images():
    hay = []
    for dp, _, fs in os.walk(GODOT):
        if "/.godot" in dp:
            continue
        for f in fs:
            if f.endswith((".tscn", ".tres", ".gd", ".godot")):
                hay.append(open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read())
    hay = "\n".join(hay)
    out = []
    base = os.path.join(GODOT, "03_Resources")
    for dp, _, fs in os.walk(base):
        for f in sorted(fs):
            if f.endswith(".png"):
                rel = os.path.relpath(os.path.join(dp, f), GODOT)
                if rel not in hay:
                    out.append(rel)
    return sorted(out)


def copy_pngs(pngs):
    from PIL import Image
    sizes = {}
    for p in sorted(pngs):
        src = os.path.join(GODOT, p)
        dst = os.path.join(OUT, "res", os.path.relpath(p, "03_Resources"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        sizes[p] = list(Image.open(src).size)
    return sizes


# ─────────────────────────────────────────── 레벨
def level_path(key):
    if key[:3] in LEGACY:
        k, d = key[3:], LEGACY[key[:3]]
        for f in sorted(os.listdir(d)):
            if f.startswith(k + "_"):
                return os.path.join(d, f)
        raise FileNotFoundError(key)
    return os.path.join(MAPS, key + ".json")


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **kw)
    return r, buf.getvalue()


def cocoon_killers(path):
    """verify.check 과 같은 전수조사. 단 고블린 처치(kills 에 고블린 id 가 섞임)는 건너뛴다.
    verify.check 은 고블린 맵에서 KeyError 로 멈춘다 (tools/level_sim 은 다른 작업 소관이라 손대지 않음)."""
    from collections import deque
    g = sim.Game(sim.load(path))
    start = g.initial()
    seen, q = {start}, deque([start])
    killers = {cid: set() for cid in g.cocoon_ids}
    while q:
        s = q.popleft()
        if s[5] or s[3] or s[4]:
            continue
        for k in "UDLR":
            ns, kills, _ = g.step_ex(s, k)
            # 낙하/사망으로 끝난 전이의 파괴는 해답에 기여할 수 없으므로 제외 (verify.check 과 동일)
            if ns is not None and not (ns[3] or ns[4]):
                for cid, who in kills:
                    if cid in killers:
                        killers[cid].add(who)
            if ns is None or ns in seen:
                continue
            seen.add(ns)
            q.append(ns)
    return killers


## 상태공간 분석(사망·소프트락·필수 감정·고치 판정)은 도달 가능한 상태를 전부 들고 있어야 한다.
## 상태가 이보다 많은 맵은 메모리가 터지므로(02_03에서 OOM) 최단 해답만 구하고 나머지는 건너뛴다.
STATE_CAP = 300_000


def reach_count(raw, cap):
    """도달 가능한 상태 수. cap을 넘으면 None."""
    g = sim.Game(raw)
    s = g.initial()
    seen, q = {s}, deque([s])
    while q:
        c = q.popleft()
        if c[3] or c[4] or c[5]:
            continue
        for k in "UDLR":
            n = g.step(c, k)
            if n is not None and n not in seen:
                if len(seen) >= cap:
                    return None
                seen.add(n)
                q.append(n)
    return len(seen)


def build_level(key):
    path = level_path(key)
    raw = sim.load(path)
    ents = []
    for i, e in enumerate(raw["entities"]):
        d = {"id": i, "t": e["obj_type"], "x": e.get("x", 0), "y": e.get("y", 0)}
        for k in ("atk", "ma", "heal", "to_w", "to_s", "num", "mh", "ch", "move", "dir", "world", "text", "size"):
            if k in e:
                d[k] = e[k]
        ents.append(d)
    w, h = len(raw["tile_map"][0]), len(raw["tile_map"])
    lv = {
        "key": key, "file": os.path.relpath(path, ROOT), "world": raw.get("world"), "stage": raw.get("stage"),
        "name": raw.get("map_name", ""), "w": w, "h": h, "zoom": raw.get("zoom"),
        "tiles": raw["tile_map"], "ents": ents, "desc": DESC.get(key, {}),
        "legacy": key[:3] in LEGACY,
    }
    # 스테이지 0은 포탈이 없어도 허브다 (3-0 "coming soon"처럼 출구만 있는 허브)
    is_hub = raw.get("stage") == 0 or any(e["obj_type"] == "worldPortal" for e in raw["entities"])
    lv["hub"] = is_hub
    if not any(e["obj_type"] == "player" for e in raw["entities"]):
        # 만드는 중인 맵 — 그림은 보여 주되 분석은 건너뛴다(시뮬레이터는 플레이어가 있어야 돈다)
        lv["broken"] = "플레이어가 없어 분석하지 못함"
        lv["startHp"] = None
        lv["hub"] = False
        lv["metrics"] = {
            "shortest": None, "states": 0, "dead": 0, "fallen": 0, "alive": 0, "locks": 0,
            "required": [], "clearTiers": [], "cocoonKillers": [],
            "cocoons": sum(1 for e in raw["entities"] if e["obj_type"] == "cocoon"),
            "boxes": sum(1 for e in raw["entities"] if e["obj_type"] == "stone"),
            "goblins": sum(1 for e in raw["entities"] if e["obj_type"] == "goblin"),
        }
        return lv
    lv["startHp"] = sim.Game(raw).initial()[2]   # 시작 칸의 가시/칠리/쿠키가 스폰 때 적용된 값
    if is_hub:
        _, text = quiet(hub.analyze, path)
        lv["hubText"] = text.strip().replace(ROOT + os.sep, "")
        missing = []
        for e in raw["entities"]:
            if e["obj_type"] == "worldPortal":
                name = "%02d_%02d" % (e.get("to_w", 0), e.get("to_s", 0))
                if key[:3] in LEGACY:
                    # 레거시 허브는 같은 레거시 폴더의 스테이지를 가리킨다
                    d = LEGACY[key[:3]]
                    ok = any(f.startswith(name + "_") for f in os.listdir(d))
                else:
                    ok = os.path.exists(os.path.join(MAPS, name + ".json"))
                if not ok:
                    missing.append({"x": e["x"], "y": e["y"], "file": name + ".json"})
        lv["missing"] = missing
        return lv
    keys, _ = quiet(sim.solve, path, verbose=False)
    lv["solution"] = "".join(keys or [])
    if reach_count(raw, STATE_CAP) is None:
        lv["metrics"] = {
            "shortest": len(keys) if keys else None, "states": None, "capped": STATE_CAP,
            "dead": None, "fallen": None, "alive": 0, "locks": 0, "required": [], "clearTiers": [],
            "cocoonKillers": [],
            "cocoons": sum(1 for e in raw["entities"] if e["obj_type"] == "cocoon"),
            "boxes": sum(1 for e in raw["entities"] if e["obj_type"] == "stone"),
            "goblins": sum(1 for e in raw["entities"] if e["obj_type"] == "goblin"),
        }
        return lv
    a, _ = quiet(analyze.analyze, path, quiet=True)
    (locks, alive), _ = quiet(deadend.analyze, path)
    killers = cocoon_killers(path)
    verdict = []
    for cid, ks in killers.items():
        e = raw["entities"][cid]
        v = ("파괴 불가" if not ks else "돌만" if ks == {"box"} else "플레이어만" if ks == {"player"} else "플레이어/돌")
        verdict.append({"x": e["x"], "y": e["y"], "by": v})
    lv["metrics"] = {
        "shortest": a["shortest"], "states": a["states"], "dead": a["dead"], "fallen": a["fallen"],
        "alive": alive, "locks": locks, "required": a["required_tiers"], "clearTiers": a["clear_tiers"],
        "cocoons": a["cocoons"], "boxes": a["boxes"], "cocoonKillers": verdict,
        "goblins": sum(1 for e in raw["entities"] if e["obj_type"] == "goblin"),
    }
    return lv


def main():
    objects, draw, used = build_objects()
    if os.path.isdir(os.path.join(OUT, "res")):
        shutil.rmtree(os.path.join(OUT, "res"))
    sizes = copy_pngs(used)
    worlds = []
    for wd in WORLDS:
        levels = []
        for key in wd["keys"]:
            levels.append(build_level(key))
            print("  ", key, levels[-1]["name"], levels[-1].get("solution", "(허브)"))
        worlds.append({"id": wd["id"], "title": wd["title"], "nav": wd.get("nav"), "subtitle": wd["subtitle"],
                       "legacy": wd.get("legacy", False), "levels": levels})
    try:
        commit = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        commit = ""
    data = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "commit": commit,
        "objects": objects, "commonSfx": COMMON_SFX_NOTE, "draw": draw, "sizes": sizes,
        "unreferenced": unreferenced_images(),
        "worlds": worlds,
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "data.js"), "w", encoding="utf-8") as f:
        f.write("// 자동 생성 — tools/level_viewer/build.py. 손으로 고치지 말 것.\n")
        f.write("window.LEVEL_DATA = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print("wrote", os.path.relpath(os.path.join(OUT, "data.js"), ROOT),
          "/ sprites", len(sizes), "/ levels", sum(len(w["levels"]) for w in worlds))


if __name__ == "__main__":
    main()
