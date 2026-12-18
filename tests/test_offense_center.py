"""验证本轮新增修复：
  1. 开局/安静盘面「中心偏好」——AI 不再漂向远端边角（_pos_weight 对称梯度 + _order_key 中心偏置）
  2. 进攻欲望——对手无威胁时 AI 主动做自己的活三（_find_make_three_move + 进攻短路层）
  3. 长线通道聚合——跨多段的长斜线被识别为整线高威胁（_line_corridor_bonus）
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sys, types

# --- stub pygame，使 五子棋.py 可在无显示环境导入 ---
pg = types.ModuleType('pygame')
pg.init = lambda: None
pg.quit = lambda: None
class _F:
    def __getattr__(self, n): return lambda *a, **k: types.SimpleNamespace(
        render=lambda *a, **k: types.SimpleNamespace(get_width=lambda: 0, get_height=lambda: 0, get_rect=lambda *a, **k: None),
        size=lambda *a, **k: (0, 0))
pg.font = _F(); pg.draw = _F(); pg.display = _F(); pg.image = _F(); pg.transform = _F()
pg.mixer = _F(); pg.time = _F(); pg.event = _F(); pg.mouse = _F()
pg.Surface = lambda *a, **k: types.SimpleNamespace(fill=lambda *a: None, blit=lambda *a, **k: None,
                                                   get_rect=lambda *a, **k: None, convert_alpha=lambda: None)
pg.Rect = lambda *a, **k: types.SimpleNamespace()
pg.SRCALPHA = 0; pg.QUIT = 0; pg.MOUSEBUTTONDOWN = 0; pg.KEYDOWN = 0; pg.K_r = 0
pg.error = Exception
sys.modules['pygame'] = pg

import importlib.util
spec = importlib.util.spec_from_file_location("wzq", os.path.join(ROOT, '五子棋.py'))
wzq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wzq)

G = wzq.GomokuGame
AI, PLAYER, EMPTY, N = wzq.AI, wzq.PLAYER, wzq.EMPTY, wzq.BOARD_SIZE

def new_board():
    return [[EMPTY] * N for _ in range(N)]

def dist_center(x, y):
    return max(abs(x - 7), abs(y - 7))

# 复用一个实例（跳过 __init__ 的 pygame 相关，用 __new__ + 手动设属性）
g = G.__new__(G)
g.ai_difficulty = 3
g._internal_cap = 16
# 补齐 _compute_zob 需要的 zobrist 表
import random as _r
_rng = _r.Random(20240724)
g._zob_table = [[[_rng.getrandbits(64) for _ in range(2)] for _ in range(N)] for _ in range(N)]

ok = True

# ---------- 1. 位置权重单调 & 中心偏好 ----------
w_center = g._pos_weight(7, 7)
w_mid = g._pos_weight(4, 4)
w_corner = g._pos_weight(0, 0)
assert w_center > w_mid > w_corner, f"位置权重非单调: {w_center},{w_mid},{w_corner}"
print(f"位置权重_OK: 天元={w_center} 中环={w_mid} 边角={w_corner}（严格单调递减）")

# _order_key 中心偏置：同为「贴近一颗对手子」的两个等价发展点，靠中心者应排前
b = new_board()
b[7][7] = PLAYER            # 对手一颗孤子在天元
# 候选 A 靠中心 (6,6)，候选 B 偏边 (9,9)（都在对手子 radius2 内、局部棋型对称）
b[9][9] = PLAYER            # 再放一颗，使 (8,8)/(6,6) 等点都贴子，构造对称
key_center = g._order_key(b, 6, 6)
key_edge = g._order_key(b, 11, 11)
# (11,11) 已超出 radius，用一个真实边远点 (12,12) 贴着放一颗子对比
b2 = new_board()
b2[7][7] = PLAYER
b2[12][12] = PLAYER
k_near_center = g._order_key(b2, 6, 6)   # 贴中心子
k_near_corner = g._order_key(b2, 13, 13) # 贴边角子
assert k_near_center > k_near_corner, f"中心偏置失效: 中心={k_near_center} 边角={k_near_corner}"
print(f"中心偏置_OK: 贴中心点={k_near_center:.0f} > 贴边角点={k_near_corner:.0f}")

# 端到端：安静盘面 AI 不漂向远端边角
b = new_board()
b[7][7] = PLAYER
b[7][8] = AI    # AI 已有一子贴着，无任何活二以上威胁
mv = g.ai_move([row[:] for row in b])
d = dist_center(*mv)
assert d <= 4, f"AI 漂向远端: 落子 {mv} 距中心 {d}"
print(f"开局不漂角_OK: 安静盘面 AI 落子={mv} 距中心={d}（<=4，未让出中心）")

# ---------- 2. 进攻欲望：对手无威胁时主动做活三 ----------
b = new_board()
b[7][7] = AI
b[7][8] = AI          # AI 已有连续二（横向），可一步做活三
b[0][0] = PLAYER      # 对手孤子，无任何威胁
b[14][0] = PLAYER
mv = g.ai_move([row[:] for row in b])
made_three = g._forms_open_three(b, mv[0], mv[1], AI) or g._forms_jump_three(b, mv[0], mv[1], AI)
assert made_three, f"AI 未主动进攻做活三: 落子 {mv}"
print(f"进攻欲望_OK: AI 主动落子={mv} 形成自身活三（不再纯被动）")

# ---------- 3. 长线通道聚合 ----------
# 一条含 3 子、通道长>=5 的活线 → bonus=(3-1)*300=600（阈值降至 2 子，3 子 = 2*300）
line_dev = [EMPTY, AI, AI, EMPTY, EMPTY, AI, EMPTY, EMPTY]
assert g._line_corridor_bonus(line_dev, AI) == 600, g._line_corridor_bonus(line_dev, AI)
# 被对手切成两段短通道（各 len<5）→ 0
line_cut = [AI, AI, PLAYER, AI, AI]
assert g._line_corridor_bonus(line_cut, AI) == 0, g._line_corridor_bonus(line_cut, AI)
# 4 子长通道 → (4-1)*300=900（体现「整线」高于零散活二）
line_4 = [EMPTY, AI, EMPTY, AI, EMPTY, AI, EMPTY, AI, EMPTY]
assert g._line_corridor_bonus(line_4, AI) == 900, g._line_corridor_bonus(line_4, AI)
print("长线聚合_OK: 3子线=600, 4子线=900, 被切断=0（跨段长线整体计威胁）")

# 整盘验证：一条长斜线（分两段）应显著抬高 opp 威胁 → AI 评估对该方更防
b_diag = new_board()
for (x, y) in [(2, 2), (3, 3), (5, 5), (6, 6)]:   # 主对角 4 子，分两段
    b_diag[y][x] = PLAYER
scatter = new_board()
for (x, y) in [(2, 2), (10, 3), (5, 12), (13, 6)]:  # 同样 4 子但完全散开
    scatter[y][x] = PLAYER
e_diag = g.evaluate_board(b_diag)
e_scatter = g.evaluate_board(scatter)
assert e_diag < e_scatter, f"长斜线未被识别为更大威胁: diag={e_diag} scatter={e_scatter}"
print(f"长斜线识别_OK: 长斜线局面评估={e_diag:.0f} < 散子局面={e_scatter:.0f}（对手成线时 AI 更警惕）")

print("\nALL_OFFENSE_CENTER_OK" if ok else "\nSOME_FAILED")
