# -*- coding: utf-8 -*-
"""专项验证用户真实关切：分段(有缺口)长线 AI 是否切中段、而非只堵两端。
同时演示 row9 横长线 / G 列竖线两种场景。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import os, time, io, contextlib
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from gomoku_game.game import GomokuGame
from gomoku_game.constants import EMPTY as E, PLAYER, AI

def cv(col, row):
    return (ord(col) - ord('A'), row - 1)

def place(board, lst):
    for col, row in lst:
        x, y = cv(col, row)
        board[y][x] = PLAYER

def ask(g, board, label):
    buf = io.StringIO()
    t0 = time.time()
    with contextlib.redirect_stdout(buf):
        mv = g.ai_move([row[:] for row in board])
    dt = time.time() - t0
    dbg = buf.getvalue().strip().replace("\n", " | ")
    bx, by = mv
    col = chr(bx + ord('A')); row = by + 1
    print(f"  [{label}] AI -> {col}{row} ({bx},{by})  耗时={dt*1000:.0f}ms  路径=[{dbg}]")
    return (bx, by)

g = GomokuGame(); g.set_difficulty(3); g._reset_ai_state(); g.AI_DEBUG_LOG = True

# 场景1：行9 分段横长线 —— 玩家 J9 K9 M9（L9 缺口），AI 应切中段 L9，而非只堵两端 I9/N9
print("场景1：row9 分段横长线 J9-K9(缺口L9)-M9（活三带缺口）")
b = [[E]*15 for _ in range(15)]
place(b, [('J',9),('K',9),('M',9)])
ask(g, b, "玩家J9,K9,M9")

# 场景2：G 列竖线分段 —— 玩家 G6 G8（G7 缺口），AI 应切中段 G7
print("场景2：G 列分段竖线 G6(缺口G7)G8")
b = [[E]*15 for _ in range(15)]
place(b, [('G',6),('G',8)])
ask(g, b, "玩家G6,G8")

# 场景3：斜线分段 —— 玩家 I7 J8 L10（K9 缺口）
print("场景3：斜线分段 I7-J8(缺口K9)-L10")
b = [[E]*15 for _ in range(15)]
place(b, [('I',7),('J',8),('L',10)])
ask(g, b, "玩家I7,J8,L10")

# 场景4：连续四连（无缺口）—— row9 J9 K9 L9 M9，验证『连续线只能堵两端』（用户抱怨处）
print("场景4：row9 连续四 J9-K9-L9-M9（无缺口，只能堵两端 I9/N9）")
b = [[E]*15 for _ in range(15)]
place(b, [('J',9),('K',9),('L',9),('M',9)])
ask(g, b, "玩家J9,K9,L9,M9")
