"""验证大师AI战术层：活四/活三攻防检测 + 复盘原败局"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, time

pygame_stub = types.ModuleType('pygame')
pygame_stub.init = lambda *a,**k: None
pygame_stub.quit = lambda *a,**k: None
class _S:
    def __init__(s,*a,**k): pass
    def fill(s,*a,**k): pass
    def blit(s,*a,**k): pass
    def get_rect(s,*a,**k): return type('R',(),{'center':(0,0),'inflate':lambda*x,y:(0,0)})()
    def get_width(s): return 800
    def get_height(s): return 700
class _C:
    def tick(s,*a): return 16
    def get_fps(s): return 60
pygame_stub.Surface=_S
pygame_stub.display=types.SimpleNamespace(set_mode=lambda*a,**k:None,set_caption=lambda*a,**k:None)
pygame_stub.time=types.SimpleNamespace(get_ticks=lambda:0,Clock=_C,set_timer=lambda*a,**k:None)
pygame_stub.event=types.SimpleNamespace(get=lambda:[])
pygame_stub.draw=types.SimpleNamespace(rect=lambda*a,**k:None,circle=lambda*a,**k:None,line=lambda*a,**k:None)
pygame_stub.key=types.SimpleNamespace(get_pressed=lambda:[False]*512)
pygame_stub.mouse=types.SimpleNamespace(get_pos=lambda:(0,0),get_pressed=lambda:(False,False,False))
_F=type('F',(),{
    '__init__':lambda s,*a,**k:None,
    'render':lambda s,*a,**k:type('R',(),{'get_rect':lambda*a,**k:type('R',(),{'center':(0,0),'inflate':lambda*x,y:(0,0)})(),'blit':lambda*a,**k:None})(),
    'size':lambda s:(24,24),
    'SysFont':classmethod(lambda cls,name,size,*a,**k:cls()),
    'init':lambda:True,'get_init':lambda:True,
})
pygame_stub.font=_F
pygame_stub.image=types.SimpleNamespace(load=lambda p:_S())
pygame_stub.locals=types.SimpleNamespace(QUIT=256,MOUSEBUTTONDOWN=1,MOUSEBUTTONUP=2,KEYDOWN=2,KEYUP=3,K_ESCAPE=27)
sys.modules['pygame']=pygame_stub

from 五子棋 import GomokuGame, BOARD_SIZE, EMPTY, PLAYER, AI

game = GomokuGame()
game.ai_difficulty = 3  # 大师

def coord(x,y): return f"{chr(65+x)}{y+1}"

# === 测试1：活四检测（AI应直接造活四）===
print("=== 测试1：AI造活四 ===")
b1 = [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]
# AI 三连：H8-H9-H10 (col7, row7-9 竖线)，两端 H7/H11 空 → 走 H7 或 H11 成活四
for (x,y) in [(7,7),(7,8),(7,9)]:
    b1[y][x] = AI
of_move = game._find_open_four_move(b1, AI)
print(f"  AI 活四着法: {coord(*of_move) if of_move else None} (期望 H7 或 H11)")
assert of_move in [(7,6),(7,10)], f"FAIL: {of_move}"

# === 测试2：活三检测（堵对手活三）===
print("=== 测试2：堵对手活三 ===")
b2 = [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]
# 玩家三连 H8-H9-H10 竖线，两端 H7/H11 空 → 活三
for (x,y) in [(7,7),(7,8),(7,9)]:
    b2[y][x] = PLAYER
ot_move = game._find_open_three_move(b2, PLAYER)
print(f"  堵活三着法: {coord(*ot_move) if ot_move else None} (期望 H7 或 H11)")
assert ot_move in [(7,6),(7,10)], f"FAIL: {ot_move}"

# === 测试3：复盘原败局 - 第14步AI应怎么走 ===
print("\n=== 测试3：复盘原败局（大师档第14步前）===")
# 复现前13步
moves = [
    ('H',8,PLAYER),('I',7,AI),('I',9,PLAYER),('G',7,AI),('H',7,PLAYER),
    ('H',6,AI),('H',9,PLAYER),('G',5,AI),('J',8,PLAYER),('F',4,AI),
    ('E',3,PLAYER),('G',6,AI),('H',10,PLAYER),  # 第13步玩家H10
]
b3 = [[EMPTY]*BOARD_SIZE for _ in range(BOARD_SIZE)]
for cs,r,p in moves:
    b3[r-1][ord(cs)-65] = p

# 战术层检测
ai_win = game._find_win_move(b3, AI)
ai_of = game._find_open_four_move(b3, AI)
pl_win = game._find_win_move(b3, PLAYER)
pl_of = game._find_open_four_move(b3, PLAYER)
pl_ot = game._find_open_three_move(b3, PLAYER)

print(f"  AI能连五: {coord(*ai_win) if ai_win else None}")
print(f"  AI能活四: {coord(*ai_of) if ai_of else None}")
print(f"  玩家能连五(需堵): {coord(*pl_win) if pl_win else None}")
print(f"  玩家能活四(需堵): {coord(*pl_of) if pl_of else None}")
print(f"  玩家活三(需堵): {coord(*pl_ot) if pl_ot else None}")

# 实际ai_move在战术层的决策
t0 = time.time()
ai_decision = game.ai_move([row[:] for row in b3])
dt = time.time() - t0
print(f"  ai_move 决策: {coord(*ai_decision)} (耗时 {dt:.2f}s)")

# 验证：玩家同时有冲四(H11)和活三(斜线)。战术层必堵冲四H11（立即连五）
# 所以 ai_move 应返回 H11 = (7,10)
print(f"  预期堵冲四: H11 = {coord(7,10)}")
print(f"  {'✅ 正确堵冲四(必走)' if ai_decision == (7,10) else '⚠️ 走了别的: '+coord(*ai_decision)}")

print("\n全部战术层测试完成")
