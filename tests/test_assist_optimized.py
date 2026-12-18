import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# ---- stub pygame (headless) ----
pygame_stub = types.ModuleType("pygame")
pygame_stub.init = lambda *a, **k: None
pygame_stub.quit = lambda *a, **k: None

class _Clock:
    def tick(self, *a): return 0
    def get_time(self): return 0

class _Surf:
    def get_width(self): return 0
    def get_rect(self): return _Rect()

class _Rect:
    def __init__(self): self.center = (0, 0)
    def inflate(self, *a): return _Rect()
    def collidepoint(self, *a): return False

class _Font:
    def render(self, *a, **k): return _Surf()

pygame_stub.display = types.SimpleNamespace(set_mode=lambda *a, **k: None, set_caption=lambda *a, **k: None)
pygame_stub.time = types.SimpleNamespace(get_ticks=lambda: 0, set_timer=lambda *a, **k: None, Clock=_Clock)
pygame_stub.font = types.SimpleNamespace(SysFont=lambda *a, **k: _Font())
pygame_stub.event = types.SimpleNamespace(get=lambda *a: [])
pygame_stub.draw = types.SimpleNamespace()
pygame_stub.SRCALPHA = 0
pygame_stub.mouse = types.SimpleNamespace(get_pos=lambda: (0, 0))
pygame_stub.Rect = _Rect
sys.modules["pygame"] = pygame_stub

# ---- stub gui_components ----
gc = types.ModuleType("gui_components")
gc.FadeAnimation = object
gc.ScaleAnimation = object
gc.UIMenuItem = object
gc.UIPopup = object
gc.UINotification = object
gc.PieceAnimation = object
gc.EmojiFont = type("EmojiFont", (), {"get_font": staticmethod(lambda size: _Font())})
sys.modules["gui_components"] = gc

# ---- import game module ----
import importlib.util
spec = importlib.util.spec_from_file_location("gomoku_mod", os.path.join(ROOT, '五子棋.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EMPTY, PLAYER, AI, BOARD_SIZE = mod.EMPTY, mod.PLAYER, mod.AI, mod.BOARD_SIZE
g = mod.GomokuGame()

def fresh():
    return [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]

ok = True
def check(name, cond, extra=""):
    global ok
    if cond:
        print(f"PASS: {name} {extra}")
    else:
        ok = False
        print(f"FAIL: {name} {extra}")

# ---- 对齐大师逻辑：辅助必须封堵对手的明显威胁（战术短路层）----

# Test 1: 对手活三 -> 辅助应堵延伸点
b = fresh()
for x in (7, 8, 9):
    b[7][x] = AI          # 横活三，两端 (6,7)/(10,7) 空
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("辅助封堵对手活三", (sx, sy) in [(6, 7), (10, 7)], f"-> ({chr(65+sx)}{sy+1})")
check("辅助封堵活三非必败标记", (win, lose) == (False, False), f"winning={win} losing={lose}")

# Test 2: 对手跳活三(P P _ P) -> 辅助应堵缺口
b = fresh()
b[7][7] = AI
b[7][8] = AI
b[7][10] = AI             # 缺口 (9,7)
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("辅助封堵对手跳三缺口", (sx, sy) == (9, 7), f"-> ({chr(65+sx)}{sy+1})")

# Test 3: 对手双活二交叉 -> 辅助应堵交点
b = fresh()
b[6][7] = AI
b[8][7] = AI              # 竖：6-7-8 缺 (7,7)
b[7][6] = AI
b[7][8] = AI              # 横：6-7-8 缺 (7,7)
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("辅助封堵对手双二交点", (sx, sy) == (7, 7), f"-> ({chr(65+sx)}{sy+1})")

# Test 4: 开局争中心 -> 玩家仅 1 子时，辅助应推荐中心区贴身点
b = fresh()
b[7][7] = PLAYER
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
dist = max(abs(sx - 7), abs(sy - 7))
check("辅助开局争中心(中心半径内)", dist <= 2, f"-> ({chr(65+sx)}{sy+1}) 距中心={dist}")
check("辅助开局非必败", (win, lose) == (False, False), f"winning={win} losing={lose}")

# Test 5: 困难档同样封堵对手活三（战术层不按难度降级）
b = fresh()
for x in (7, 8, 9):
    b[7][x] = AI
g.ai_difficulty = 2
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("困难档辅助同样封堵活三", (sx, sy) in [(6, 7), (10, 7)], f"-> ({chr(65+sx)}{sy+1})")

# Test 6: 简单档也封堵对手活四(必败)并标 losing
b = fresh()
for x in (7, 8, 9, 10):
    b[7][x] = AI
g.ai_difficulty = 1
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("简单档辅助标必败(活四)", lose is True and win is False, f"-> ({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

# Test 7: 双三交点(玩家先手可封堵，非必败) -> 辅助应封堵交点且正确标「非必败」
# 对手在 (6,7)(8,7)(7,6)(7,8) 形成双三交点 (7,7)，玩家落 (7,7) 可同时切断两条活三
b = fresh()
b[6][7] = AI
b[8][7] = AI
b[7][6] = AI
b[7][8] = AI
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("辅助封堵双三交点", (sx, sy) == (7, 7), f"-> ({chr(65+sx)}{sy+1})")
check("双三(玩家先手可解)标非必败", (win, lose) == (False, False), f"winning={win} losing={lose}")

# Test 8: 玩家自身有双三杀(VCF 强制胜) -> 辅助应标「必胜」并给出首手
b = fresh()
for x in (7, 8, 9):
    b[7][x] = PLAYER        # 玩家横三
b[9][7] = PLAYER
b[9][8] = PLAYER
b[9][9] = PLAYER            # 玩家另一横三，与上方交汇成双三杀
g.ai_difficulty = 3
sx, sy, win, lose = g._assist_suggest(b, PLAYER)
check("辅助识别玩家必胜(双三杀)", win is True and lose is False, f"-> ({chr(65+sx)}{sy+1}) winning={win} losing={lose}")

print("\n=== 辅助逻辑对齐大师：", "全部通过 ===" if ok else "存在失败 ===")
sys.exit(0 if ok else 1)
