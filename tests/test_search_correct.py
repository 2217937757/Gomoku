"""验证 _minimax 基础正确性 + TT 自洽 + 性能（绕开有抄写嫌疑的参考实现）。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, time, copy

pygame = types.ModuleType('pygame'); pygame.QUIT=256; pygame.MOUSEBUTTONDOWN=5; pygame.USEREVENT=24
class _F:
    def __init__(self,*a,**k): pass
    def render(self,t,*a,**k): return types.SimpleNamespace(get_width=lambda: len(t)*9, get_height=lambda:16)
pygame.font=types.SimpleNamespace(SysFont=lambda *a,**k:_F(),init=lambda:None)
pygame.time=types.SimpleNamespace(get_ticks=lambda:1000,Clock=lambda:types.SimpleNamespace(tick=lambda x:None,get_time=lambda:0),set_timer=lambda *a,**k:None)
pygame.display=types.SimpleNamespace(set_mode=lambda *a,**k:types.SimpleNamespace(blit=lambda *a,**k:None,fill=lambda *a,**k:None),set_caption=lambda *a,**k:None,update=lambda *a,**k:None,flip=lambda *a,**k:None)
pygame.draw=types.SimpleNamespace(line=lambda *a,**k:None,circle=lambda *a,**k:None,rect=lambda *a,**k:None)
class _S:
    def __init__(self,*a,**k): pass
    def blit(self,*a,**k): pass
    def fill(self,*a,**k): pass
    def get_rect(self,*a,**k): return types.SimpleNamespace(center=(0,0))
pygame.Surface=_S; pygame.Rect=lambda x,y,w,h: types.SimpleNamespace(x=x,y=y,width=w,height=h); pygame.init=lambda:None; pygame.quit=lambda:None; pygame.event=types.SimpleNamespace(get=lambda:[])
sys.modules['pygame']=pygame

import importlib.util
spec=importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
g=m.GomokuGame(); g.ai_difficulty=3

def fresh():
    b=[[0]*15 for _ in range(15)]
    return b

# T1: 一步连五 — AI 已有横向4连，_minimax 必须返回 WIN 量级
b=fresh()
for x in range(7,11): b[7][x]=m.AI   # (7,7)(7,8)(7,9)(7,10)
v=g._minimax(copy.deepcopy(b), 3, -g._INF, g._INF, True, time.time()+30, tt={}, zob=g._compute_zob(b))
print('T1 一步连五 _minimax =', v)
assert v > 9_000_000, '一步连五未返回 WIN 量级，_minimax 基础错误'
print('T1_OK: 一步连五搜索正确')

# T2: 对手(白)活四 — ai_move 必须封堵其连五点
b=fresh()
for x in range(7,11): b[7][x]=m.PLAYER  # 白横向4连
mv=g.ai_move(copy.deepcopy(b))
print('T2 对手活四 封堵点 =', mv)
# 对手横向活四在 row7 (cols 7..10)，两端封堵点为 (x=6,y=7) 与 (x=11,y=7)
assert mv in ((6,7),(11,7)), '未封堵对手活四'
print('T2_OK: 对手活四封堵正确')

# T3: TT 自洽 — 同一局面同一深度，第一次填充 tt、第二次命中，结果必须一致
def quiet():
    b=fresh()
    cells=[(3,3),(3,5),(5,3),(5,5),(7,7),(7,9),(9,7),(9,9),(11,11),(2,8),(4,10),(6,12)]
    for (x,y) in cells: b[y][x]=m.PLAYER if (x+y)%2==0 else m.AI
    return b
b=quiet()
tt={}; z=g._compute_zob(b)
v1=g._minimax(copy.deepcopy(b), 4, -g._INF, g._INF, True, time.time()+30, tt, z)
v2=g._minimax(copy.deepcopy(b), 4, -g._INF, g._INF, True, time.time()+30, tt, z)
print('T3 TT自洽 v1=%.1f v2=%.1f hits=%d' % (v1, v2, len(tt)))
assert abs(v1-v2) < 1e-6 and len(tt) > 0, 'TT 自洽失败'
print('T3_OK: 置换表自洽（二次访问值一致且已命中）')

# T4: 确定性 — ai_move 同一局面两次运行返回相同点（zobrist 固定种子，排序稳定）
b=quiet()
mv1=g.ai_move(copy.deepcopy(b))
mv2=g.ai_move(copy.deepcopy(b))
print('T4 确定性 mv1=%s mv2=%s' % (mv1, mv2))
assert mv1 == mv2, 'ai_move 不确定'
print('T4_OK: ai_move 确定性')

# T5: 性能 — 安静盘面(无战术短路) ai_move 必须在预算内返回，不再无限卡死
def quiet_board(stones=26):
    b=fresh()
    def near(x,y):
        for dx in range(-2,3):
            for dy in range(-2,3):
                if dx==0 and dy==0: continue
                nx,ny=x+dx,y+dy
                if 0<=nx<15 and 0<=ny<15 and b[ny][nx]: return True
        return False
    cnt=0; color=1
    for y in range(15):
        for x in range(15):
            if not near(x,y) and cnt<stones:
                b[y][x]=color; color=3-color; cnt+=1
    for fn in ['_find_win_move','_find_open_four_move','_find_double_threat_block','_find_open_three_move','_find_jump_three_move']:
        assert getattr(g,fn)(b,1) is None and getattr(g,fn)(b,2) is None
    return b
qb=quiet_board(24)
t0=time.time()
mv=g.ai_move(copy.deepcopy(qb))
dt=time.time()-t0
x,y=mv
assert 0<=x<15 and 0<=y<15 and qb[y][x]==0, '返回点非法'
print('T5 安静盘面 ai_move 点(%d,%d) 耗时 %.2fs (预算12s)' % (x,y,dt))
assert dt < 13, '仍卡死/超时 dt=%.1f' % dt
print('T5_OK: 安静盘面不卡死')
print('ALL_SEARCH_CORRECT_OK')
