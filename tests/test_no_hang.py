"""
回归测试：AI 必须在有限时间内返回落子（不卡死）。
背景：曾把大师/困难档时限设为极大值且无迭代加深，导致无战术可走的安静局面
下 depth=12 搜索跑满整棵树而永不返回（表现=AI 卡住不动）。
修复后采用「迭代加深 + 充裕但有限的时间预算」，始终返回合法手且耗时受预算约束。
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, time

# ---- 桩 pygame ----
pygame = types.ModuleType('pygame')
pygame.QUIT = 256; pygame.MOUSEBUTTONDOWN = 5; pygame.USEREVENT = 24
class _F:
    def __init__(self, *a, **k): pass
    def render(self, t, *a, **k): return types.SimpleNamespace(get_width=lambda: len(t) * 9, get_height=lambda: 16)
pygame.font = types.SimpleNamespace(SysFont=lambda *a, **k: _F(), init=lambda: None)
pygame.time = types.SimpleNamespace(get_ticks=lambda: 1000, Clock=lambda: types.SimpleNamespace(tick=lambda x: None, get_time=lambda: 0), set_timer=lambda *a, **k: None)
pygame.display = types.SimpleNamespace(set_mode=lambda *a, **k: types.SimpleNamespace(blit=lambda *a, **k: None, fill=lambda *a, **k: None), set_caption=lambda *a, **k: None, update=lambda *a, **k: None, flip=lambda *a, **k: None)
pygame.draw = types.SimpleNamespace(line=lambda *a, **k: None, circle=lambda *a, **k: None, rect=lambda *a, **k: None)
class _S:
    def __init__(self, *a, **k): pass
    def blit(self, *a, **k): pass
    def fill(self, *a, **k): pass
    def get_rect(self, *a, **k): return types.SimpleNamespace(center=(0, 0))
pygame.Surface = _S
pygame.Rect = lambda x, y, w, h: types.SimpleNamespace(x=x, y=y, width=w, height=h)
pygame.init = lambda: None; pygame.quit = lambda: None
pygame.event = types.SimpleNamespace(get=lambda: [])
sys.modules['pygame'] = pygame

import importlib.util
spec = importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def build_quiet():
    """构造无战术短路的安静棋盘（棋子互相远离，不成 3 连）。"""
    b = [[0] * 15 for _ in range(15)]
    def near(x, y):
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < 15 and 0 <= ny < 15 and b[ny][nx]:
                    return True
        return False
    cnt, color = 0, 1
    for y in range(15):
        for x in range(15):
            if not near(x, y) and cnt < 30:
                b[y][x] = color
                color = 3 - color
                cnt += 1
    return b, cnt


# ===== Test 1: 大师档安静棋盘必须在预算内返回，且不卡死 =====
g = m.GomokuGame()
g.ai_difficulty = 3
b, cnt = build_quiet()
# 确认确实无战术短路（否则会触发瞬回，测试不到深度搜索）
for fn in ['_find_win_move', '_find_open_four_move', '_find_double_threat_block',
          '_find_open_three_move', '_find_jump_three_move']:
    assert getattr(g, fn)(b, 1) is None, '玩家侧战术短路未清: ' + fn
    assert getattr(g, fn)(b, 2) is None, 'AI侧战术短路未清: ' + fn

t = time.time()
mv = g.ai_move([row[:] for row in b])
dt = time.time() - t
x, y = mv
assert 0 <= x < 15 and 0 <= y < 15 and b[y][x] == 0, '返回点非法: ' + str(mv)
# 预算 12s，允许少量尾差；若再次卡死会远超此值
assert dt < 20, 'AI 卡死/超时，耗时 %.1fs' % dt
print('NO_HANG_OK: 大师安静棋盘返回 %s，耗时 %.2fs（预算 12s）' % (mv, dt))

# ===== Test 2: 强制连五必须瞬间返回 =====
g2 = m.GomokuGame()
g2.ai_difficulty = 3
bf = [[0] * 15 for _ in range(15)]
bf[7][7], bf[7][8], bf[7][9], bf[7][10] = 2, 2, 2, 2  # AI 横向四连
t = time.time()
mvf = g2.ai_move([row[:] for row in bf])
dtf = time.time() - t
assert mvf in ((6, 7), (11, 7)), '四连补五点错误: ' + str(mvf)
assert dtf < 1.0, '强制局面应瞬间返回，耗时 %.2fs' % dtf
print('FORCED_OK: 四连补五 %s，耗时 %.3fs' % (mvf, dtf))

print('ALL_NO_HANG_TESTS_PASSED')
