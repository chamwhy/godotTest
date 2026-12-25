"""레벨 디자인 검수 — "깨지는가"를 넘어 "잘 짜였는가"를 본다.

    cd godot/05_Data/01_MapData
    PYTHONPATH=../../../tools/level_sim python3 ../../../tools/level_sim/design.py 01_0[1-9].json 02_*.json
    ... --json out.json   (지표를 JSON으로도 저장)
    ... --cap 2000000     (상태 수 상한, 기본 300,000 — 넘으면 소프트락 비율은 판정하지 않는다)

스테이지마다 상태공간을 한 번 다 펼친 그래프 위에서 계산한다 (analyze/deadend보다 훨씬 빠르다).
  · 최단 수, 최단 해답 가짓수(서로 다른 수순 수), 탐색 상태 수
  · 실패 경로: 사망·낙하 상태 수, 소프트락(아직 살아 있지만 다시는 못 깨는 상태) 비율과 가장 이른 수
  · 꼭 거치는 감정 / 클리어할 때의 감정
  · 한 번도 밟을 수 없는 바닥 칸
  · 오브젝트별 (1) 최단 해답에서 실제로 건드리는가 (2) 빼면 어떻게 되는가
      필수 / 빼면 더 짧아짐(돌아가게 만드는 장치) / 빼도 그대로 / 빼면 더 길어짐(지름길)
    벽은 개수가 많아 '빼도 그대로'인 것(장식)만 센다.
  · 깰 수 없는 맵: 오브젝트 하나를 빼면 깨지는지 (어디가 막는지 찾는 단서)

규칙은 sim.py(게임 코드 1:1 이식)를 그대로 쓴다.
"""
import copy
import json
import sys
from collections import deque, defaultdict

import sim
from sim import Game, load

TIER = lambda hp: 1 if hp <= 1 else (2 if hp == 2 else 3)   # 최대 체력 3: 3 평온 / 2 화남 / 1 격노
TIER_NAME = {1: "격노", 2: "화남", 3: "평온"}
CAP = 300000   # 상태 수 상한 (넘으면 '탐색 중단'으로 표시)


def explore(g, cap=None):
    cap = cap or CAP
    start = g.initial()
    depth = {start: 0}
    order = [start]
    succ = {}
    q = deque([start])
    truncated = False
    while q:
        s = q.popleft()
        if s[3] or s[4] or s[5]:
            succ[s] = ()
            continue
        nxt = []
        for k in "UDLR":
            ns = g.step(s, k)
            if ns is None:
                continue
            nxt.append((k, ns))
            if ns not in depth:
                depth[ns] = depth[s] + 1
                order.append(ns)
                q.append(ns)
        succ[s] = tuple(nxt)
        if len(depth) > cap:
            truncated = True
            break
    for s in q:   # 상한으로 끊긴 경우 남은 것은 미확장
        succ.setdefault(s, ())
    return start, depth, order, succ, truncated


def shortest_len(raw, cap=None):
    """빠른 BFS: 최단 수 (없으면 None)"""
    cap = cap or CAP
    g = Game(raw)
    start = g.initial()
    seen = {start}
    q = deque([(start, 0)])
    while q:
        s, d = q.popleft()
        if s[5]:
            return d
        if s[3] or s[4]:
            continue
        for k in "UDLR":
            ns = g.step(s, k)
            if ns is not None and ns not in seen:
                seen.add(ns)
                q.append((ns, d + 1))
        if len(seen) > cap:
            return "cap"
    return None


def reachable_without(start, succ, banned):
    """banned(state)인 상태를 거치지 않고 클리어에 닿는가"""
    if banned(start):
        return False
    seen = {start}
    q = deque([start])
    while q:
        s = q.popleft()
        if s[5]:
            return True
        for _, ns in succ.get(s, ()):
            if ns not in seen and not banned(ns):
                seen.add(ns)
                q.append(ns)
    return False


def solution_path(start, depth, succ, goal):
    """start → goal 최단 수순 (depth가 1씩 느는 간선만 따라 역추적)"""
    pred = {}
    for s, nx in succ.items():
        for k, ns in nx:
            if depth.get(ns) == depth[s] + 1 and ns not in pred:
                pred[ns] = (s, k)
    keys, cur = [], goal
    while cur != start:
        s, k = pred[cur]
        keys.append(k)
        cur = s
    keys.reverse()
    return keys


def trace_usage(g, keys):
    """최단 해답을 재생하며 오브젝트별로 무슨 일이 있었는지 모은다."""
    touched = defaultdict(set)   # ent id -> {"밟음","부숨/먹음","밀림"}
    orig_on_enter = sim.Ctx.on_enter

    def on_enter(ctx, who, x, y):
        for e in ctx.ents_at(x, y, who[0]):
            if e != "PLAYER" and e.id not in ctx.removed and e.type in ("trap", "chili", "cookie"):
                touched[e.id].add({"player": "밟음", "box": "돌이 밟음"}.get(who[0], "고블린이 밟음"))
        return orig_on_enter(ctx, who, x, y)

    s = g.initial()   # 스폰 때의 entered는 세지 않는다
    sim.Ctx.on_enter = on_enter
    try:
        for k in keys:
            ns = g.step(s, k)
            for i in set(ns[6]) - set(s[6]):
                touched[i].add("사라짐")
            b0 = {b[0]: (b[1], b[2]) for b in s[7]}
            b1 = {b[0]: (b[1], b[2]) for b in ns[7]}
            for i, p in b0.items():
                if b1.get(i) != p:
                    touched[i].add("움직임")
            s = ns
    finally:
        sim.Ctx.on_enter = orig_on_enter
    return touched


def ent_label(e):
    extra = {k: v for k, v in e.items() if k not in ("x", "y", "obj_type")}
    ex = ""
    if e["obj_type"] == "trap":
        ex = f" {extra.get('atk', 1)}"
    elif e["obj_type"] == "obstacle":
        ex = " 항아리" if extra.get("ma", 1) <= 1 else " 기둥"
    name = {"trap": "가시", "chili": "칠리", "cookie": "쿠키", "stone": "돌", "obstacle": "",
            "wall": "벽", "cocoon": "누에고치", "goblin": "고블린"}.get(e["obj_type"], e["obj_type"])
    return f"{(name + ex).strip()}({e['x']},{e['y']})"


def analyze(path):
    raw = load(path)
    g = Game(raw)
    start, depth, order, succ, truncated = explore(g)
    states = len(depth)
    clears = [s for s in depth if s[5]]
    out = {"stage": path.replace(".json", ""), "name": raw.get("map_name", ""),
           "size": f"{g.w}x{g.h}", "states": states, "truncated": truncated}

    # ── 실패 경로
    out["dead"] = sum(1 for s in depth if s[3])
    out["fallen"] = sum(1 for s in depth if s[4])

    # ── 바닥 칸 활용
    floor = {(x, y) for y in range(g.h) for x in range(g.w) if g.tiles[y][x] != 0}
    fixed_block = {(e["x"], e["y"]) for e in raw["entities"] if e["obj_type"] == "wall"}
    visited = {(s[0], s[1]) for s in depth if not s[4]}
    out["unvisited_floor"] = sorted(floor - visited - fixed_block)

    if not clears:
        out["solvable"] = False
        # 얼마나 가까이 가는가: 실타래 칸에 서 볼 수는 있는가, 발판은 각각/동시에 몇 개까지 눌리는가
        out["goal_cell_reached"] = g.clear_pos is not None and any(
            (s[0], s[1]) == g.clear_pos for s in depth if not (s[3] or s[4]))
        plates = [pp for pp in g.plates if pp != g.clear_pos]
        ever, best, best_obj = set(), 0, 0
        for st in depth:
            if st[3] or st[4]:
                continue
            boxes = {b[0]: (b[1], b[2]) for b in st[7]}
            gobs = {gg[0]: (gg[1], gg[2], gg[3]) for gg in st[8]}
            ctx = sim.Ctx(g, set(st[6]), boxes, st[0], st[1], st[2], gobs)
            on = [pp for pp in plates if ctx.plate_pressed(*pp)]
            ever.update(on)
            best = max(best, len(on))
            # 플레이어는 실타래 위에 서야 하므로, 플레이어 없이(돌·물체만으로) 눌린 수가 진짜 조건이다
            ctx2 = sim.Ctx(g, set(st[6]), boxes, None, None, st[2], gobs)
            best_obj = max(best_obj, sum(1 for pp in plates if ctx2.plate_pressed(*pp)))
        out["plates"] = {"total": len(plates), "max_together": best, "max_by_objects": best_obj,
                         "never_pressed": sorted(set(plates) - ever)}
        # 어떤 오브젝트를 빼면 깨지는가 (막는 곳 찾기)
        fixes = []
        for i, e in enumerate(raw["entities"]):
            if e["obj_type"] in ("player", "clear"):
                continue
            mod = copy.deepcopy(raw)
            del mod["entities"][i]
            L = shortest_len(mod)
            if isinstance(L, int):
                fixes.append((ent_label(e), L))
        out["fix_by_removal"] = fixes
        return out

    out["solvable"] = True
    L = min(depth[s] for s in clears)
    out["shortest"] = L
    goal = min(clears, key=lambda s: depth[s])
    keys = solution_path(start, depth, succ, goal)
    out["solution"] = "".join(keys)

    # ── 최단 해답 가짓수 (서로 다른 수순)
    cnt = defaultdict(int)
    cnt[start] = 1
    for s in order:
        if cnt[s] == 0:
            continue
        for _, ns in succ.get(s, ()):
            if depth.get(ns) == depth[s] + 1:
                cnt[ns] += cnt[s]
    out["shortest_routes"] = sum(cnt[s] for s in clears if depth[s] == L)
    # 최단+2 안에 깨지는 서로 다른 끝 상태(감정·남은 오브젝트가 다른 클리어)
    out["clear_variants_le_L2"] = len({(s[2], s[6], s[7]) for s in clears if depth[s] <= L + 2})

    # ── 소프트락: 살아 있는데 다시는 클리어에 못 닿는 상태
    rev = defaultdict(list)
    for s, nx in succ.items():
        for _, ns in nx:
            rev[ns].append(s)
    good = set(clears)
    q = deque(clears)
    while q:
        s = q.popleft()
        for p in rev[s]:
            if p not in good:
                good.add(p)
                q.append(p)
    live = [s for s in depth if not (s[3] or s[4] or s[5])]
    soft = [s for s in live if s not in good]
    out["live"] = len(live)
    if truncated:   # 펼치지 못한 상태가 '막힘'으로 잘못 세지므로 판정하지 않는다
        soft = [s for s in soft if succ.get(s)]
        out["softlock"] = out["softlock_pct"] = None
    else:
        out["softlock"] = len(soft)
        out["softlock_pct"] = round(100 * len(soft) / max(1, len(live)))
    out["softlock_earliest"] = min((depth[s] for s in soft), default=None)
    # 최단 해답 위의 각 상태에서 '한 수 잘못 두면 바로 소프트락'인 갈림길 수
    s = start
    traps_on_path = 0
    for k in keys:
        if any(ns not in good and not (ns[3] or ns[4]) for _, ns in succ[s]):
            traps_on_path += 1
        s = dict(succ[s])[k]
    out["softlock_branches_on_path"] = traps_on_path

    # ── 감정
    out["clear_emotions"] = sorted({TIER_NAME[TIER(s[2])] for s in clears})
    out["required_emotions"] = [TIER_NAME[t] for t in (3, 2, 1)
                                if not reachable_without(start, succ, lambda st, t=t: TIER(st[2]) == t)]
    path_tiers = []
    s = start
    for k in [None] + keys:
        if k:
            s = dict(succ[s])[k]
        t = TIER_NAME[TIER(s[2])]
        if not path_tiers or path_tiers[-1] != t:
            path_tiers.append(t)
    out["solution_emotions"] = path_tiers

    # ── 오브젝트별 쓰임
    touched = trace_usage(g, keys)
    ents = []
    walls_decor = 0
    walls_total = 0
    for i, e in enumerate(raw["entities"]):
        t = e["obj_type"]
        if t in ("player", "clear"):
            continue
        mod = copy.deepcopy(raw)
        del mod["entities"][i]
        if t == "wall":
            walls_total += 1
            Lm = shortest_len(mod)
            if Lm == L:
                walls_decor += 1
            continue
        Lm = shortest_len(mod)
        if Lm is None:
            eff = "필수"
        elif Lm == "cap":
            eff = "판정 불가(상태 너무 많음)"
        elif Lm < L:
            eff = f"빼면 {L - Lm}수 짧아짐"
        elif Lm > L:
            eff = f"빼면 {Lm - L}수 길어짐(지름길)"
        else:
            eff = "빼도 최단 그대로"
        ents.append({"ent": ent_label(e), "type": t, "used": sorted(touched.get(i, ())), "effect": eff})
    out["entities"] = ents
    out["walls"] = {"total": walls_total, "decor": walls_decor}
    return out


def fmt(r):
    lines = [f"## {r['stage']} 「{r['name']}」 {r['size']}"]
    if r.get("truncated"):
        lines.append(f"- ⚠ 상태 {CAP:,}개에서 탐색 중단 — 아래 수치는 일부만 본 것")
    if not r["solvable"]:
        lines.append(f"- ✗ 클리어 불가 (탐색 상태 {r['states']:,}, 사망 {r['dead']}, 낙하 {r['fallen']})")
        pl = r.get("plates", {})
        if pl.get("total"):
            lines.append(f"- 발판 {pl['total']}개 중 동시에 최대 {pl['max_together']}개 눌림 "
                         f"(플레이어 빼고 돌·물체로만 {pl['max_by_objects']}개)"
                         + (f" · 한 번도 안 눌리는 발판 {pl['never_pressed']}" if pl["never_pressed"] else ""))
        lines.append(f"- 실타래 칸에 서 볼 수 {'있음' if r.get('goal_cell_reached') else '없음 (길 자체가 없다)'}")
        if r["fix_by_removal"]:
            lines.append("- 하나만 빼면 깨지는 오브젝트: " + ", ".join(f"{n} → {L}수" for n, L in r["fix_by_removal"]))
        else:
            lines.append("- 오브젝트 하나를 빼는 것으로는 깨지지 않는다")
        if r["unvisited_floor"]:
            lines.append(f"- 한 번도 못 밟는 바닥: {r['unvisited_floor']}")
        return "\n".join(lines)
    lines.append(f"- 최단 {r['shortest']}수 `{r['solution']}` · 상태 {r['states']:,} · "
                 f"최단 수순 {r['shortest_routes']:,}가지 · 최단+2 안의 서로 다른 클리어 {r['clear_variants_le_L2']}")
    lines.append(f"- 감정: 해답 {' → '.join(r['solution_emotions'])} · 꼭 거침 {r['required_emotions']} · 클리어 때 {r['clear_emotions']}")
    sl = "판정 안 함(탐색 중단)" if r["softlock_pct"] is None else f"{r['softlock_pct']}%"
    lines.append(f"- 실패: 사망 {r['dead']} · 낙하 {r['fallen']} · 소프트락 {sl} "
                 f"(가장 빠른 {r['softlock_earliest']}수, 해답 위 한 수 실수로 막히는 갈림길 {r['softlock_branches_on_path']}곳)")
    if r["unvisited_floor"]:
        lines.append(f"- 한 번도 못 밟는 바닥: {r['unvisited_floor']}")
    for e in r["entities"]:
        used = ",".join(e["used"]) if e["used"] else "해답에서 안 건드림"
        lines.append(f"  - {e['ent']}: {e['effect']} / {used}")
    w = r["walls"]
    if w["total"]:
        lines.append(f"  - 벽 {w['total']}개 중 빼도 최단 그대로 {w['decor']}개")
    return "\n".join(lines)


if __name__ == "__main__":
    args = sys.argv[1:]
    jout = None
    if "--cap" in args:
        i = args.index("--cap")
        CAP = int(args[i + 1])
        del args[i:i + 2]
    if "--json" in args:
        i = args.index("--json")
        jout = args[i + 1]
        del args[i:i + 2]
    results = []
    for p in args:
        r = analyze(p)
        results.append(r)
        print(fmt(r), flush=True)
        print()
    if jout:
        json.dump(results, open(jout, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=list)
