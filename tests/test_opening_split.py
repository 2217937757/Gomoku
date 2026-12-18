"""验证本轮四项针对性优化：
  1. 开局前两手硬编码中心争夺：AI 第 1~2 手只落在天元 5x5 中心区，绝不漂向远端边角。
  2. 整线全局威胁分割：对手同线散布 ≥4 子时，中间缺口获得整线翻倍防守加成，AI 中间分割。
  3. 攻防平衡：无紧急防守时 _offense_boost 提升，进攻手排序权重变大；有威胁时复位为 1.0。
  4. 统一每局初始化：_reset_ai_state 重置运行期参数/缓存，消除对局间参数漂移。
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# --- stub pygame，使 五子棋.py 可在无显示环境导入 ---
pg = types.ModuleType('pygame')
pg.init = lambda: None
pg.quit = lambda: None
class _F:
    def __getattr__(self, n): return lambda *a, **k: types.SimpleNamespace(
        render=lambda *a, **k: types.SimpleNamespace(get_width=lambda: 0, get_height=lambda: 0, get_rect=lambda *a, **k: None),
        size=lambda *a, **k: (0, 0))
pg.font = _F(); pg.draw = _F(); pg.display = _F(); pg.image = _F(); pg.transform = _F()
pg.mixer = _F(); pg.time = _F(); pg.event = _F(); pg.mouse = _F()
pg.Surface = lambda *a, **k: types.SimpleNamespace(fill=lambda *a: None, blit=lambda *a, **k: None,
                                                   get_rect=lambda *a, **k: None, convert_alpha=lambda: None)
pg.Rect = lambda *a, **k: types.SimpleNamespace()
pg.SRCALPHA = 0; pg.QUIT = 0; pg.MOUSEBUTTONDOWN = 0; pg.KEYDOWN = 0; pg.K_r = 0
pg.error = Exception
sys.modules['pygame'] = pg

import importlib.util
spec = importlib.util.spec_from_file_location("wzq", os.path.join(ROOT, '五子棋.py'))
wzq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wzq)

G = wzq.GomokuGame
AI, PLAYER, EMPTY, N = wzq.AI, wzq.PLAYER, wzq.EMPTY, wzq.BOARD_SIZE

def new_board():
    return [[EMPTY] * N for _ in range(N)]

def dist_center(x, y):
    return max(abs(x - 7), abs(y - 7))

# 手动构造实例（跳过 pygame 相关 __init__）
g = G.__new__(G)
g.ai_difficulty = 3
g._reset_ai_state()   # ← 走统一初始化入口
import random as _r
_rng = _r.Random(20240724)
g._zob_table = [[[_rng.getrandbits(64) for _ in range(2)] for _ in range(N)] for _ in range(N)]

ok = True

# ---------- 1. 开局前两手硬编码中心争夺 ----------
# AI 第 1 手：对手先在 (7,7) 落子，AI 只有 0 子 → 触发开局，必在中心 5x5 且贴子
b = new_board()
b[7][7] = PLAYER
mv1 = g.ai_move([row[:] for row in b])
d1 = dist_center(*mv1)
assert d1 <= g.OPENING_CENTER_R, f"开局第1手漂出中心区: {mv1} 距中心 {d1}"
print(f"开局第1手_OK: AI 落子={mv1} 距中心={d1}（<=中心区半径{g.OPENING_CENTER_R}）")

# AI 第 2 手：AI 已有 1 子（中心），对手再落一远角闲子，AI 仍应争中心（<2 子仍在开局期）
b = new_board()
b[7][7] = PLAYER
b[7][8] = AI          # AI 第 1 手
b[0][0] = PLAYER      # 对手落远角
mv2 = g.ai_move([row[:] for row in b])
d2 = dist_center(*mv2)
assert d2 <= g.OPENING_CENTER_R, f"开局第2手被引诱到边角: {mv2} 距中心 {d2}"
print(f"开局第2手_OK: AI 落子={mv2} 距中心={d2}（对手抛远角诱饵，AI 仍守中心）")

# 反证：AI 已有 2 子（超过开局期），不再强制中心，走常规逻辑（不报错即可）
b = new_board()
b[7][7] = PLAYER; b[7][8] = AI; b[8][8] = AI; b[6][6] = PLAYER
mv3 = g.ai_move([row[:] for row in b])
assert mv3 is not None
print(f"开局期结束_OK: AI 已 2 子后走常规逻辑，落子={mv3}")

# ---------- 2. 整线全局威胁分割 ----------
# 对手在第 7 行散布 4 子：x=3,4,6,7（中间 x=5 为缺口，两端 x=2/x=8 为端点）
b = new_board()
for x in (3, 4, 6, 7):
    b[7][x] = PLAYER
mid_gap = g._line_split_bonus(b, 5, 7, PLAYER)   # 中间缺口（两侧都有子）
end_pt  = g._line_split_bonus(b, 8, 7, PLAYER)   # 一端外侧
off_line = g._line_split_bonus(b, 5, 5, PLAYER)  # 不在该威胁线上
assert mid_gap > 0, f"中间缺口未获整线加成: {mid_gap}"
assert mid_gap > end_pt, f"中间分割未高于堵一端: mid={mid_gap} end={end_pt}"
assert off_line == 0, f"无关点误加成: {off_line}"
print(f"整线分割_OK: 中间缺口={mid_gap:.0f} > 堵一端={end_pt:.0f}，线外点={off_line:.0f}")

# 少于 3 子不触发（只有 2 子）
b = new_board()
for x in (3, 6):
    b[7][x] = PLAYER
assert g._line_split_bonus(b, 5, 7, PLAYER) == 0, "2 子不应触发整线分割"
print("整线分割阈值_OK: 同线仅 2 子时不触发（需 >=3 子）")

# ---------- 3. 攻防平衡：进攻加权开关 ----------
# 说明：即时战术层（防守短路 / 进攻做三）会在到达搜索前提前返回；只有「既无对手紧急威胁、
# AI 也无一步做三」的安静盘面才会进入搜索并设定 _offense_boost。故用「散布孤子」盘面构造之。
b = new_board()
b[7][7] = AI; b[3][3] = AI      # 两颗不共线相邻的 AI 孤子 → 无法一步做三
b[11][11] = PLAYER; b[2][12] = PLAYER  # 对手亦为孤子 → 无任何威胁
g._reset_ai_state()
g.ai_move([row[:] for row in b])
assert abs(g._offense_boost - g.OFFENSE_BOOST) < 1e-9, f"安静盘面未提升进攻权重: {g._offense_boost}"
print(f"攻防平衡·安静_OK: 进入搜索的安静盘面 _offense_boost={g._offense_boost}（=OFFENSE_BOOST，主动进攻）")

# _order_key 中进攻加权确实生效：同一进攻点，boost 越大排序值越大
b = new_board()
b[7][7] = AI; b[7][8] = AI
g._offense_boost = 1.0
k_lo = g._order_key(b, 7, 9)
g._offense_boost = g.OFFENSE_BOOST
k_hi = g._order_key(b, 7, 9)
g._offense_boost = 1.0
assert k_hi > k_lo, f"进攻加权未作用于排序: boost1={k_lo:.0f} boost1.5={k_hi:.0f}"
print(f"进攻加权作用_OK: 同点 boost1.0={k_lo:.0f} < boost{g.OFFENSE_BOOST}={k_hi:.0f}")

# ---------- 4. 统一每局初始化：无参数漂移 ----------
# 人为污染运行期状态，_reset_ai_state 后应恢复确定初值
g._internal_cap = 3
g._offense_boost = 99.0
g._eval_cache = {"dirty": 1}
g._reset_ai_state()
assert g._internal_cap == 16 and g._offense_boost == 1.0 and g._eval_cache == {}, \
    f"重置不彻底: cap={g._internal_cap} boost={g._offense_boost} cache={g._eval_cache}"
print("每局重置_OK: _reset_ai_state 恢复 cap=16 / boost=1.0 / cache 清空")

# 决定性：同一盘面，两次「重置 + 求解」结果一致（消除跨局漂移）
b = new_board()
b[7][7] = PLAYER; b[7][8] = AI; b[6][7] = PLAYER; b[8][8] = AI
g._reset_ai_state(); m_a = g.ai_move([row[:] for row in b])
# 故意污染后再重置，模拟「上一盘残留」
g._internal_cap = 2; g._offense_boost = 42.0
g._reset_ai_state(); m_b = g.ai_move([row[:] for row in b])
assert m_a == m_b, f"跨局参数漂移导致结果不一致: {m_a} vs {m_b}"
print(f"跨局一致_OK: 重置后同盘面两次求解一致，落子={m_a}")

print("ALL_OPENING_SPLIT_OK")
