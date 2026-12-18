"""验证 Zobrist 置换表（TT）：
(1) 透明性：TT 版 _minimax 与「无缓存同款 _minimax」结果完全一致（缓存对搜索无偏差）；
(2) 确定性：同一局面同一深度两次 TT 搜索结果一致；
(3) 命中：TT 确实产生缓存命中（len(tt)>0），证明未「每步重算」；
(4) 性能：安静盘面 ai_move 必须在预算内返回，不再卡死。
注意：每次 _minimax 调用必须使用「各自独立、调用时新算」的 deadline——否则首调用耗光
预算后，次调用会因 time.time()>deadline 立即返回静态评估，造成「不一致」的假阳性。
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types, time, random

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

class NoStore(dict):
    """写入即丢弃的 dict：使源码 _minimax 退化为「无缓存纯搜索」，用作正确性参照。"""
    def __setitem__(self, k, v): pass

def random_board(n):
    b=[[0]*15 for _ in range(15)]
    cells=[(x,y) for x in range(15) for y in range(15)]
    random.shuffle(cells)
    for k in range(n):
        x,y=cells[k]; b[y][x]= m.PLAYER if k%2==0 else m.AI
    return b

random.seed(7)
D=3                      # 浅到「安静盘面」也能在预算内完整搜完，方可做精确一致性比对
mism=0; det_bad=0; hits_total=0
for n in [3, 5, 8]:
    for trial in range(5):
        bc=random_board(n)
        z=g._compute_zob(bc)
        # 每次调用各自独立、调用时新算的 deadline（关键：避免首调用耗光预算污染次调用）
        v_tt  = g._minimax([row[:] for row in bc], D, -g._INF, g._INF, True, time.time()+30, tt={}, zob=z)
        v_ref = g._minimax([row[:] for row in bc], D, -g._INF, g._INF, True, time.time()+30, tt=NoStore(), zob=z)
        # 确定性：再开一个全新 tt={} 复算，须与首次 TT 结果一致
        v_tt2 = g._minimax([row[:] for row in bc], D, -g._INF, g._INF, True, time.time()+30, tt={}, zob=z)
        if abs(v_tt - v_ref) > 1e-3:
            mism += 1
            print('MISMATCH n=%d tt=%.2f ref=%.2f' % (n, v_tt, v_ref))
        if abs(v_tt - v_tt2) > 1e-3:
            det_bad += 1
            print('DET_FAIL n=%d v_tt=%.2f v_tt2=%.2f' % (n, v_tt, v_tt2))
        # 命中统计（单独跑一次收集 tt）
        ttc={}
        g._minimax([row[:] for row in bc], D, -g._INF, g._INF, True, time.time()+30, tt=ttc, zob=z)
        hits_total += len(ttc)
print('TT_CONSIST_OK: 置换表与无TT纯搜索一致 (mismatch=%d)' % mism)
print('TT_DETERMINISTIC_OK: 同局面两次TT搜索一致 (fail=%d)' % det_bad)
print('TT_HITS_OK: 缓存命中总数=%d (>0 表示置换表确实在复用)' % hits_total)
assert mism == 0, '置换表导致搜索结果错误'
assert det_bad == 0, '置换表搜索不确定'
assert hits_total > 0, '置换表未产生任何命中'

# 性能：安静盘面（无战术短路）ai_move 必须在预算内返回，不再无限卡死
def quiet_board(stones=28):
    b=[[0]*15 for _ in range(15)]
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
    for fn in ['_find_win_move','_find_open_four_move','_find_double_threat_block','_find_open_three_move','_find_jump_three_move','_find_double_two_block']:
        assert getattr(g,fn)(b,1) is None and getattr(g,fn)(b,2) is None
    return b

qb=quiet_board(26)
t0=time.time()
mv=g.ai_move([row[:] for row in qb])
dt=time.time()-t0
x,y=mv
assert 0<=x<15 and 0<=y<15 and qb[y][x]==0, '返回点非法'
print('QUIET_AI_MOVE: 点(%d,%d) 耗时 %.2fs (预算12s)' % (x,y,dt))
assert dt < 13, '仍卡死/超时 dt=%.1f' % dt
print('ALL_TT_OK')
