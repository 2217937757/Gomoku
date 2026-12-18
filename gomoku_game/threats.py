# -*- coding: utf-8 -*-
"""棋型识别与战术着法查找（ThreatMixin）：连五判定、活四/活三/跳三/双二/双威胁的成型与封堵点查找、开局中心点。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class ThreatMixin:

    def _forms_open_four(self, b, x, y, player, dx=None, dy=None):
        """判断在 (x,y) 落子后是否形成「活四」（连续4子且两端皆空，对手必输）。
        dx,dy 省略时检查全部四个方向（任一满足即 True）；给定 dx,dy 时只检查该方向。"""
        directions = [(dx, dy)] if dx is not None else [(1, 0), (0, 1), (1, 1), (1, -1)]
        for ddx, ddy in directions:
            cnt = 1
            i = 1
            while True:
                nx, ny = x + ddx * i, y + ddy * i
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                    cnt += 1
                    i += 1
                else:
                    break
            j = 1
            while True:
                nx, ny = x - ddx * j, y - ddy * j
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                    cnt += 1
                    j += 1
                else:
                    break
            left_open = (0 <= x - ddx * j < BOARD_SIZE and 0 <= y - ddy * j < BOARD_SIZE
                         and b[y - ddy * j][x - ddx * j] == EMPTY)
            right_open = (0 <= x + ddx * i < BOARD_SIZE and 0 <= y + ddy * i < BOARD_SIZE
                          and b[y + ddy * i][x + ddx * i] == EMPTY)
            if cnt >= 4 and left_open and right_open:
                return True
        return False


    def _forms_open_three(self, b, x, y, player, dx=None, dy=None):
        """判断在 (x,y) 落子后是否形成「活三」（连续3子且两端皆空，下一步可成活四）。
        dx,dy 省略时检查全部四个方向（任一满足即 True）；给定 dx,dy 时只检查该方向。"""
        directions = [(dx, dy)] if dx is not None else [(1, 0), (0, 1), (1, 1), (1, -1)]
        for ddx, ddy in directions:
            cnt = 1
            i = 1
            while True:
                nx, ny = x + ddx * i, y + ddy * i
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                    cnt += 1
                    i += 1
                else:
                    break
            j = 1
            while True:
                nx, ny = x - ddx * j, y - ddy * j
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                    cnt += 1
                    j += 1
                else:
                    break
            left_open = (0 <= x - ddx * j < BOARD_SIZE and 0 <= y - ddy * j < BOARD_SIZE
                         and b[y - ddy * j][x - ddx * j] == EMPTY)
            right_open = (0 <= x + ddx * i < BOARD_SIZE and 0 <= y + ddy * i < BOARD_SIZE
                          and b[y + ddy * i][x + ddx * i] == EMPTY)
            if cnt == 3 and left_open and right_open:
                return True
        return False


    def _find_double_threat_block(self, b, player):
        """检测对手「双威胁点」：若对手落在某空点能同时形成 ≥2 条强威胁
        （活四 / 活三），则该点是多线交汇核心，必须封堵（优先级高于单活三）。
        典型：双活三（双三杀）、四三杀。返回该点 (x,y) 或 None。
        注：含活四的组合（四三）会被 _find_open_four_move 先一步捕获，
        本函数主要补上「双活三」这种无活四、但一步成双杀的致命交点。"""
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                b[y][x] = player
                cnt = 0
                for dx, dy in [(1, 0), (0, 1), (1, 1), (1, -1)]:
                    # 注意：_forms_open_four / _forms_open_three 传入具体方向，
                    # 否则无方向版本会对“任一方向成立”重复计数。
                    if self._forms_open_four(b, x, y, player, dx, dy):
                        cnt += 1
                    elif self._forms_open_three(b, x, y, player, dx, dy):
                        cnt += 1
                b[y][x] = EMPTY
                if cnt >= 2:
                    return (x, y)
        return None


    def check_win(self, b, x, y, p):
        """检查是否获胜"""
        directions = [(1, 0), (0, 1), (1, 1), (1, -1)]
        for dx, dy in directions:
            count = 1
            # 正向检查
            for i in range(1, 5):
                nx, ny = x + dx * i, y + dy * i
                if 0 <= nx < 15 and 0 <= ny < 15 and b[ny][nx] == p:
                    count += 1
                else:
                    break
            # 反向检查
            for i in range(1, 5):
                nx, ny = x - dx * i, y - dy * i
                if 0 <= nx < 15 and 0 <= ny < 15 and b[ny][nx] == p:
                    count += 1
                else:
                    break
            if count >= 5:
                return True
        return False


    def _find_win_move(self, b, player):
        """返回 player 一方能一步连五的落子点，没有则返回 None。"""
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] == EMPTY:
                    b[y][x] = player
                    win = self.check_win(b, x, y, player)
                    b[y][x] = EMPTY
                    if win:
                        return (x, y)
        return None


    def _find_open_four_move(self, b, player):
        """返回 player 一方能一步形成「活四」（两端皆空的4连，必杀）的落子点。"""
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] == EMPTY:
                    b[y][x] = player
                    if self._forms_open_four(b, x, y, player):
                        b[y][x] = EMPTY
                        return (x, y)
                    b[y][x] = EMPTY
        return None


    def _find_open_three_move(self, b, player):
        """找对手「活三」（连续3子且两端皆空）的一个延伸点：堵住任一端即可阻止其成活四。"""
        directions = [(1, 0), (0, 1), (1, 1), (1, -1)]
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                for dx, dy in directions:
                    # 以 (x,y) 为 5 格窗口起点
                    window = []
                    valid = True
                    for k in range(5):
                        nx, ny = x + dx * k, y + dy * k
                        if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE:
                            window.append(b[ny][nx])
                        else:
                            valid = False
                            break
                    if not valid or len(window) < 5:
                        continue
                    # 活三：两端皆空，中间连续3子为自己
                    if (window[0] == EMPTY and window[4] == EMPTY
                            and window[1] == player and window[2] == player and window[3] == player):
                        return (x, y)  # 左端延伸点（堵此端即防成活四）
        return None


    def _find_jump_three_move(self, b, player):
        """找对手「跳活三」（P P _ P / P _ P P 型，填缺口即成四）的缺口格。
        堵住缺口即可阻止其成活四；返回第一个缺口点（任一缺口被堵都能断杀）。
        同时处理「双跳三」P _ P _ P（缺口填任一即成跳四）。"""
        directions = [(1, 0), (0, 1), (1, 1), (1, -1)]
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                for dx, dy in directions:
                    cells = []
                    ok = True
                    for k in range(5):
                        nx, ny = x + dx * k, y + dy * k
                        if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE:
                            cells.append((nx, ny, b[ny][nx]))
                        else:
                            ok = False
                            break
                    if not ok:
                        continue
                    vals = [c[2] for c in cells]
                    if vals.count(player) != 3 or vals.count(EMPTY) != 2:
                        continue
                    idxs = [k for k in range(5) if vals[k] == player]
                    gaps = [k for k in range(5) if vals[k] == EMPTY]
                    span = idxs[-1] - idxs[0]
                    if span == 2:
                        continue  # 连续三交给 _find_open_three_move
                    if span == 3:
                        # P P _ P / P _ P P：唯一「内部缺口」即必堵点
                        internal = [g for g in gaps if idxs[0] < g < idxs[-1]]
                        if len(internal) != 1:
                            continue
                        gx, gy = cells[internal[0]][0], cells[internal[0]][1]
                        # 至少一端可延伸成活四才视为必堵（否则只是单四，威胁较低）
                        left_ok = (x - dx >= 0 and y - dy >= 0
                                   and b[y - dy][x - dx] == EMPTY)
                        right_ok = (x + dx * 5 < BOARD_SIZE and y + dy * 5 < BOARD_SIZE
                                    and b[y + dy * 5][x + dx * 5] == EMPTY)
                        if left_ok or right_ok:
                            return (gx, gy)
                    elif span == 4:
                        # P _ P _ P：堵中间任一缺口（填后成跳四）
                        internal = [g for g in gaps if 0 < g < 4]
                        if internal:
                            gx, gy = cells[internal[0]][0], cells[internal[0]][1]
                            return (gx, gy)
        return None


    def _forms_open_two(self, b, x, y, player, dx, dy):
        """判断在 (x,y) 落子后，在方向 (dx,dy) 上是否形成「活二」（两端皆空、可发展为活三的二）。
        dx,dy 省略时检查全部四方向（任一满足即 True）。活二定义：某 5 格窗口满足
        两端皆空、恰 2 子为己方、且 2 子间距<=2（连续二或跳二），从而存在延展成活三的余地。
        这是识别「双二（双活二交叉）」复合杀潜力的基础单元。"""
        directions = [(dx, dy)] if dx is not None else [(1, 0), (0, 1), (1, 1), (1, -1)]
        b[y][x] = player
        try:
            for ddx, ddy in directions:
                # 该方向下，以 (x,y) 落在窗口第 s 位（s=0..4）枚举所有含此子的 5 窗
                for s in range(5):
                    window = []
                    ok = True
                    for k in range(5):
                        nx, ny = x + ddx * (k - s), y + ddy * (k - s)
                        if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE:
                            window.append(b[ny][nx])
                        else:
                            ok = False
                            break
                    if not ok or len(window) < 5:
                        continue
                    if (window[0] == EMPTY and window[4] == EMPTY
                            and window.count(player) == 2 and window.count(EMPTY) == 3):
                        idxs = [k for k in range(5) if window[k] == player]
                        if idxs[-1] - idxs[0] <= 2:
                            return True
        finally:
            b[y][x] = EMPTY
        return False


    def _find_double_two_block(self, b, player):
        """检测对手「双活二交叉」（双二）：若对手落在某空点能同时在 ≥2 条不同方向形成活二，
        则该点是多线交汇核心，下一步即可发展为双活三（双三杀）——复合杀潜力，必须封堵。
        优先级低于单活三/跳活三（那些是更直接的 2 步杀），故放在其后的战术层；
        但当盘面尚无更强单线威胁时，本函数能补上「交叉活二」这一被忽略的防守点。
        返回该交点 (x,y) 或 None。"""
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                cnt = 0
                for dx, dy in self.DIRS:
                    if self._forms_open_two(b, x, y, player, dx, dy):
                        cnt += 1
                if cnt >= 2:
                    return (x, y)
        return None


    def _find_make_three_move(self, b, player):
        """进攻用：找一个空点，player 落子后能形成自己的「活三」（或跳活三 / 双活二），
        用于在对手无紧急威胁时主动创造牵制。返回众多可行进攻点中「最靠中心」的一个（None 表示无）。
        优先级：活三 > 跳活三 > 双活二；同级取位置权重最高（最中心）者，避免进攻手漂向边角。"""
        best = None
        best_rank = -1
        best_pos = -self._INF
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                # 该点必须至少贴近已有棋子（避免孤立点），减少无谓扫描
                if self._neighbor_count(b, x, y) == 0:
                    continue
                rank = 0
                if self._forms_open_three(b, x, y, player):
                    rank = 3                       # 活三：最强牵制
                elif self._forms_jump_three(b, x, y, player):
                    rank = 2                       # 跳活三
                else:
                    cnt = 0
                    for dx, dy in self.DIRS:
                        if self._forms_open_two(b, x, y, player, dx, dy):
                            cnt += 1
                    if cnt >= 2:
                        rank = 1                   # 双活二交叉（下一步即双三）
                if rank == 0:
                    continue
                pos = self._pos_weight(x, y)
                if rank > best_rank or (rank == best_rank and pos > best_pos):
                    best_rank = rank
                    best_pos = pos
                    best = (x, y)
        return best


    def _opening_move(self, b):
        """开局前两手（AI 的第 1~2 手）硬编码中心争夺：
        只在以天元(7,7)为中心的 5x5 中心区（切比雪夫距离 ≤ OPENING_CENTER_R）内、且贴近
        已有棋子的空点中，取「最靠中心」者落子；棋盘最外围两行两列（OPENING_EDGE_RING）绝不
        考虑。以此强制 AI 前两步争夺中心、贴身压制，杜绝无威胁时随机漂向远端边角、拱手让出
        全盘中心主动权（这正是『开局随机跳边角』的根因）。

        仅在 AI 自身落子数 < OPENING_MOVES 时由 ai_move 调用，且置于所有紧急防守之后——
        前 3 子内不可能出现活三/冲四等真实威胁，故此硬编码开局零战术风险。
        返回中心区最优点；中心区无贴身空点（极少见）时返回 None 交常规逻辑。"""
        best = None
        best_score = -self._INF
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                if b[y][x] != EMPTY:
                    continue
                dist = max(abs(x - 7), abs(y - 7))
                if dist > self.OPENING_CENTER_R:   # 只在天元 5x5 中心区内
                    continue
                near = self._neighbor_count(b, x, y)
                if near == 0:                      # 必须贴近已有子（贴身压制，避免孤立点）
                    continue
                # 越靠中心越优（主项）；同心圈内偏好贴子更多者（压制更紧）
                score = (self.OPENING_CENTER_R - dist) * 1000 + near
                if score > best_score:
                    best_score = score
                    best = (x, y)
        return best


    def _forms_jump_three(self, b, x, y, player):
        """判断在 (x,y) 落子后是否形成「跳活三」（P P _ P / P _ P P 型，填缺口即成活四）。"""
        b[y][x] = player
        try:
            for dx, dy in self.DIRS:
                for s in range(5):
                    cells = []
                    ok = True
                    for k in range(5):
                        nx, ny = x + dx * (k - s), y + dy * (k - s)
                        if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE:
                            cells.append(b[ny][nx])
                        else:
                            ok = False
                            break
                    if not ok:
                        continue
                    if cells.count(player) != 3 or cells.count(EMPTY) != 2:
                        continue
                    idxs = [k for k in range(5) if cells[k] == player]
                    if idxs[-1] - idxs[0] != 3:   # span=3 即跳三（P P _ P / P _ P P）
                        continue
                    # 至少一端可延伸成活四
                    lx, ly = x + dx * (-s - 1), y + dy * (-s - 1)
                    rx, ry = x + dx * (5 - s), y + dy * (5 - s)
                    left_ok = (0 <= lx < BOARD_SIZE and 0 <= ly < BOARD_SIZE and b[ly][lx] == EMPTY)
                    right_ok = (0 <= rx < BOARD_SIZE and 0 <= ry < BOARD_SIZE and b[ry][rx] == EMPTY)
                    if left_ok or right_ok:
                        return True
        finally:
            b[y][x] = EMPTY
        return False


    def _has_active_threat(self, b):
        """判断棋盘是否存在任一方的「活跃威胁」（连五 / 活四 / 冲四 / 活三 / 跳活三 /
        双活二交叉）。用于搜索降深决策：无威胁的安静盘面深搜既慢又无战术收益——
        α-β 因无可剪枝边界会展开整棵树、每叶都付 evaluate_board 代价，正是早盘/散子
        盘面稳定卡 12s 的根因；此时只需浅搜做发展/塑形即可（紧急拦截已由上方即时战术层完成）。
        注意：进入搜索段前战术层已拦截对手所有紧急威胁，故本函数主要识别「AI 自身有可发展的
        活三/跳三/双二」这类值得深搜的局面——有则保持深搜，无则判为安静盘面。"""
        for p in (AI, PLAYER):
            if self._find_win_move(b, p):
                return True
            if self._find_open_four_move(b, p):
                return True
            if self._find_open_three_move(b, p):
                return True
            if self._find_jump_three_move(b, p):
                return True
            if self._find_double_two_block(b, p):
                return True
        return False
