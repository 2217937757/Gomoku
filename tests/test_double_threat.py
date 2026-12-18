import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# ---- pygame 桩 ----
pygame_stub = types.ModuleType('pygame')
pygame_stub.init = lambda *a, **k: None
pygame_stub.quit = lambda *a, **k: None
class _S:
    def __init__(s, *a, **k): pass
    def fill(s, *a, **k): pass
    def blit(s, *a, **k): pass
    def get_rect(s, *a, **k): return type('R', (), {'center': (0, 0), 'inflate': lambda *x, y: (0, 0)})()
    def get_width(s): return 800
    def get_height(s): return 700
class _C:
    def tick(s, *a): return 16
    def get_fps(s): return 60
pygame_stub.Surface = _S
pygame_stub.display = types.SimpleNamespace(set_mode=lambda *a, **k: None, set_caption=lambda *a, **k: None)
pygame_stub.time = types.SimpleNamespace(get_ticks=lambda: 0, Clock=_C, set_timer=lambda *a, **k: None)
pygame_stub.event = types.SimpleNamespace(get=lambda: [])
pygame_stub.draw = types.SimpleNamespace(rect=lambda *a, **k: None, circle=lambda *a, **k: None, line=lambda *a, **k: None)
pygame_stub.key = types.SimpleNamespace(get_pressed=lambda: [False] * 512)
pygame_stub.mouse = types.SimpleNamespace(get_pos=lambda: (0, 0), get_pressed=lambda: (False, False, False))
pygame_stub.image = types.SimpleNamespace(load=lambda p: _S())
pygame_stub.locals = types.SimpleNamespace(QUIT=256, MOUSEBUTTONDOWN=1, MOUSEBUTTONUP=2, KEYDOWN=2, KEYUP=3, K_ESCAPE=27)
class _Font:
    def __init__(s, *a, **k): pass
    def render(s, *a, **k):
        r = _S(); r.get_rect = lambda *a, **k: type('R', (), {'center': (0, 0), 'inflate': lambda *x, y: (0, 0)})(); return r
    def size(s, *a, **k): return (24, 24)
    SysFont = classmethod(lambda cls, n, sz, *a, **k: cls())
    init = staticmethod(lambda: True)
    get_init = staticmethod(lambda: True)
pygame_stub.font = _Font
sys.modules['pygame'] = pygame_stub

from 五子棋 import GomokuGame, BOARD_SIZE, EMPTY, PLAYER, AI

def coord(x, y):
    return f'{chr(65 + x)}{y + 1}'

g = GomokuGame()
g.ai_difficulty = 2  # 困难

print('测试1：双活三（双三杀）交点防御')
# 玩家在 F6 交点两侧布两条活二：横 E6-G6、竖 F5-F7，落 F6 即成双活三
b = [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]
b[5][4] = PLAYER   # E6
b[5][6] = PLAYER   # G6
b[4][5] = PLAYER   # F5
b[6][5] = PLAYER   # F7
# 确保没有更高优先级威胁
assert g._find_win_move(b, PLAYER) is None, '不应有立即连五'
assert g._find_open_four_move(b, PLAYER) is None, '不应有活四'
dt = g._find_double_threat_block(b, PLAYER)
print(f'  _find_double_threat_block = {coord(*dt) if dt else None}  (期望 F6)')
assert dt == (5, 5), f'FAIL: 期望 (5,5) 实得 {dt}'
mv = g.ai_move([row[:] for row in b])
print(f'  ai_move 决策 = {coord(*mv)}  (期望 F6)')
assert mv == (5, 5), f'FAIL: ai_move 期望 (5,5) 实得 {mv}'
print('  ✅ 双三交点 F6 被正确封堵')

print()
print('测试2：双三由跳型构成（一条连续活二 + 一条跳活二共用交点）')
# 交点 H5：对角 A 需要 F7-G6-H5（连续二），对角 B 需要 H5-I6-J7（连续二）
b2 = [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]
b2[6][5] = PLAYER  # F7 (5,6)
b2[5][6] = PLAYER  # G6 (6,5)
b2[5][8] = PLAYER  # I6 (8,5)
b2[6][9] = PLAYER  # J7 (9,6)
# 此时 H5(7,4) 落子 -> F7-G6-H5 活三 + H5-I6-J7 活三 => 双三
dt2 = g._find_double_threat_block(b2, PLAYER)
print(f'  _find_double_threat_block = {coord(*dt2) if dt2 else None}  (期望 H5)')
assert dt2 == (7, 4), f'FAIL: 期望 (7,4) 实得 {dt2}'
print('  ✅ 跳型双三交点 H5 被正确识别')

print()
print('测试3：普通单活三仍走旧逻辑（无双威胁时不误报）')
b3 = [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]
b3[7][7] = PLAYER  # H8
b3[7][8] = PLAYER  # H9
b3[7][9] = PLAYER  # H10  -> 横向活三 H8-H9-H10，两端 G8/I8 空
dt3 = g._find_double_threat_block(b3, PLAYER)
print(f'  _find_double_threat_block = {dt3}  (期望 None，仅单活三)')
assert dt3 is None, f'FAIL: 单活三不应触发双威胁，实得 {dt3}'
ot = g._find_open_three_move(b3, PLAYER)
print(f'  _find_open_three_move = {coord(*ot) if ot else None}  (期望 G8 或 I8)')
assert ot in [(6, 7), (8, 9)], f'FAIL: {ot}'
print('  ✅ 单活三走旧逻辑，双威胁不误报')

print()
print('全部测试通过 ✅')
