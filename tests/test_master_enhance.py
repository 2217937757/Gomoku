"""大师强化回归测试：中心偏好 / 强制封堵 / 双威胁 / 活二叠加惩罚 / 跑通。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# ---- 桩 pygame ----
pygame = types.ModuleType('pygame')
pygame.QUIT = 256; pygame.MOUSEBUTTONDOWN = 5; pygame.USEREVENT = 24
class _Font:
    def __init__(self,*a,**k): pass
    def render(self,*a,**k): return types.SimpleNamespace(get_width=lambda:10)
pygame.font = types.SimpleNamespace(SysFont=lambda *a,**k:_Font(), init=lambda:None)
pygame.time = types.SimpleNamespace(get_ticks=lambda:1000, Clock=lambda: types.SimpleNamespace(tick=lambda x:None, get_time=lambda:0), set_timer=lambda *a,**k:None)
pygame.display = types.SimpleNamespace(set_mode=lambda *a,**k: types.SimpleNamespace(blit=lambda *a,**k:None, fill=lambda *a,**k:None), set_caption=lambda *a,**k:None, update=lambda *a,**k:None, flip=lambda *a,**k:None)
pygame.draw = types.SimpleNamespace(line=lambda *a,**k:None, circle=lambda *a,**k:None, rect=lambda *a,**k:None)
class _Surf:
    def __init__(self,*a,**k): pass
    def blit(self,*a,**k): pass
    def fill(self,*a,**k): pass
    def get_rect(self,*a,**k): return types.SimpleNamespace(center=(0,0))
pygame.Surface = _Surf
pygame.Rect = lambda *a,**k: types.SimpleNamespace()
pygame.init = lambda: None
pygame.quit = lambda: None
pygame.event = types.SimpleNamespace(get=lambda: [])
sys.modules['pygame'] = pygame

import importlib.util
spec = importlib.util.spec_from_file_location('gomoku', os.path.join(ROOT, '五子棋.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
G = m.GomokuGame
EMPTY, PLAYER, AI = 0, 1, 2
BS = m.BOARD_SIZE

def mk(moves):
    b = [[EMPTY]*BS for _ in range(BS)]
    for x, y, who in moves:
        b[y][x] = who
    return b

def test_center_bias():
    g = G(); g.ai_difficulty = 3
    center = mk([(7,7,AI)])
    edge   = mk([(0,0,AI)])
    sc, se = g.evaluate_board(center), g.evaluate_board(edge)
    assert sc > se, f"中心应高于边角: center={sc} edge={se}"
    print(f"[中心偏好] center={sc} > edge={se}  OK")

def test_block_open_three():
    g = G(); g.ai_difficulty = 3
    # 对手横向活三 (5,7)(6,7)(7,7)
    b = mk([(5,7,PLAYER),(6,7,PLAYER),(7,7,PLAYER)])
    mv = g.ai_move(b)
    assert mv in [(4,7),(8,7)], f"应堵活三端点, 实际={mv}"
    print(f"[强制封堵·活三] 返回 {mv}  OK")

def test_block_double_threat():
    g = G(); g.ai_difficulty = 3
    # 双活三交点 (7,7)：横向(5,7)(6,7) 纵向(7,5)(7,6)
    b = mk([(5,7,PLAYER),(6,7,PLAYER),(7,5,PLAYER),(7,6,PLAYER)])
    mv = g.ai_move(b)
    assert mv == (7,7), f"应堵双三交点(7,7), 实际={mv}"
    print(f"[强制封堵·双三] 返回 {mv}  OK")

def test_win_block_priority():
    g = G(); g.ai_difficulty = 3
    # 对手一步连五 (5,7)(6,7)(7,7)(8,7)，应堵 (4,7) 或 (9,7)
    b = mk([(5,7,PLAYER),(6,7,PLAYER),(7,7,PLAYER),(8,7,PLAYER)])
    mv = g.ai_move(b)
    assert mv in [(4,7),(9,7)], f"应堵一步连五, 实际={mv}"
    print(f"[强制封堵·一步杀] 返回 {mv}  OK")

def test_stack_penalty():
    g = G(); g.ai_difficulty = 3
    one = mk([(5,7,PLAYER),(6,7,PLAYER)])              # 1 个活二
    two = mk([(5,7,PLAYER),(6,7,PLAYER),
              (7,12,PLAYER),(7,13,PLAYER)])            # 2 个分离活二（不相交，非双威胁）
    s1, s2 = g.evaluate_board(one), g.evaluate_board(two)
    # 对手越多活二，AI 视角分数应更低（含叠加惩罚）
    assert s2 < s1, f"双活二应比单活二更劣: s1={s1} s2={s2}"
    print(f"[活二叠加惩罚] 单活二={s1:.1f}  双活二={s2:.1f}  OK (s2<s1)")

def test_attack_extension():
    g = G(); g.ai_difficulty = 3
    # AI 已有横向活二 (6,7)(7,7)，应倾向于在其线上延伸（做活三）而非乱跑
    b = mk([(6,7,AI),(7,7,AI)])
    mv = g.ai_move(b)
    # 延线点应为 (5,7) 或 (8,7)（同一条线，形成活三）
    assert mv in [(5,7),(8,7)], f"应延己方活二做活三, 实际={mv}"
    print(f"[泛化进攻·连片] 返回 {mv}  OK")

def test_runs():
    test_center_bias()
    test_block_open_three()
    test_block_double_threat()
    test_win_block_priority()
    test_stack_penalty()
    test_attack_extension()
    print("\nALL_MASTER_ENHANCE_TESTS_PASSED")

if __name__ == "__main__":
    test_runs()
