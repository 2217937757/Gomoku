"""用暴力 minimax（无排序、无剪枝）作为独立基准，判断 _minimax 与手写的 no_tt 参考版谁错。"""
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

import importlib.util, copy
spec=importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
g=m.GomokuGame(); g.ai_difficulty=3

def brute(b, depth, is_ai):
    """无剪枝、无排序的纯 minimax 基准。"""
    if depth == 0:
        return g.evaluate_board(b)
    cands = g.gen_candidates(b, 2)
    if not cands:
        return g.evaluate_board(b)
    if is_ai:
        best = -g._INF
        for (x, y) in cands:
            b[y][x] = m.AI
            if g.check_win(b, x, y, m.AI):
                v = g.WIN_SCORE + depth
            else:
                v = brute(b, depth - 1, False)
            b[y][x] = m.EMPTY
            if v > best: best = v
        return best
    else:
        best = g._INF
        for (x, y) in cands:
            b[y][x] = m.PLAYER
            if g.check_win(b, x, y, m.PLAYER):
                v = -g.WIN_SCORE - depth
            else:
                v = brute(b, depth - 1, True)
            b[y][x] = m.EMPTY
            if v < best: best = v
        return best

def no_tt_minimax(b, depth, alpha, beta, is_ai, deadline):
    if depth <= 0 or time.time() > deadline:
        return g.evaluate_board(b)
    cands = g.gen_candidates(b, 2)
    if not cands:
        return g.evaluate_board(b)
    cands.sort(key=lambda mm: g._order_key(b, mm[0], mm[1]), reverse=is_ai)
    if is_ai:
        value = -g._INF
        for (x, y) in cands:
            b[y][x] = m.AI
            if g.check_win(b, x, y, m.AI):
                b[y][x] = m.EMPTY
                return g.WIN_SCORE + depth
            val = no_tt_minimax(b, depth - 1, alpha, beta, False, deadline)
            b[y][x] = m.EMPTY
            if val > value: value = val
            if value > alpha: alpha = value
            if alpha >= beta: break
        return value
    else:
        value = g._INF
        for (x, y) in cands:
            b[y][x] = m.PLAYER
            if g.check_win(b, x, y, m.PLAYER):
                b[y][x] = m.EMPTY
                return -g.WIN_SCORE - depth
            val = no_tt_minimax(b, depth - 1, alpha, beta, True, deadline)
            b[y][x] = m.EMPTY
            if val < value: value = val
            if value < beta: beta = value
            if alpha >= beta: break
        return value

def random_board(n):
    b=[[0]*15 for _ in range(15)]
    cells=[(x,y) for x in range(15) for y in range(15)]
    random.shuffle(cells)
    for k in range(n):
        x,y=cells[k]; b[y][x]= m.PLAYER if k%2==0 else m.AI
    return b

random.seed(7)
D=3
for n in [3, 5]:
    b=random_board(n)
    bb=copy.deepcopy(b)
    vb=brute(bb, D, True)
    vt=g._minimax(copy.deepcopy(b), D, -g._INF, g._INF, True, time.time()+30, tt={}, zob=g._compute_zob(b))
    vr=no_tt_minimax(copy.deepcopy(b), D, -g._INF, g._INF, True, time.time()+30)
    print('n=%d  brute=%.1f  _minimax(源码)=%.1f  no_tt(参考)=%.1f' % (n, vb, vt, vr))
    if abs(vb - vt) > 1e-3:
        print('  >>> 源码 _minimax 与暴力基准不符！')
    if abs(vb - vr) > 1e-3:
        print('  >>> no_tt 参考版与暴力基准不符！')
print('DEBUG_DONE')
