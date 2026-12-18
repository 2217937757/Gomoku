# -*- coding: utf-8 -*-
"""局面评估与候选着法排序（EvaluationMixin）：整盘估值、位置权重、整线聚合/分割、_order_key 候选排序。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class EvaluationMixin:

    def _opp_double_two_threat(self, b):
        """对手『双活二交点』（潜在双三强制胜前兆）惩罚。扫描与玩家子相邻的空位：若对手落此点
        能在 ≥2 个方向形成活二，则该点是双二交点——下一步即可成双三（强制胜），必须重罚以驱动
        AI 在完整 Minimax 中主动封堵（不再依赖 0.03s 速拦，与用户『仅 2 种场景瞬时落子』一致）。
        仅计数『空』交点：AI 占之即消除该点惩罚，故 Minimax 自然优先封堵。
        预筛：仅当 8 邻域含玩家子才深入检测，避免每叶子全盘点扫描的性能退化。"""
        pen = 0
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                # 预筛：本点必须在 ≥2 个正交/斜向方向上都有玩家邻居，才可能是『双二交点』
                # （双二要求落子后在 ≥2 方向形成活二，必然在 ≥2 方向有玩家相邻）。此必要
                # 条件用廉价 4 方向邻居计数即可排除绝大多数格子，避免对每格都跑 _forms_open_two。
                dir_nb = 0
                for dx, dy in self.DIRS:
                    ax, ay = x + dx, y + dy
                    bx, by = x - dx, y - dy
                    if ((0 <= ax < BOARD_SIZE and 0 <= ay < BOARD_SIZE and b[ay][ax] == PLAYER)
                            or (0 <= bx < BOARD_SIZE and 0 <= by < BOARD_SIZE and b[by][bx] == PLAYER)):
                        dir_nb += 1
                        if dir_nb >= 2:
                            break
                if dir_nb < 2:
                    continue
                cnt = sum(1 for dx, dy in self.DIRS
                          if self._forms_open_two(b, x, y, PLAYER, dx, dy))
                if cnt >= 2:
                    pen += self.DOUBLE_TWO_W
        return pen

    def _opponent_open_line(self, b):
        """判断对手是否具有『发展型活线』（活二及以上）：用于『区域均衡 / 抑制脱先』的
        牵制项与『进攻加权闸门』。活二即下一步可发展为活三的潜在威胁，大师不应无视其在远端
        发展中区域自行连片（用户报告『多区域防守失衡、易被拉扯分散』针对性修复）。
        仅扫描贴身空位（邻域非空），O(候选) 量级，每步调用一次成本可忽略。"""
        if self._find_open_three_move(b, PLAYER):
            return True
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                if self._neighbor_count(b, x, y) == 0:
                    continue
                for dx, dy in self.DIRS:
                    if self._forms_open_two(b, x, y, PLAYER, dx, dy):
                        return True
        return False

    def _nearest_opp_dist(self, b, x, y, opp):
        """(x,y) 到最近对手棋子的切比雪夫距离；无对手子返回 None。"""
        best = None
        for yy in range(BOARD_SIZE):
            for xx in range(BOARD_SIZE):
                if b[yy][xx] == opp:
                    d = max(abs(xx - x), abs(yy - y))
                    if best is None or d < best:
                        best = d
        return best

    def _opp_dist_grid(self, b, opp):
        """多源 BFS 计算每格到最近对手棋子的切比雪夫距离（8 邻域步进=切比雪夫）。
        供 _evaluate_for 的『区域牵制』项 O(1) 查表，避免逐子两两扫描。"""
        INF = 999
        dist = [[INF] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        q = []
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] == opp:
                    dist[y][x] = 0
                    q.append((x, y))
        head = 0
        while head < len(q):
            x, y = q[head]
            head += 1
            d = dist[y][x]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and dist[ny][nx] == INF:
                        dist[ny][nx] = d + 1
                        q.append((nx, ny))
        return dist

    def _evaluate_for(self, b, me):
        """以 me 为视角评估局面（与主 AI 的 evaluate_board 同构，仅视角不同）。
        集成：形状分 + 位置权重 + 自身连片(进攻) + 对手活二叠加惩罚 + 区域聚集(主战场)
        + 区域牵制(对手有发展型活线时己方贴身对手给正向，抑制脱先远端边角)，
        按难度缩放。必赢辅助直接复用此函数，使叶子评估与大师 AI 同一强度。"""
        opp = AI if me == PLAYER else PLAYER
        # 区域牵制：仅当对手确有发展型活线时生效（贴身对手给正向），BFS 预计算距离表 O(全盘)
        opp_open = getattr(self, '_opp_has_open_line', False)
        dist_grid = self._opp_dist_grid(b, opp) if opp_open else None
        me_score = 0
        opp_score = 0
        opp_two = 0  # 对手活二(两端皆空)计数，用于叠加惩罚

        for line, (ldx, ldy) in self._iter_lines(b):
            n = len(line)
            for i in range(n - 4):
                left_open = (i > 0 and line[i - 1] == EMPTY)
                right_open = (i + 5 < n and line[i + 5] == EMPTY)
                w = line[i:i + 5]
                me_score += self._window_score(w, me, opp, left_open, right_open)
                opp_score += self._window_score(w, opp, me, left_open, right_open)
                # 对手活二：两端皆空、恰 2 子、缺口<=2（连续二/跳二）→ 潜在活三起点
                if (w[0] == EMPTY and w[4] == EMPTY
                        and w.count(opp) == 2 and w.count(EMPTY) == 3):
                    idxs = [k for k in range(5) if w[k] == opp]
                    if idxs[-1] - idxs[0] <= 2:
                        opp_two += 1
            # 长线活通道聚合：把整条线上被对手/边界分割的「活通道」按己方/对手子数
            # 整体计威胁——修复「跨多段的长斜线被识别为零散活二、不提升整线防守优先级」的短板。
            # 竖线专项加权（is_vertical=True 时 ×VERTICAL_BONUS_W）。
            is_vert = (ldx == 0 and ldy == 1)
            is_diag = (ldx != 0 and ldy != 0)
            # 整线活通道聚合：简单档关闭长线检测，不计入（仅大师/困难生效）
            if getattr(self, "_line_bonus_enabled", True):
                me_score += self._line_corridor_bonus(line, me, is_vertical=is_vert, is_diag=is_diag)
                opp_score += self._line_corridor_bonus(line, opp, is_vertical=is_vert, is_diag=is_diag)

        # 软性塑形项（位置 / 连片 / 区域聚集），按难度缩放
        scale = {1: 0.2, 2: 0.6, 3: 1.0}.get(self.ai_difficulty, 1.0)
        pos_diff = 0
        conn_diff = 0        # 自身连片（进攻）：与己方子相邻数，奖励沿己方优势线做活三/冲四
        density_diff = 0     # 贴身分割（防守）：仅计「己方子与对手子相邻」数（单侧），奖励贴身切割对手
        contest_diff = 0     # 区域牵制：对手有发展型活线时，己方贴身对手(距≤2)给正向，抑制脱先远端边角
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                c = b[y][x]
                if c == EMPTY:
                    continue
                pw = self._pos_weight(x, y)
                own = 0        # 与己方相邻（进攻连片）
                opp_adj = 0    # 与对手相邻（贴身分割）
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE
                                and b[ny][nx] != EMPTY):
                            if b[ny][nx] == c:
                                own += 1
                            else:
                                opp_adj += 1
                if c == me:
                    pos_diff += pw
                    conn_diff += own           # 进攻：己方连片
                    density_diff += opp_adj    # 防守：贴身分割对手（鼓励保持接触，抑制脱先远端边角）
                    # 区域牵制：对手有发展型活线时，己方贴身对手（距≤2）给正向贡献，
                    # 抑制『对手在远端发展中、AI 却在另一端自行连片』的脱先失衡。
                    if dist_grid is not None:
                        d = dist_grid[y][x]
                        if d <= 2:
                            contest_diff += (3 - d) * self.CONTEST_W
                else:
                    pos_diff -= pw
                    conn_diff -= own           # 对手连片（进攻威胁）记负
                    # 防守项仅计 me 一侧贴身对手，不镜像减 opp 侧：
                    # 双方接触数在镜像下完全相等，若相减会恒为 0 反而丢失「区域聚集」信息，
                    # 且随双方接触同增同减造成分值波动。单侧计法使分值稳定、含义清晰。

        # 对手活二叠加惩罚：活二越多越危险，抑制其形成双杀
        stack_penalty = 0
        if opp_two >= self.STACK_THRESH:
            stack_penalty = (opp_two - self.STACK_THRESH) * self.STACK_W

        shape = me_score - opp_score * 1.1 - self._opp_double_two_threat(b)
        extra = (pos_diff * self.POS_W
                 + conn_diff * self.CONN_W
                 + density_diff * self.DENSITY_W
                 + contest_diff * self.CONTEST_W
                 - stack_penalty)
        return shape + extra * scale


    def _pos_weight(self, x, y):
        """位置权重：以天元(7,7)为中心的对称、单调梯度。
        原实现把「中心区」错写成 7<=x<=10 且 7<=y<=11（偏向右下、天元恰在角上），
        导致真正的中心得不到最高分、且分布不对称——这正是开局漂向边角的根因之一。
        现改为按切比雪夫距离(棋盘环)构造单调梯度：dist=0(天元)最高，越外圈越低、边角为负，
        保证「越靠中心越优」处处成立，强抑制无威胁盘面脱先远端边角。"""
        dist = max(abs(x - 7), abs(y - 7))   # 0(中心)..7(边角)
        w = self.POS_CENTER - dist * self.POS_STEP
        # 最外围 2 圈(dist>=6)额外惩罚：大幅压低边角基础分，无致命威胁时 AI 不跟随玩家
        # 跑到远端边缘、持续把控中腹（用户报告『边缘拉扯战术』针对性修复）。
        if dist >= 6:
            w -= (dist - 5) * self.EDGE_PENALTY
        return w


    def evaluate_board(self, b):
        """整盘评估（AI 视角）。与加强后的 _evaluate_for 同构，仅固定视角为 AI。
        集成：形状分 + 位置权重 + 自身连片(进攻) + 对手活二叠加惩罚 + 区域聚集(主战场)，
        按难度缩放。必赢辅助复用同一 _evaluate_for，故两者强度一致。"""
        return self._evaluate_for(b, AI)


    def _iter_lines(self, b):
        """生成所有「含至少一个非空子」的直线及其方向。每条直线只产出一次
        （从直线的起点开始扫描以去重）。跳过全空直线——空窗口的形状分恒为 0，
        省掉的都是零贡献计算。这是评估加速的关键：空旷盘面绝大部分直线为空，
        直接跳过后可避免每节点 O(全盘) 的无谓扫描。
        返回 (line_list, (dx, dy)) 元组，方向用于竖线专项加权等。"""
        for dx, dy in self.DIRS:
            for sx in range(BOARD_SIZE):
                for sy in range(BOARD_SIZE):
                    if 0 <= sx - dx < BOARD_SIZE and 0 <= sy - dy < BOARD_SIZE:
                        continue  # 非本方向直线起点，跳过以去重
                    line = []
                    has = False
                    x, y = sx, sy
                    while 0 <= x < BOARD_SIZE and 0 <= y < BOARD_SIZE:
                        c = b[y][x]
                        if c != EMPTY:
                            has = True
                        line.append(c)
                        x += dx
                        y += dy
                    if has:
                        yield line, (dx, dy)


    def _score_side(self, b, player):
        """统计某一方在整盘上的形状总分。只扫描含子的直线（_iter_lines），
        与全盘遍历结果完全等价（空窗口形状分恒为 0），但空旷盘面开销骤降。
        除连续形状外，额外识别「跳型」（跳活三 / 跳二），按接近活三的危险度计分。"""
        opp = PLAYER if player == AI else AI
        total = 0
        for line, _ in self._iter_lines(b):
            n = len(line)
            for i in range(n - 4):
                # 窗口外侧相邻格是否为空：用于判断「活」（两端可延伸）
                left_open = (i > 0 and line[i - 1] == EMPTY)
                right_open = (i + 5 < n and line[i + 5] == EMPTY)
                total += self._window_score(line[i:i + 5], player, opp, left_open, right_open)
        return total


    def _window_score(self, window, player, opp, left_open=False, right_open=False):
        """对长度 5 的窗口按 player 的形状打分；含对手棋子则不计分。
        left_open/right_open 表示窗口左/右外侧相邻格是否为空（判断活/冲）。
        除连续形状外，额外识别「跳型」：跳活三 / 跳二。"""
        if opp in window:
            return 0
        s = ''.join('P' if c == player else 'E' for c in window)
        # 两端是否真正可延伸：窗口端格为空 且 窗口外邻格也为空
        left_ok = left_open and window[0] == EMPTY
        right_ok = right_open and window[4] == EMPTY
        count = s.count('P')
        if count == 5:
            return self.WIN_SCORE
        if count == 4:
            # 四（含跳四 P P E P P）：活四（两端皆可延伸）≈双四，强烈必堵
            if left_ok and right_ok:
                return self.OPEN_FOUR_SCORE
            return self.FOUR_SCORE
        if count == 3:
            if s == 'EPPPE':                       # 连续活三
                return self.OPEN_THREE_SCORE if (left_ok and right_ok) else self.THREE_SCORE
            # 跳三（3 子带 1 个缺口，填缺口即成四）：能成活四则等同活三
            return self.OPEN_THREE_SCORE if (left_ok and right_ok) else self.JUMP_THREE_SCORE
        if count == 2:
            idxs = [k for k in range(5) if s[k] == 'P']
            gap = idxs[1] - idxs[0]
            if gap >= 2:                           # 跳二（隔 1~2 格，P _ P / P _ _ P）
                return self.JUMP_TWO_SCORE if (left_ok and right_ok) else self.TWO_SCORE
            return self.TWO_SCORE                  # 连续二
        if count == 1:
            return self.ONE_SCORE
        return 0


    def _line_corridor_bonus(self, line, player, is_vertical=False, is_diag=False):
        """沿一条完整直线做「活通道」聚合：把被对手子/边界切断的每一段极大区间
        （仅含 player 与空位）视为一条潜在「成五通道」。若某通道长度 >= 5（尚有成五空间）
        且其中 player 子数 >= 2，则按子数给递增奖励。

        意义：标准 5 窗口打分把长斜线上分处两段的子（如 _ P P _ _ P P _）算作两组零散活二，
        无法体现「这整条斜线已被对方经营成高威胁线」。本聚合以「整条通道的累计子数」为准，
        将跨多段的长斜线/直线识别为一个整体高威胁，从而让 AI 对整条线提升防守/进攻优先级
        （对手方计入 opp_score 即整体加防，己方计入 me_score 即鼓励沿优势线持续进攻）。
        竖线额外加权（is_vertical=True 时 ×VERTICAL_BONUS_W），因竖线成型难度低、威胁大。"""
        opp = PLAYER if player == AI else AI
        if is_vertical:
            vmult = self.VERTICAL_BONUS_W
        elif is_diag:
            vmult = self.DIAG_BONUS_W
        else:
            vmult = 1.0
        bonus = 0
        seg_len = 0   # 当前活通道长度（player 子 + 空位）
        seg_cnt = 0   # 当前活通道内 player 子数
        for c in line:
            if c == opp:
                if seg_len >= 5 and seg_cnt >= 2:
                    bonus += (seg_cnt - 1) * self.LINE_CORRIDOR_W * vmult
                seg_len = 0
                seg_cnt = 0
            else:
                seg_len += 1
                if c == player:
                    seg_cnt += 1
        if seg_len >= 5 and seg_cnt >= 2:   # 收尾：最后一段通道
            bonus += (seg_cnt - 1) * self.LINE_CORRIDOR_W * vmult
        return bonus


    def _line_split_bonus(self, b, x, y, player):
        """整线全局威胁「分割」防守加成。以空点 (x,y) 为中心，沿 4 个方向各自求出
        「经过本点、仅含 player 与空位、被对手子/边界所截」的极大活通道，统计通道内
        player 子数与本点两侧的 player 子数。

        若某方向通道内 player 子数 >= LINE_SPLIT_MIN 且通道长度 >= 5（仍有成五空间），
        说明这是对手已在整条横/竖/斜线上散布成形的长威胁线。此时占据 (x,y) 的价值远高于
        「仅堵线路一端」——尤其当本点位于两端 player 子「之间」（左右都有子）时，落子可把
        整条线一分为二、同时废掉多处延伸，故给「翻倍」加成（mult=2），且对手子越多加成越高。
        这直接实现『同一条线上存在 4 颗分散子 → 整条线所有空位防守翻倍、强制中间分割而非只堵两端』。

        返回 (x,y) 作为「分割点」针对 player 威胁线的防守加成分。"""
        bonus = 0
        for dx, dy in self.DIRS:
            cnt = 0            # 通道内 player 子数
            length = 1         # 通道长度（含本空点）
            left_stones = 0    # 本点左侧 player 子数
            right_stones = 0   # 本点右侧 player 子数
            # 向左扩展至遇到对手子/边界
            k = 1
            while True:
                nx, ny = x - dx * k, y - dy * k
                if not (0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE):
                    break
                c = b[ny][nx]
                if c == player:
                    cnt += 1
                    left_stones += 1
                    length += 1
                elif c == EMPTY:
                    length += 1
                else:
                    break
                k += 1
            # 向右扩展至遇到对手子/边界
            k = 1
            while True:
                nx, ny = x + dx * k, y + dy * k
                if not (0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE):
                    break
                c = b[ny][nx]
                if c == player:
                    cnt += 1
                    right_stones += 1
                    length += 1
                elif c == EMPTY:
                    length += 1
                else:
                    break
                k += 1
            if length >= 5 and cnt >= self.LINE_SPLIT_MIN:
                # 位于两端子之间（能真正一分为二）→ 翻倍；否则（在一端外侧）仍给基础加成
                mult = 2 if (left_stones >= 1 and right_stones >= 1) else 1
                # 竖线/斜线专项加权：竖线成型难度低、威胁大；斜长线最易被『只堵两端』漏判，
                # 故额外放大，落实用户报告『斜线大面积漏判』修复。
                if dx == 0 and dy == 1:
                    mult *= self.VERTICAL_BONUS_W
                elif dx != 0 and dy != 0:
                    mult *= self.DIAG_BONUS_W
                bonus += self.LINE_SPLIT_W * (cnt - self.LINE_SPLIT_MIN + 1) * mult
        return bonus


    def gen_candidates(self, b, radius=2):
        """生成候选落子点：已有棋子 radius 邻域内的空位。"""
        cands = set()
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    for dx in range(-radius, radius + 1):
                        for dy in range(-radius, radius + 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == EMPTY:
                                cands.add((nx, ny))
        return list(cands)


    def _center_window(self, b, x, y, dx, dy):
        """返回以 (x,y) 为中心、沿 (dx,dy) 方向左右各 2 格的 5 元组（超界记 EMPTY）。
        用于候选排序的廉价局部评估，避免全局扫描。"""
        win = []
        for k in range(-2, 3):
            nx, ny = x + dx * k, y + dy * k
            win.append(b[ny][nx] if (0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE) else EMPTY)
        return win


    def _window_open(self, b, x, y, dx, dy):
        """判断以 (x,y) 为中心、沿 (dx,dy) 的 5 窗口两端外侧是否皆空（活/冲判定）。"""
        lx, ly = x - 3 * dx, y - 3 * dy
        left_open = (0 <= lx < BOARD_SIZE and 0 <= ly < BOARD_SIZE and b[ly][lx] == EMPTY)
        rx, ry = x + 3 * dx, y + 3 * dy
        right_open = (0 <= rx < BOARD_SIZE and 0 <= ry < BOARD_SIZE and b[ry][rx] == EMPTY)
        return left_open, right_open


    def _order_key(self, b, x, y, me=None):
        """落子 (x,y) 的廉价启发值，仅用于候选点排序以优化 α-β 剪枝（与大师 ai_move 同构）。
        关键优化：只算该点 4 方向局部窗口的「攻(己方形状分) + 守(对手若占此点的威胁)」，
        每次 O(1)，仍能可靠把强攻防手排在前面提升剪枝效率。

        me 指定排序视角（默认 AI）；辅助逻辑传入 PLAYER 以站在玩家视角排序——此时
        attack 计玩家自身形状分、defend 计对手若占此点的威胁、split 计玩家占据此点
        对「对手长线」的分割价值，完全对称复用大师的排序强度，杜绝辅助排序弱于 AI。"""
        me = me or AI
        opp = PLAYER if me == AI else AI
        # 攻：me 落此点后该点 4 方向的局部形状分
        b[y][x] = me
        attack = 0
        for dx, dy in self.DIRS:
            win = self._center_window(b, x, y, dx, dy)
            lo, ro = self._window_open(b, x, y, dx, dy)
            attack += self._window_score(win, me, opp, lo, ro)
        b[y][x] = EMPTY
        # 守：若 opp 落此点能形成的最大威胁（该点价值的一部分）
        b[y][x] = opp
        defend = 0
        for dx, dy in self.DIRS:
            win = self._center_window(b, x, y, dx, dy)
            lo, ro = self._window_open(b, x, y, dx, dy)
            defend += self._window_score(win, opp, me, lo, ro)
        b[y][x] = EMPTY
        # 防守略加权，优先堵威胁手；再叠加「中心偏置」——安静/空旷盘面各点攻防分近乎相等，
        # 仅靠局部棋型分无法区分中心与边角（散点单子窗口分几乎一样），AI 便可能随机选到远端
        # 边角闲点、拱手让出全盘中心主动权。加入位置权重项后，等价发展手一律优先靠中心落子，
        # 直接修复「开局漂向 F6 之类边角」的症状；ORDER_POS_W 量级远小于任一真实棋型分，
        # 故一旦出现真实攻防手（活二及以上），中心偏置立即被压过，绝不干扰战术选点。
        #
        # 攻防平衡：安静盘面（无紧急防守）由调用方把 _offense_boost 提到 OFFENSE_BOOST，
        # 使「自身进攻手」在候选排序中获得更高优先级，主动做活三/活二牵制，摆脱纯被动防守；
        # 一旦出现真实威胁需防守，调用方会把 boost 复位为 1.0（此时防守项自然主导）。
        offense_boost = getattr(self, "_offense_boost", 1.0)
        # 整线分割：若 opp 在经过此点的横/竖/斜活通道内已散布 ≥3 子，占据本点（尤其中间缺口）
        # 可一举分割整条长威胁线，价值远高于只堵一端——据此把整线空位的防守分大幅拉高。
        # 竖线额外加权（×1.5），因竖线成型难度低、威胁更大。
        # 简单档关闭长线检测（_line_bonus_enabled=False）：仅识别紧贴两子，不碰整线分割。
        split = self._line_split_bonus(b, x, y, opp) if getattr(self, "_line_bonus_enabled", True) else 0
        # 区域牵制（排序层）：对手有发展型活线时，贴身对手(距≤2)的候选给正向排序偏置，
        # 让 α-β 优先展开『对抗对手发展中区域』的着法、抑制脱先远端边角（与 eval 中牵制项一致）。
        contest = 0
        if getattr(self, "_opp_has_open_line", False):
            d = self._nearest_opp_dist(b, x, y, opp)
            if d is not None and d <= 2:
                contest = (3 - d) * self.CONTEST_W
        return (attack * offense_boost + defend * 1.1 + split + contest
                + self._pos_weight(x, y) * self.ORDER_POS_W)


    def _neighbor_count(self, b, x, y):
        """极廉价的候选预筛度量：统计 (x,y) 八邻域内「非空子」总数（不分敌我）。
        用于搜索内部节点先按此快速挑出前 K 个最相关落子点，再对这 K 个跑完整
        _order_key 排序——从而把每节点 O(候选数) 次昂贵的 _order_key 降到 O(K)，
        在稀疏/安静盘面候选常多达数十个时，是压低单节点开销的关键。"""
        n = 0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] != EMPTY:
                    n += 1
        return n
