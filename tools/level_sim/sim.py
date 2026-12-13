"""
bsk 게임 규칙 시뮬레이터 — GDScript 로직 1:1 이식 (origin/main 기준)

이식 대상:
  Unit.action_dir / action2 / move_to / attack / apply_on_hit
  Player._set_hp (감정 → 이동력/공격력)
  Trap._check_pos, Chili._check_pos / on_hit, Cookie._check_pos
  Wall.on_hit, Obstacle.on_hit, Cocoon.on_hit, Stone.on_hit
  Tile 발판(tile_map 값 2): 가시 아닌 무게가 있으면 눌림, 실타래 밑 발판은 잠금에서 제외
  GridManager.can_pass / has_tile / map_size_in(padding 포함) / enter / step / settle
  StageContext.is_gated / refresh_gate, ClearPortal.active
  EntitySpawner.RANK (스폰 순서 → 스폰 시점 entered 발동)

핵심 규칙 (2025-10 시점 main):
  · 공격 조건에서 blocked가 삭제됨 → remain_atk > 0 이면 항상 공격한다.
    따라서 화남(이동력1/공격력2)은 "걸어가면서 전방 1칸을 1의 힘으로" 때린다.
  · 이동력과 공격력은 둘 다 행동을 시작할 때 정해진다. 걸음 도중 감정이 바뀌면 다음 행동부터 적용
    (평온으로 가시를 밟아 화나도 그 걸음엔 안 때린다 — 2026-12-13 결정).
  · Element.apply_data가 enter_element를 부르므로 스폰 시점에 entered가 발동한다.
  · 누에고치가 하나라도 남아 있거나 발판이 하나라도 안 눌려 있으면 clear 포탈이 비활성.
  · 칠리는 피해가 항상 1이다. 벽은 부서지지 않고, 부서지는 것은 장애물(obstacle)이다.
  · 최대 체력 3: 3 평온(이동 1·공격 1) / 2 화남(이동 1·공격 2) / 1 격노(이동 2·공격 2).
  · 맵 가장자리는 벽이 아니다. 둘레의 padding 칸은 타일 없는 빈 칸이라 넘어가면 떨어진다.
"""
import json, re, sys
from collections import deque

DIRS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}
# EntitySpawner.RANK
RANK = {"trap": 0, "chili": 0, "wall": 1, "hubExit": 10, "worldUnlock": 10, "text": 60, "obstacle": 1, "cookie": 2, "cocoon": 3,
        "worldPortal": 10, "clear": 11, "stone": 20, "goblin": 50, "player": 90}
BLOCKING = {"wall", "obstacle", "cocoon", "stone", "goblin"}
PLATE_TILE = 2   # tile_map 값: 0 구멍, 1 바닥, 2 발판 바닥
# 칠리(Chili.DAMAGE)
CHILI_DAMAGE = 1

# 고블린 순찰 방향 (JSON의 dir 문자 -> 인덱스). 방향은 상태의 일부다.
GOB_DIRS = ["U", "D", "L", "R"]
GOB_REVERSE = {0: 1, 1: 0, 2: 3, 3: 2}


def load(path):
    txt = open(path, encoding="utf-8").read()
    txt = re.sub(r",(\s*[}\]])", r"\1", txt)          # trailing comma
    txt = re.sub(r"//[^\n]*", "", txt)                 # // 주석
    return json.loads(txt)


def sign(v):
    return (v > 0) - (v < 0)


def emo(hp):
    """Player.get_player_emotion — 최대 체력 3: 3 평온 / 2 화남 / 1 격노"""
    return "평온" if hp >= 3 else ("화남" if hp == 2 else "격노")


class Ent:
    __slots__ = ("id", "type", "x", "y", "d")

    def __init__(self, i, d):
        self.id, self.type, self.d = i, d["obj_type"], d
        self.x, self.y = d.get("x", 0), d.get("y", 0)


class Game:
    def __init__(self, raw):
        self.raw = raw
        self.tiles = raw["tile_map"]
        self.h, self.w = len(self.tiles), len(self.tiles[0])
        # MapLoader가 맵 둘레에 padding 칸을 덧붙인다. 그 칸들은 타일이 없는 빈 칸이라
        # 걸어 들어갈 수는 있지만 거기서 멈추면 떨어진다. 막히는 것은 padding 바깥뿐이다.
        self.pad = raw.get("padding", 0)
        # 스폰 순서 = RANK 순 (안정 정렬: 같은 랭크는 JSON 기재 순)
        ents = [Ent(i, d) for i, d in enumerate(raw["entities"])]
        self.ents = sorted(ents, key=lambda e: RANK.get(e.type, 99))
        self.by_id = {e.id: e for e in self.ents}
        self.player = next(e for e in self.ents if e.type == "player")
        self.max_hp = self.player.d.get("mh", 1)
        self.cocoon_ids = [e.id for e in self.ents if e.type == "cocoon"]
        # 발판은 바닥의 속성 (Tile.ID_PLATE = 2)
        self.plates = [(x, y) for y, row in enumerate(self.tiles) for x, v in enumerate(row) if v == PLATE_TILE]
        self.has_clear = any(e.type == "clear" for e in self.ents)
        self.clear_pos = next(((e.x, e.y) for e in self.ents if e.type == "clear"), None)
        self.goblin_ids = [e.id for e in self.ents if e.type == "goblin"]

    def has_tile(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.tiles[y][x] != 0

    def in_grid(self, x, y):
        """GridManager.map_size_in — padding까지 포함한 격자 안인가"""
        p = self.pad
        return -p <= x < self.w + p and -p <= y < self.h + p

    def initial(self):
        """스폰을 실제로 실행해서 초기 상태를 만든다 (스폰 시점 entered 포함)."""
        # Unit._set_hp가 0..max_hp로 자른다
        ctx = Ctx(self, set(), {}, None, None, min(self.player.d.get("ch", self.max_hp), self.max_hp), {})
        for e in self.ents:
            if e.type == "stone":
                ctx.boxes[e.id] = (e.x, e.y)
            elif e.type == "goblin":
                di = GOB_DIRS.index(e.d.get("dir", "R"))
                ctx.gobs[e.id] = (e.x, e.y, di)
            elif e.type == "player":
                ctx.px, ctx.py = e.x, e.y
            ctx.on_enter(("player",) if e.type == "player"
                         else (("box", e.id) if e.type == "stone" else ("ent", e.id)),
                         e.x, e.y)
        return ctx.snapshot()

    def step(self, state, key):
        px, py, hp, dead, fallen, cleared, removed, boxes, gobs = state
        if dead or fallen or cleared:
            return None
        ctx = Ctx(self, set(removed), {b[0]: (b[1], b[2]) for b in boxes}, px, py, hp,
                  {gg[0]: (gg[1], gg[2], gg[3]) for gg in gobs})
        ctx.player_action(DIRS[key])
        ns = ctx.snapshot()
        return None if ns == state else ns

    def step_ex(self, state, key):
        """step과 동일하지만 (새 상태, 이번 턴에 죽은 누에고치 목록)을 반환"""
        px, py, hp, dead, fallen, cleared, removed, boxes, gobs = state
        if dead or fallen or cleared:
            return None, []
        ctx = Ctx(self, set(removed), {b[0]: (b[1], b[2]) for b in boxes}, px, py, hp,
                  {gg[0]: (gg[1], gg[2], gg[3]) for gg in gobs})
        ctx.player_action(DIRS[key])
        ns = ctx.snapshot()
        return (None if ns == state else ns), ctx.kills, ctx.cleared_by


class Ctx:
    def __init__(self, g, removed, boxes, px, py, hp, gobs=None):
        self.g, self.removed, self.boxes = g, removed, boxes
        self.gobs = gobs if gobs is not None else {}
        self.px, self.py, self.hp = px, py, hp
        self.dead = self.fallen = self.cleared = False
        self.kills = []          # (cocoon_id, 가해자) — 검증용
        self.cleared_by = None   # 포탈을 밟은 주체 ('player' / 'box')

    def snapshot(self):
        boxes = tuple(sorted((i, p[0], p[1]) for i, p in self.boxes.items()))
        gobs = tuple(sorted((i, v[0], v[1], v[2]) for i, v in self.gobs.items()))
        return (self.px, self.py, self.hp, self.dead, self.fallen,
                self.cleared, frozenset(self.removed), boxes, gobs)

    # ── 감정 (Player._set_hp)
    def atk_pow(self):
        return 1 if self.hp >= 3 else 2

    def move_speed(self):
        return 2 if self.hp <= 1 else 1

    # ── 클리어 게이트 (StageContext): 누에고치 전멸 + 발판 전부 눌림
    # 실타래 밑 발판은 잠금 계산에서 뺀다(StageContext._plate_satisfied) — 실타래가 켜져야
    # 눌리는 발판을 조건에 넣으면 서로를 기다려 영원히 안 켜진다.
    def portal_active(self):
        return all(cid in self.removed for cid in self.g.cocoon_ids) \
            and all(self.plate_pressed(x, y) for x, y in self.g.plates if (x, y) != self.g.clear_pos)

    ## 발판 칸에 무게가 있는가 (Tile.plate_has_weight, 실타래 제외).
    ## 무게 = 가시가 아닌 개체 — 플레이어·돌·고블린·벽·장애물·고치·칠리·쿠키·포탈 등.
    ## 지나가는 중인 개체는 이 검사가 불리는 순간(정착·파괴 직후)엔 이미 다른 칸에 있다.
    def plate_pressed(self, x, y):
        if (self.px, self.py) == (x, y) and not self.dead and not self.fallen:
            return True
        for e in self.g.ents:
            if e.id in self.removed or e.type in ("trap", "clear", "player", "text"):
                continue
            if self.pos_of(e) == (x, y):
                return True
        return False

    # ── 셀 조회
    def pos_of(self, e):
        if e.type == "stone":
            return self.boxes.get(e.id)
        if e.type == "goblin":
            gv = self.gobs.get(e.id)
            return None if gv is None else (gv[0], gv[1])
        return (e.x, e.y)

    def ents_at(self, x, y, mover):
        out = []
        for e in self.g.ents:
            if e.id in self.removed or e.type == "player":
                continue
            if self.pos_of(e) == (x, y):
                out.append(e)
        if mover != "player" and (self.px, self.py) == (x, y) \
                and not self.dead and not self.fallen:
            out.append("PLAYER")
        return out

    def blocked(self, x, y, mover):
        if not self.g.in_grid(x, y):
            return True
        for e in self.ents_at(x, y, mover):
            if e == "PLAYER" or e.type in BLOCKING:
                return True
        return False

    # ── element_entered
    def on_enter(self, who, x, y):
        for e in list(self.ents_at(x, y, who[0])):
            if e == "PLAYER" or e.id in self.removed:
                continue
            if who[0] == "ent" and e.id == who[1]:
                continue                       # 자기 자신에게는 발동 안 함
            if e.type in ("trap", "chili"):
                dmg = CHILI_DAMAGE if e.type == "chili" else e.d.get("atk", 0)
                if who[0] == "player":
                    self.damage_player(dmg)
                elif who[0] == "gob" and dmg >= 1:
                    # 고블린도 hitable이므로 가시·칠리에 맞는다. 체력 1이라 즉사.
                    self.removed.add(who[1])
                    self.gobs.pop(who[1], None)
                # 박스/기타: on_hit → dir=0 → 이동 없음. 칠리만 소모됨
                if e.type == "chili":
                    self.removed.add(e.id)
            elif e.type == "cookie":
                if who[0] == "player":
                    self.hp = min(self.g.max_hp, self.hp + e.d.get("heal", 1))
                self.removed.add(e.id)

    # ── ClearPortal.activate -> _check_occupant
    # 포탈은 settled로만 발동하므로, 플레이어가 포탈 위에 선 채로 마지막 고치를
    # 부수면 settled가 다시 오지 않는다. 활성화 시점에 점유자를 한 번 검사한다.
    def _notify_cocoon_destroyed(self):
        self._gate_check()

    # ── StageContext.refresh_gate → ClearPortal.activate → _check_occupant
    # 고치가 깨지거나 발판이 눌린 순간 포탈이 켜지면, 이미 포탈 위에 선 플레이어는 바로 클리어.
    def _gate_check(self):
        if self.cleared or not self.portal_active():
            return
        if self.dead or self.fallen:
            return
        for e in self.g.ents:
            if e.type == "clear" and (e.x, e.y) == (self.px, self.py):
                self.cleared = True
                self.cleared_by = "player"

    # ── element_settled (포탈)
    def on_settle(self, who, x, y):
        # 발판 위에 멈췄다 → 게이트가 열렸을 수 있다 (Tile._on_plate_cell_event)
        if (x, y) in self.g.plates:
            self._gate_check()
        # Portal._check_pos는 플레이어만 발동시킨다 (돌/고블린은 밟아도 무반응)
        if who[0] != "player":
            return
        for e in self.ents_at(x, y, who[0]):
            if e == "PLAYER":
                continue
            if e.type == "clear" and self.portal_active():
                self.cleared = True
                self.cleared_by = who[0]
            elif e.type == "worldPortal":
                self.cleared = True
                self.cleared_by = who[0]

    def damage_player(self, dmg):
        self.hp -= dmg
        if self.hp <= 0:
            self.hp = 0
            self.dead = True

    # ── Unit.move_to
    def move_to(self, who, d, spd):
        dx, dy = d
        moved, blocked = 0, False
        remain = spd
        while remain > 0:
            cx, cy = (self.px, self.py) if who[0] == "player" else self.boxes[who[1]]
            tx, ty = cx + dx, cy + dy
            if self.blocked(tx, ty, who[0]):
                blocked = True
                break
            if who[0] == "player":
                self.px, self.py = tx, ty
            else:
                self.boxes[who[1]] = (tx, ty)
            moved += 1
            remain -= 1
            self.on_enter(who, tx, ty)
        pos = (self.px, self.py) if who[0] == "player" else self.boxes[who[1]]
        if moved > 0:
            self.on_settle(who, *pos)
        return moved, blocked, pos

    # ── Unit.attack
    def attack(self, who, power, d, from_pos):
        tx, ty = from_pos[0] + d[0], from_pos[1] + d[1]
        for e in list(self.ents_at(tx, ty, who[0])):
            if e == "PLAYER":
                self.damage_player(power)
                continue
            if e.id in self.removed:
                continue
            if e.type == "wall":
                pass                                  # 부서지지 않는다 (튕김)
            elif e.type == "obstacle":
                if max(1, e.d.get("ma", 1)) <= power:
                    self.removed.add(e.id)
            elif e.type == "cocoon":
                if power >= 1:
                    self.removed.add(e.id)
                    self.kills.append((e.id, who[0]))
                    self._notify_cocoon_destroyed()
            elif e.type == "goblin":
                # 체력 1. 1 이상 맞으면 죽는다. 돌에 치여도 같다.
                if power >= 1:
                    self.removed.add(e.id)
                    self.gobs.pop(e.id, None)
                    self.kills.append((e.id, who[0]))
            elif e.type in ("chili", "cookie"):
                self.removed.add(e.id)                # 때리면 먹지 않고 부서진다 (쿠키는 회복 없이)
            elif e.type == "stone":
                bx, by = self.boxes[e.id]
                bd = (sign(bx - from_pos[0]), sign(by - from_pos[1]))
                if bd != (0, 0) and (bd[0] == 0 or bd[1] == 0):
                    self.act(("box", e.id), bd, power, power)
            # trap: 맞아도 무반응 / plate·clear·worldPortal: hitable = false

    # ── Unit.action2  (blocked 조건 없음!)
    def act(self, who, d, spd, atk):
        # 공격력은 행동을 시작할 때 정해진다 (Unit.action2의 atk_at_start).
        # 걸음 도중 가시·칠리·회복으로 감정이 바뀌어도 이번 행동의 힘은 그대로다.
        moved, blocked, pos = self.move_to(who, d, spd)
        remain = atk - moved
        if remain > 0:
            self.attack(who, remain, d, pos)
        if not self.g.has_tile(*pos):
            if who[0] == "player":
                self.fallen = True
            else:
                self.removed.add(who[1])
                self.boxes.pop(who[1], None)

    def player_action(self, d):
        self.act(("player",), d, self.move_speed(), self.atk_pow())
        self.goblin_turn()

    # ── 고블린 턴 (플레이어 1행동 = 고블린 1행동)
    # 판 전체가 끝났으면 움직이지 않는다.
    def goblin_turn(self):
        if self.dead or self.fallen or self.cleared:
            return
        for gid in self.g.goblin_ids:          # id 순 = 결정적
            if gid not in self.gobs:
                continue
            self._gob_step(gid)
            if self.dead or self.cleared:
                return

    def _gob_step(self, gid):
        gx, gy, di = self.gobs[gid]
        kind = self.g.by_id[gid].d.get("move", "patrol")
        cand = self._gob_chase_dirs(gx, gy) if kind == "chase" else [GOB_DIRS[di]]

        for key in cand:
            dx, dy = DIRS[key]
            tx, ty = gx + dx, gy + dy
            # 플레이어가 그 칸에 있으면 때리고 제자리에 선다
            if (self.px, self.py) == (tx, ty) and not self.dead and not self.fallen:
                self.damage_player(self.g.by_id[gid].d.get("atk", 1))
                return
            if self.blocked(tx, ty, "gob"):
                continue
            # 이동 확정
            self.gobs[gid] = (tx, ty, di)
            self.on_enter(("gob", gid), tx, ty)
            if gid not in self.gobs:
                return                          # 함정 등으로 죽었다
            # 구멍 위에 멈추면 낙하 (돌/플레이어와 같은 규칙)
            if not self.g.has_tile(tx, ty):
                self.removed.add(gid)
                self.gobs.pop(gid, None)
                return
            self.on_settle(("gob", gid), tx, ty)
            return

        # 한 칸도 못 갔다
        if kind != "chase":
            # 순찰형은 방향을 뒤집고 그 턴은 쉰다 (읽기 쉽게)
            self.gobs[gid] = (gx, gy, GOB_REVERSE[di])

    ## 추적형의 방향 우선순위. 거리가 먼 축을 먼저, 동률이면 가로 먼저.
    ## 완전히 결정적이어야 플레이어가 예측할 수 있다.
    def _gob_chase_dirs(self, gx, gy):
        ddx, ddy = self.px - gx, self.py - gy
        hor = ("R" if ddx > 0 else "L") if ddx != 0 else None
        ver = ("D" if ddy > 0 else "U") if ddy != 0 else None
        if abs(ddx) >= abs(ddy):
            order = [hor, ver]
        else:
            order = [ver, hor]
        return [k for k in order if k]


# ─────────────────────────────── 탐색
def solve(path, verbose=True, max_states=400000):
    g = Game(load(path))
    start = g.initial()
    seen, q = {start: None}, deque([start])
    goal = None
    while q:
        s = q.popleft()
        if s[5]:
            goal = s
            break
        if len(seen) > max_states:
            break
        for k in "UDLR":
            ns = g.step(s, k)
            if ns is None or ns in seen:
                continue
            seen[ns] = (s, k)
            q.append(ns)
    if goal is None:
        if verbose:
            print(f"[{path}] ✗ 클리어 불가 — 탐색 상태 {len(seen)}")
        return None
    keys, cur = [], goal
    while seen[cur] is not None:
        prev, k = seen[cur]
        keys.append(k)
        cur = prev
    keys.reverse()
    if verbose:
        print(f"[{path}] ✓ 최단 {len(keys)}수: {' '.join(keys)}  (상태 {len(seen)})")
        replay(g, keys)
    return keys


def replay(g, keys):
    s = g.initial()
    nco = len(g.cocoon_ids)
    def coc(st):
        if not nco:
            return ""
        left = sum(1 for c in g.cocoon_ids if c not in st[6])
        return f" 고치{left}/{nco}" + ("" if left else " [포탈ON]")
    print(f"    시작 ({s[0]},{s[1]}) hp={s[2]} {emo(s[2])}{coc(s)}")
    for k in keys:
        s = g.step(s, k)
        print(f"    {k} → ({s[0]},{s[1]}) hp={s[2]} {emo(s[2])}{coc(s)}"
              f"{' DEAD' if s[3] else ''}{' FALL' if s[4] else ''}"
              f"{' CLEAR' if s[5] else ''}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        solve(p)
