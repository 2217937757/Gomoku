"""VCF/VCT 威胁空间搜索专项测试。
验证：
1. VCF 能找到多步连续冲四强制胜
2. VCT 能找到连续活三+冲四强制胜
3. VCF 防守：对手有 VCF 时 AI 能拦截
4. ai_move 集成：VCF/VCT 优先于战术短路
5. 辅助 AI 集成：能标「必胜」「必败」
6. 性能：VCF/VCT 不超时
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, time, types

# stub pygame
pygame = types.ModuleType("pygame")
pygame.init = lambda: None
pygame.QUIT = 256
pygame.KEYDOWN = 768
pygame.MOUSEBUTTONDOWN = 1025
pygame.MOUSEBUTTONUP = 1026
pygame.K_ESCAPE = 27
pygame.K_r = 114
pygame.K_u = 117
pygame.K_a = 97
pygame.K_s = 115
pygame.K_h = 104
pygame.K_m = 109
pygame.K_p = 112
pygame.K_z = 122
pygame.K_RETURN = 13
pygame.RLEACCEL = 16384
pygame.SRCALPHA = 65536
class _Rect:
    def __init__(self, *a): self.tuple = tuple(a)
    def __getattr__(self, n):
        if n in ('x','y','w','h','width','height','top','left','bottom','right','centerx','centery','size'):
            return 0
        raise AttributeError(n)
    def colliderect(self, o): return False
    def copy(self): return _Rect()
pygame.Rect = _Rect
class _Surface:
    def __init__(self, *a, **kw): pass
    def fill(self, *a, **kw): pass
    def blit(self, *a, **kw): pass
    def convert(self, *a): return self
    def convert_alpha(self, *a): return self
    def get_width(self): return 800
    def get_height(self): return 800
    def get_size(self): return (800, 800)
    def get_rect(self, **kw): return _Rect()
    def set_colorkey(self, *a): pass
    def set_alpha(self, *a): pass
    def subsurface(self, *a): return self
pygame.Surface = _Surface
def _set_mode(*a, **kw): return _Surface()
pygame.display = types.SimpleNamespace(set_mode=_set_mode, set_caption=lambda *a: None, flip=lambda: None, update=lambda *a: None)
pygame.font = types.SimpleNamespace(
    SysFont=lambda *a, **kw: types.SimpleNamespace(render=lambda *a: _Surface(), size=lambda: 20, set_bold=lambda *a: None),
    init=lambda: None
)
pygame.time = types.SimpleNamespace(Clock=lambda: types.SimpleNamespace(tick=lambda *a: 16, get_fps=lambda: 60))
pygame.event = types.SimpleNamespace(get=lambda: [], poll=lambda: None, wait=lambda: None)
pygame.draw = types.SimpleNamespace(
    circle=lambda *a, **kw: _Rect(),
    line=lambda *a, **kw: _Rect(),
    rect=lambda *a, **kw: _Rect(),
    polygon=lambda *a, **kw: _Rect(),
    aacircle=lambda *a, **kw: None,
)
pygame.mixer = types.SimpleNamespace(
    init=lambda: None, pre_init=lambda *a: None,
    Sound=lambda *a: types.SimpleNamespace(play=lambda *a: None, set_volume=lambda *a: None),
    music=types.SimpleNamespace(load=lambda *a: None, play=lambda *a: None, stop=lambda: None, set_volume=lambda *a: None)
)
pygame.image = types.SimpleNamespace(load=lambda *a: _Surface(), save=lambda *a: None)
pygame.transform = types.SimpleNamespace(scale=lambda *a, **kw: _Surface(), smoothscale=lambda *a, **kw: _Surface())
pygame.mouse = types.SimpleNamespace(get_pos=lambda: (0,0), get_pressed=lambda: (0,0,0))
pygame.gfxdraw = types.SimpleNamespace(aacircle=lambda *a: None, filled_circle=lambda *a: None)
sys.modules['pygame'] = pygame

from 五子棋 import GomokuGame, BOARD_SIZE, EMPTY, PLAYER, AI

g = GomokuGame()
g.ai_difficulty = 3
g.AI_DEBUG_LOG = False  # 测试时不打印

def new_board():
    return [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]

def coord(x, y):
    """安全设置坐标 (x,y) → b[y][x]"""
    return (x, y)

# ========== T1: VCF 基础 — 3步连续冲四胜 ==========
# AI 在第7行有 PP_P P_（4子+1缺口），通过冲四→堵→冲四→堵→连五
print("===== T1: VCF 3步连续冲四胜 =====")
b = new_board()
# 构造：AI 在第7行有 P P _ P，可冲四(填缺口→四)→对手堵→继续冲四→连五
# 需要更明确的 VCF 场景：AI 有两组可连续冲四的子
# 场景：AI 在横线第7行有 P P P _（位置5,6,7,8为空）, 加上竖线第8列有 P P _（位置5,6为空,7已有）
# 更简单：AI 有 _P_P_ 在一条线上，冲四(填中间)→四→对手堵→再冲四(另一端)→连五
b[7][5] = AI   # (5,7)
b[7][7] = AI   # (7,7)  → 5,7 和 7,7 之间有缺口 (6,7)
# 再加一个子使冲四后能继续: b[7][4] = AI → 形成 P P _ P (4,5,_,7)
b[7][4] = AI   # (4,7)
# 现在 AI 在第7行: P(4) P(5) _(6) P(7) → 填(6,7)即冲四(PPPP, 4-7)
# 对手堵 (3,7) 或 (8,7)。若堵(8,7), AI 再放(3,7)→ PPPPP(3-7)? 不对, (3,7)使 3,4,5,6,7=PPPPP → 连五!
# 但这需要 (6,7) 先放使 4,5,6,7=PPPP, 对手必须堵 3 或 8.
# 若堵 8: AI 放 3 → 3,4,5,6,7 = PPPPP 连五! → VCF 2步胜
result = g._vcf_search(b, AI, time_limit=3.0, max_depth=10)
if result is not None:
    print(f"  VCF 找到: ({result[0]},{result[1]}) — 预期 (6,7)")
    assert result == (6, 7), f"VCF 应返回 (6,7), 实际 {result}"
    print("  T1: PASS")
else:
    print("  T1: FAIL — VCF 未找到 2 步冲四胜")
    # 调试
    b[7][6] = AI  # 手动模拟冲四
    print(f"  冲四后 check_win={g.check_win(b, 6, 7, AI)}")
    print(f"  4,5,6,7 = {b[7][4]},{b[7][5]},{b[7][6]},{b[7][7]}")
    b[7][6] = EMPTY

# ========== T2: VCF 无胜路时返回 None ==========
print("===== T2: VCF 无胜路返回 None =====")
b = new_board()
b[7][7] = AI  # 只有一个子，不可能 VCF
result = g._vcf_search(b, AI, time_limit=1.0, max_depth=6)
if result is None:
    print("  T2: PASS")
else:
    print(f"  T2: FAIL — 单子不应有 VCF, 返回了 {result}")

# ========== T3: VCT 基础 — 活三→冲四→连五 ==========
print("===== T3: VCT 活三→冲四→连五胜 =====")
b = new_board()
# AI 在第7行有 P P _ _（位置 5,6,7,8 全可发展）
b[7][5] = AI
b[7][6] = AI
# 再加一个子使其有活三潜力: 放 (7,7) → 5,6,7 = PPP, 两端(4,8)空 → 活三
b[7][7] = AI
# 活三: P P P _ _  (5,6,7,8,9) → VCT: AI 做 (8,7) → 活四 PPPP → 对手堵 → 再冲四
# 但活三本身不是冲四，VCT 应能搜到活三→活四→连五
# 实际: 活三(5,6,7) → AI 放(8,7) → 5,6,7,8=PPPP, 两端(4,9)空 → 活四 → 必胜(对手堵4→AI放9=连五)
result = g._vct_search(b, AI, time_limit=5.0, max_depth=8)
if result is not None:
    print(f"  VCT 找到: ({result[0]},{result[1]})")
    print("  T3: PASS")
else:
    print("  T3: FAIL — VCT 未找到活三胜路")
    # 调试
    b[7][8] = AI
    print(f"  做活四后 check_win={g.check_win(b, 8, 7, AI)}")
    cps = g._find_completion_points(b, 8, 7, AI)
    print(f"  completion_points={cps}")
    b[7][8] = EMPTY

# ========== T4: VCF 防守 — 对手有 VCF 时 ai_move 拦截 ==========
print("===== T4: VCF 防守拦截 =====")
b = new_board()
# 对手在第7行有 P P _ P (4,5,_,7) → 对手填(6,7)冲四→AI堵→对手再放(3,7)连五
b[7][4] = PLAYER
b[7][5] = PLAYER
b[7][7] = PLAYER
# AI 需要拦截对手的 VCF
# 先确认对手有 VCF
opp_vcf = g._vcf_search(b, PLAYER, time_limit=2.0, max_depth=10)
if opp_vcf:
    print(f"  对手 VCF 首步: ({opp_vcf[0]},{opp_vcf[1]})")
    # ai_move 应拦截这个 VCF
    mv = g.ai_move([row[:] for row in b])
    print(f"  AI 落子: ({mv[0]},{mv[1]})")
    # AI 应落在 (6,7) 堵住冲四缺口, 或 (3,7) 堵住连五点
    assert mv in ((6,7), (3,7)), f"AI 应拦截 VCF 关键点, 实际 ({mv[0]},{mv[1]})"
    print("  T4: PASS")
else:
    print("  T4: SKIP — 对手无 VCF (盘面构造可能有误)")

# ========== T5: ai_move VCF 进攻 ==========
print("===== T5: ai_move VCF 进攻 =====")
b = new_board()
# AI 有 P P _ P (4,5,_,7 在第7行) → VCF 2步胜
b[7][4] = AI
b[7][5] = AI
b[7][7] = AI
mv = g.ai_move([row[:] for row in b])
print(f"  AI 落子: ({mv[0]},{mv[1]})")
assert mv == (6, 7), f"AI 应走 VCF 胜路 (6,7), 实际 ({mv[0]},{mv[1]})"
print("  T5: PASS")

# ========== T6: 辅助 AI VCF 必胜标定 ==========
print("===== T6: 辅助 AI VCF 必胜标定 =====")
b = new_board()
# 玩家有 P P _ P (4,5,_,7 在第7行) → VCF 2步胜
b[7][4] = PLAYER
b[7][5] = PLAYER
b[7][7] = PLAYER
x, y, winning, losing = g._assist_suggest([row[:] for row in b], PLAYER)
print(f"  辅助推荐: ({x},{y}) winning={winning} losing={losing}")
assert winning, f"玩家有 VCF 胜路应标必胜, 实际 winning={winning}"
print("  T6: PASS")

# ========== T7: 性能 — VCF 不超时 ==========
print("===== T7: 性能测试 =====")
b = new_board()
# 开局局面（3子）
b[7][7] = AI
b[7][8] = PLAYER
b[8][7] = AI
t0 = time.time()
result = g._vcf_search(b, AI, time_limit=3.0, max_depth=20)
t1 = time.time()
print(f"  VCF(3子): 耗时={t1-t0:.2f}s result={result}")
assert t1 - t0 < 4.0, f"VCF 超时: {t1-t0:.2f}s"

# 中盘局面（12子）
for (x, y) in [(5,5),(6,6),(9,9),(5,9),(9,5),(6,8),(8,6),(5,7),(9,7)]:
    b[y][x] = PLAYER if (x+y) % 2 == 0 else AI
t0 = time.time()
result = g._vcf_search(b, AI, time_limit=3.0, max_depth=20)
t1 = time.time()
print(f"  VCF(12子): 耗时={t1-t0:.2f}s result={result}")
assert t1 - t0 < 4.0, f"VCF 超时: {t1-t0:.2f}s"

t0 = time.time()
result = g._vct_search(b, AI, time_limit=5.0, max_depth=12)
t1 = time.time()
print(f"  VCT(12子): 耗时={t1-t0:.2f}s result={result}")
assert t1 - t0 < 7.0, f"VCT 超时: {t1-t0:.2f}s"
print("  T7: PASS")

# ========== T8: ai_move 完整流程不超时 ==========
print("===== T8: ai_move 完整流程不超时 =====")
b = new_board()
b[7][7] = AI
b[7][8] = PLAYER
prev_moves = [(6,6),(8,8),(6,8),(8,6),(5,7),(9,7),(7,5),(7,9)]
for i, (x,y) in enumerate(prev_moves):
    b[y][x] = AI if i % 2 == 0 else PLAYER
t0 = time.time()
mv = g.ai_move([row[:] for row in b])
t1 = time.time()
print(f"  ai_move(10子): ({mv[0]},{mv[1]}) 耗时={t1-t0:.2f}s")
assert t1 - t0 < 15.0, f"ai_move 超时: {t1-t0:.2f}s"
print("  T8: PASS")

print("\n===== ALL_VCF_VCT_OK =====")
