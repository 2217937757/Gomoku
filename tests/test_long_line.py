"""长线识别阈值降低 + 竖线专项加权 验证测试。
验证：
1. 3 颗同色子在一条线上 → 整线分割加成触发（旧阈值 4 不触发，新阈值 3 触发）
2. 竖线长线威胁 > 横线长线威胁（同样子数，竖线额外 ×1.5）
3. 2 颗子不触发分割（阈值边界）
4. 通道聚合阈值降至 2 子
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types
pygame = types.ModuleType("pygame")
pygame.init = lambda: None
pygame.QUIT = 256; pygame.KEYDOWN = 768; pygame.MOUSEBUTTONDOWN = 1025
pygame.MOUSEBUTTONUP = 1026; pygame.K_ESCAPE = 27; pygame.K_r = 114
pygame.K_u = 117; pygame.K_a = 97; pygame.K_s = 115; pygame.K_h = 104
pygame.K_m = 109; pygame.K_p = 112; pygame.K_z = 122; pygame.K_RETURN = 13
pygame.RLEACCEL = 16384; pygame.SRCALPHA = 65536
class _R:
    def __init__(s,*a): pass
    def __getattr__(s,n): return 0
    def colliderect(s,o): return False
    def copy(s): return _R()
pygame.Rect = _R
class _S:
    def __init__(s,*a,**k): pass
    def fill(s,*a,**k): pass
    def blit(s,*a,**k): pass
    def convert(s,*a): return s
    def convert_alpha(s,*a): return s
    def get_width(s): return 800
    def get_height(s): return 800
    def get_size(s): return (800,800)
    def get_rect(s,**k): return _R()
    def set_colorkey(s,*a): pass
    def set_alpha(s,*a): pass
    def subsurface(s,*a): return s
pygame.Surface = _S
pygame.display = types.SimpleNamespace(set_mode=lambda *a,**k:_S(), set_caption=lambda *a:None, flip=lambda:None, update=lambda *a:None)
pygame.font = types.SimpleNamespace(SysFont=lambda *a,**k:types.SimpleNamespace(render=lambda *a:_S(),size=lambda:20,set_bold=lambda *a:None), init=lambda:None)
pygame.time = types.SimpleNamespace(Clock=lambda:types.SimpleNamespace(tick=lambda *a:16,get_fps=lambda:60))
pygame.event = types.SimpleNamespace(get=lambda:[],poll=lambda:None,wait=lambda:None)
pygame.draw = types.SimpleNamespace(circle=lambda *a,**k:_R(),line=lambda *a,**k:_R(),rect=lambda *a,**k:_R(),polygon=lambda *a,**k:_R(),aacircle=lambda *a:None)
pygame.mixer = types.SimpleNamespace(init=lambda:None,pre_init=lambda *a:None,Sound=lambda *a:types.SimpleNamespace(play=lambda *a:None,set_volume=lambda *a:None),music=types.SimpleNamespace(load=lambda *a:None,play=lambda *a:None,stop=lambda:None,set_volume=lambda *a:None))
pygame.image = types.SimpleNamespace(load=lambda *a:_S(),save=lambda *a:None)
pygame.transform = types.SimpleNamespace(scale=lambda *a,**k:_S(),smoothscale=lambda *a,**k:_S())
pygame.mouse = types.SimpleNamespace(get_pos=lambda:(0,0),get_pressed=lambda:(0,0,0))
pygame.gfxdraw = types.SimpleNamespace(aacircle=lambda *a:None,filled_circle=lambda *a:None)
sys.modules['pygame'] = pygame

from 五子棋 import GomokuGame, BOARD_SIZE, EMPTY, PLAYER, AI

g = GomokuGame()
g.ai_difficulty = 3
g.AI_DEBUG_LOG = False

def new_board():
    return [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]

# ========== T1: 3 子横线触发整线分割（旧阈值 4 不触发）==========
print("===== T1: 3 子横线触发整线分割 =====")
b = new_board()
# 第7行：PLAYER 在 (3,7), (4,7), (7,7)，中间空位 (5,7) 和 (6,7)
b[7][3] = PLAYER; b[7][4] = PLAYER; b[7][7] = PLAYER
# (5,7) 位于两端子之间 → 应触发分割加成
split_mid = g._line_split_bonus(b, 5, 7, PLAYER)
print(f"  3子横线中间缺口 (5,7): split={split_mid:.0f}")
assert split_mid > 0, f"3 子应触发整线分割，实际 split={split_mid}"
print("  T1: PASS")

# ========== T2: 2 子不触发（阈值边界）==========
print("===== T2: 2 子不触发整线分割 =====")
b = new_board()
b[7][3] = PLAYER; b[7][7] = PLAYER
split_2 = g._line_split_bonus(b, 5, 7, PLAYER)
print(f"  2子横线中间 (5,7): split={split_2:.0f}")
assert split_2 == 0, f"2 子不应触发，实际 split={split_2}"
print("  T2: PASS")

# ========== T3: 竖线额外加权（同样 3 子，竖线 > 横线）==========
print("===== T3: 竖线专项加权 =====")
# 横线 3 子
b_h = new_board()
b_h[7][3] = PLAYER; b_h[7][5] = PLAYER; b_h[7][7] = PLAYER
split_h = g._line_split_bonus(b_h, 6, 7, PLAYER)  # (6,7) 在两端子之间

# 竖线 3 子（同样布局但竖向）
b_v = new_board()
b_v[3][7] = PLAYER; b_v[5][7] = PLAYER; b_v[7][7] = PLAYER
split_v = g._line_split_bonus(b_v, 7, 6, PLAYER)  # (7,6) 在两端子之间

print(f"  横线 3 子中间缺口: split={split_h:.0f}")
print(f"  竖线 3 子中间缺口: split={split_v:.0f}")
assert split_v > split_h, f"竖线应 > 横线（×1.5），实际 竖={split_v} 横={split_h}"
assert abs(split_v / split_h - 1.5) < 0.01, f"竖线应为横线 1.5 倍，实际比值={split_v/split_h}"
print(f"  竖线/横线比值 = {split_v/split_h:.2f} (预期 1.5)")
print("  T3: PASS")

# ========== T4: 通道聚合阈值降至 2 子 ==========
print("===== T4: 通道聚合 2 子触发 =====")
# 2 子长通道 → (2-1)*300 = 300
line_2 = [EMPTY, AI, EMPTY, EMPTY, AI, EMPTY, EMPTY]
bonus_2 = g._line_corridor_bonus(line_2, AI)
print(f"  2 子通道: bonus={bonus_2:.0f}")
assert bonus_2 == 300, f"2 子应触发通道聚合 = 300，实际 {bonus_2}"

# 1 子不触发
line_1 = [EMPTY, AI, EMPTY, EMPTY, EMPTY, EMPTY, EMPTY]
bonus_1 = g._line_corridor_bonus(line_1, AI)
print(f"  1 子通道: bonus={bonus_1:.0f}")
assert bonus_1 == 0, f"1 子不应触发，实际 {bonus_1}"
print("  T4: PASS")

# ========== T5: 竖线通道聚合额外加权 ==========
print("===== T5: 竖线通道聚合加权 =====")
line_3 = [EMPTY, AI, AI, EMPTY, EMPTY, AI, EMPTY, EMPTY]
bonus_h = g._line_corridor_bonus(line_3, AI, is_vertical=False)
bonus_v = g._line_corridor_bonus(line_3, AI, is_vertical=True)
print(f"  横线 3 子通道: bonus={bonus_h:.0f}")
print(f"  竖线 3 子通道: bonus={bonus_v:.0f}")
assert bonus_v == bonus_h * 1.5, f"竖线应为横线 1.5 倍，实际 竖={bonus_v} 横={bonus_h}"
print("  T5: PASS")

# ========== T6: 实战 — AI 对 3 子长线中段卡位 ==========
print("===== T6: 实战 3 子长线中段卡位 =====")
b = new_board()
# 对手在第 5 列竖线有 3 子：(5,3), (5,5), (5,7)
b[3][5] = PLAYER; b[5][5] = PLAYER; b[7][5] = PLAYER
# AI 有一个子在附近
b[6][6] = AI
# AI 应在竖线中段（(5,4) 或 (5,6)）卡位，而非远离
mv = g.ai_move([row[:] for row in b])
print(f"  AI 落子: ({mv[0]},{mv[1]})")
# 检查落子是否在竖线附近（第5列附近）
dist_to_line = abs(mv[0] - 5)
assert dist_to_line <= 1, f"AI 应在长线中段卡位，实际落子 ({mv[0]},{mv[1]}) 离竖线太远"
print("  T6: PASS")

print("\n===== ALL_LONG_LINE_OK =====")
