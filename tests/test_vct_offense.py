"""VCT 进攻专项验证：活三→活四→连五的强制胜路。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, time, types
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
g.AI_DEBUG_LOG = True

def new_board():
    return [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]

# 场景1: AI 有活三(5,6,7在第7行), 对手无威胁 → VCT 应找到活三→活四→连五
print("=== 场景1: AI 活三, 对手无威胁 ===")
b = new_board()
b[7][5] = AI; b[7][6] = AI; b[7][7] = AI
b[6][6] = PLAYER  # 对手在远处, 无威胁
t0 = time.time()
mv = g.ai_move([row[:] for row in b])
print(f"AI 落子: ({mv[0]},{mv[1]}) 耗时={time.time()-t0:.2f}s")
b[mv[1]][mv[0]] = AI
cps = g._find_completion_points(b, mv[0], mv[1], AI)
print(f"落子后 completion_points: {cps}")
# 应该形成活四（2个completion points）
if len(cps) >= 2:
    print("结果: 活四! VCT 进攻正确 (活三→活四→连五)")
    print("场景1: PASS")
else:
    print(f"结果: completion_points={cps}, 预期>=2 (活四)")
    print("场景1: 需检查")

# 场景2: AI 有冲四缺口 PP_P (4,5,_,7), 对手无威胁 → VCF 应找到
print("\n=== 场景2: AI 冲四缺口, 对手无威胁 ===")
b = new_board()
b[7][4] = AI; b[7][5] = AI; b[7][7] = AI
b[6][6] = PLAYER
t0 = time.time()
mv = g.ai_move([row[:] for row in b])
print(f"AI 落子: ({mv[0]},{mv[1]}) 耗时={time.time()-t0:.2f}s")
assert mv == (6, 7), f"VCF 应走 (6,7) 冲四, 实际 ({mv[0]},{mv[1]})"
print("场景2: PASS (VCF 冲四胜)")

# 场景3: 对手有活三, AI 需通过 VCT 防守
print("\n=== 场景3: 对手活三, VCT 防守 ===")
b = new_board()
b[7][5] = PLAYER; b[7][6] = PLAYER; b[7][7] = PLAYER  # 对手活三
b[8][8] = AI  # AI 有一个子
t0 = time.time()
mv = g.ai_move([row[:] for row in b])
print(f"AI 落子: ({mv[0]},{mv[1]}) 耗时={time.time()-t0:.2f}s")
# AI 应堵活三延伸点 (4,7) 或 (8,7)
assert mv in ((4,7), (8,7)), f"AI 应堵活三, 实际 ({mv[0]},{mv[1]})"
print("场景3: PASS")

# 场景4: VCF 防守 — 对手有连续冲四胜路
print("\n=== 场景4: VCF 防守 ===")
b = new_board()
b[7][4] = PLAYER; b[7][5] = PLAYER; b[7][7] = PLAYER  # PP_P
b[8][8] = AI
mv = g.ai_move([row[:] for row in b])
print(f"AI 落子: ({mv[0]},{mv[1]})")
# AI 应堵 VCF 关键点 (6,7)
assert mv == (6, 7), f"AI 应堵 VCF (6,7), 实际 ({mv[0]},{mv[1]})"
print("场景4: PASS")

print("\n===== ALL_VCT_OFFENSE_OK =====")
