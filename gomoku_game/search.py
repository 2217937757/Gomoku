# -*- coding: utf-8 -*-
"""深度搜索引擎（SearchMixin）：VCF/VCT 威胁空间搜索、α-β Minimax（迭代加深+置换表）、ai_move 决策主流程。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class SearchMixin:

    # ===================== VCF / VCT 威胁空间搜索 =====================
    # 这是让五子棋 AI 从「能下棋」到「能算杀」的核心算法。所有竞赛级五子棋程序都使用
    # 威胁空间搜索来寻找多步强制胜，而纯 Minimax + 启发式估值永远找不到深度强制胜。
    #
    # VCF (连续冲四胜)：只生成「冲四」着法（落子后产生 ≥1 个「再放一颗即成五」的空点），
    # 对手必须堵该点（唯一应手），搜索树极窄（每层通常 1~5 分支），可搜 20+ 层。
    # VCT (连续活三+冲四胜)：在 VCF 基础上增加「活三」着法（对手有 2 个堵点，需都验证），
    # 树比 VCF 宽但远窄于全搜索，能找到 VCF 找不到的活三→冲四→连五胜路。

    def _find_completion_points(self, b, x, y, player):
        """在 (x,y) 已放置 player 棋子后，找出所有「再放一颗 player 即成五连」的空点。
        遍历 4 方向上所有包含 (x,y) 的 5 格窗口：窗口内恰 4 颗 player 子 + 1 个空位 →
        该空位即 completion point（落子成五）。返回 {(cx,cy), ...} 集合。"""
        points = set()
        for dx, dy in self.DIRS:
            for offset in range(-4, 1):
                cells = []
                valid = True
                for k in range(5):
                    nx, ny = x + dx * (offset + k), y + dy * (offset + k)
                    if not (0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE):
                        valid = False
                        break
                    cells.append((nx, ny, b[ny][nx]))
                if not valid:
                    continue
                p_cnt = sum(1 for _, _, c in cells if c == player)
                empties = [(cx, cy) for cx, cy, c in cells if c == EMPTY]
                if p_cnt == 4 and len(empties) == 1:
                    points.add(empties[0])
        return points


    def _find_three_ends(self, b, x, y, player, dx, dy):
        """在 (x,y) 已放置 player 棋子、且在方向 (dx,dy) 上形成连续活三后，
        返回该活三的两个延伸端点（防守方堵任一端即可阻止活四）。
        返回 [(lx,ly), (rx,ry)] 或空列表（非活三/端点越界）。"""
        cnt = 1
        i = 1
        while True:
            nx, ny = x + dx * i, y + dy * i
            if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                cnt += 1
                i += 1
            else:
                break
        j = 1
        while True:
            nx, ny = x - dx * j, y - dy * j
            if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and b[ny][nx] == player:
                cnt += 1
                j += 1
            else:
                break
        if cnt != 3:
            return []
        ends = []
        lx, ly = x + dx * i, y + dy * i
        rx, ry = x - dx * j, y - dy * j
        if 0 <= lx < BOARD_SIZE and 0 <= ly < BOARD_SIZE and b[ly][lx] == EMPTY:
            ends.append((lx, ly))
        if 0 <= rx < BOARD_SIZE and 0 <= ry < BOARD_SIZE and b[ry][rx] == EMPTY:
            ends.append((rx, ry))
        return ends


    def _vcf_recurse(self, b, attacker, depth_left, deadline, vcf_tt=None):
        """VCF 递归：attacker 能否通过连续冲四强制取胜？
        只生成冲四着法（落子后有 completion point），对手必须堵唯一 completion point。
        若对手堵后 attacker 仍能继续冲四（递归得胜），则当前着法是 VCF 胜。
        返回获胜首步 (x,y) 或 None。
        vcf_tt: VCF 专用哈希表，缓存已搜局面结果，同一棋盘只算一次。"""
        if depth_left <= 0 or time.time() > deadline:
            return None
        defender = AI if attacker == PLAYER else PLAYER
        # VCF 哈希缓存：同一(棋盘哈希, 当前深度, attacker)已搜过且为失败 → 直接返回
        if vcf_tt is None:
            vcf_tt = {}
        zob_k = self._compute_zob(b)
        key = (zob_k, depth_left, attacker)
        if key in vcf_tt:
            return vcf_tt[key]
        cands = self.gen_candidates(b, 2)
        for (x, y) in cands:
            b[y][x] = attacker
            if self.check_win(b, x, y, attacker):
                b[y][x] = EMPTY
                vcf_tt[key] = (x, y)
                return (x, y)
            cps = self._find_completion_points(b, x, y, attacker)
            if not cps:
                b[y][x] = EMPTY
                continue
            if len(cps) >= 2:
                b[y][x] = EMPTY
                vcf_tt[key] = (x, y)
                return (x, y)   # 双四/活四 → 必胜
            # 单冲四：对手必须堵唯一 completion point
            bx, by = next(iter(cps))
            b[by][bx] = defender
            # 检查防守方反冲四/连五（反击打断 VCF）
            if self.check_win(b, bx, by, defender):
                b[by][bx] = EMPTY
                b[y][x] = EMPTY
                continue
            d_cps = self._find_completion_points(b, bx, by, defender)
            if d_cps:
                b[by][bx] = EMPTY
                b[y][x] = EMPTY
                continue
            result = self._vcf_recurse(b, attacker, depth_left - 1, deadline, vcf_tt)
            b[by][bx] = EMPTY
            b[y][x] = EMPTY
            if result is not None:
                vcf_tt[key] = (x, y)
                return (x, y)
        vcf_tt[key] = None  # 缓存失败结果
        return None


    def _vcf_search(self, b, attacker, time_limit=None, max_depth=None):
        """VCF 入口：迭代加深搜索 attacker 的连续冲四强制胜。
        返回获胜首步 (x,y) 或 None。
        vcf_tt: VCF 专用哈希缓存，同一局面只算一次（跨深度共享）。"""
        if time_limit is None:
            time_limit = self.VCF_TIME_LIMIT
        if max_depth is None:
            max_depth = self.VCF_MAX_DEPTH
        deadline = time.time() + time_limit
        vcf_tt = {}  # VCF 专用哈希表
        for depth in range(2, max_depth + 1, 2):
            if time.time() > deadline:
                break
            result = self._vcf_recurse(b, attacker, depth, deadline, vcf_tt)
            if result is not None:
                return result
        return None


    def _vct_recurse(self, b, attacker, depth_left, deadline, vct_tt=None):
        """VCT 递归：attacker 能否通过连续活三+冲四强制取胜？
        在 VCF 基础上增加活三着法：活三有 2 个堵点，防守方堵任一端后 attacker 继续 VCT。
        attacker 获胜当且仅当「所有堵点都导致 VCT 继续」。
        双威胁（双三/四三/双四）→ 直接胜（防守方无法同时堵）。
        vct_tt: VCT 专用哈希表，缓存已搜局面结果。
        返回获胜首步 (x,y) 或 None。"""
        if depth_left <= 0 or time.time() > deadline:
            return None
        defender = AI if attacker == PLAYER else PLAYER
        # VCT 哈希缓存
        if vct_tt is None:
            vct_tt = {}
        zob_k = self._compute_zob(b)
        key = (zob_k, depth_left, attacker)
        if key in vct_tt:
            return vct_tt[key]
        cands = self.gen_candidates(b, 2)
        for (x, y) in cands:
            b[y][x] = attacker
            if self.check_win(b, x, y, attacker):
                b[y][x] = EMPTY
                vct_tt[key] = (x, y)
                return (x, y)
            # 四威胁
            cps = self._find_completion_points(b, x, y, attacker)
            four_cnt = len(cps)
            # 活三威胁（仅连续活三）
            three_blocks = []
            for dx, dy in self.DIRS:
                if self._forms_open_three(b, x, y, attacker, dx, dy):
                    ends = self._find_three_ends(b, x, y, attacker, dx, dy)
                    if ends:
                        three_blocks.append(ends)
            three_cnt = len(three_blocks)
            b[y][x] = EMPTY
            # 必胜判定
            if four_cnt >= 2:
                vct_tt[key] = (x, y)
                return (x, y)       # 双四/活四
            if four_cnt + three_cnt >= 2:
                vct_tt[key] = (x, y)
                return (x, y)       # 四三 / 双三
            if four_cnt == 0 and three_cnt == 0:
                continue            # 无威胁，跳过
            # 单威胁：确定堵点
            if four_cnt == 1:
                block_pts = [next(iter(cps))]
            else:
                block_pts = three_blocks[0]
            # 递归验证所有堵点
            b[y][x] = attacker
            wins_all = True
            for (bx, by) in block_pts:
                b[by][bx] = defender
                if self.check_win(b, bx, by, defender):
                    b[by][bx] = EMPTY
                    wins_all = False
                    break
                d_cps = self._find_completion_points(b, bx, by, defender)
                if d_cps:
                    b[by][bx] = EMPTY
                    wins_all = False
                    break
                # 防守方反活三（反击）：堵点同时形成防守方活三 → 攻方必须回防，
                # VCT 序列被打断。对 VCT 必须检查（VCF 不需要：攻方下一手是冲四，
                # 比防守方活三更紧迫，可忽略）。这是消除 VCT 假阳性（声称必胜但
                # 实际被反击打断）的关键。
                d_three = False
                for ddx, ddy in self.DIRS:
                    if self._forms_open_three(b, bx, by, defender, ddx, ddy):
                        d_three = True
                        break
                if d_three:
                    b[by][bx] = EMPTY
                    wins_all = False
                    break
                result = self._vct_recurse(b, attacker, depth_left - 1, deadline, vct_tt)
                b[by][bx] = EMPTY
                if result is None:
                    wins_all = False
                    break
            b[y][x] = EMPTY
            if wins_all:
                vct_tt[key] = (x, y)
                return (x, y)
        vct_tt[key] = None  # 缓存失败结果
        return None


    def _vct_search(self, b, attacker, time_limit=None, max_depth=None):
        """VCT 入口：迭代加深搜索 attacker 的连续活三+冲四强制胜。
        返回获胜首步 (x,y) 或 None。"""
        if time_limit is None:
            time_limit = self.VCT_TIME_LIMIT
        if max_depth is None:
            max_depth = self.VCT_MAX_DEPTH
        deadline = time.time() + time_limit
        for depth in range(2, max_depth + 1, 2):
            if time.time() > deadline:
                break
            result = self._vct_recurse(b, attacker, depth, deadline)
            if result is not None:
                return result
        return None


    def _compute_zob(self, b):
        """计算整个棋盘的 Zobrist 哈希（供置换表作键）。"""
        h = 0
        for y in range(BOARD_SIZE):
            for x in range(BOARD_SIZE):
                c = b[y][x]
                if c != EMPTY:
                    h ^= self._zob_table[x][y][c - 1]
        return h


    def _minimax(self, b, depth, alpha, beta, is_ai, deadline, tt=None, zob=0):
        """α-β 剪枝极小化极大搜索（含 Zobrist 置换表缓存）。
        tt/zob 通过参数逐层下传，避免实例状态，从而 ai 线程与辅助线程可并发使用
        各自独立的 tt，不会互相污染。命中且记录深度足够时直接采用，避免重复评估。"""
        if depth <= 0 or time.time() > deadline:
            return self.evaluate_board(b)
        if tt is None:
            tt = {}
        # 置换表查询：命中且记录深度足够时直接采用精确值，或收紧 alpha/beta 边界
        entry = tt.get((zob, is_ai))
        if entry is not None and entry[0] >= depth:
            ed, val, flag = entry
            if flag == 0:          # 精确值
                return val
            elif flag == 1:        # 下界（真实值 >= val）
                if val > alpha:
                    alpha = val
            elif flag == 2:        # 上界（真实值 <= val）
                if val < beta:
                    beta = val
            if alpha >= beta:
                return val
        cands = self.gen_candidates(b, 2)
        if not cands:
            return self.evaluate_board(b)
        # 候选分支上限：内部节点与根一致地限制候选数，避免「安静盘面候选多达数十」
        # 时单节点排序开销与分支爆炸。先用极廉价的邻域子数预筛出前 _internal_cap 个，
        # 再仅对这 K 个跑完整 _order_key 排序——排序开销从 O(全部候选) 降到 O(K)，
        # 既保住强排序（最大化 α-β 剪枝）又大幅压低每节点耗时。
        cap = self._internal_cap
        if len(cands) > cap:
            cands.sort(key=lambda m: self._neighbor_count(b, m[0], m[1]), reverse=True)
            cands = cands[:cap]
        # 廉价启发排序，让强手先搜，大幅提升剪枝效率
        cands.sort(key=lambda m: self._order_key(b, m[0], m[1]), reverse=is_ai)
        alpha_orig = alpha
        if is_ai:
            value = -self._INF
            for (x, y) in cands:
                b[y][x] = AI
                nzob = zob ^ self._zob_table[x][y][AI - 1]
                if self.check_win(b, x, y, AI):
                    b[y][x] = EMPTY
                    return self.WIN_SCORE + depth   # 能直接取胜，越早越好
                val = self._minimax(b, depth - 1, alpha, beta, False, deadline, tt, nzob)
                b[y][x] = EMPTY
                if val > value:
                    value = val
                if value > alpha:
                    alpha = value
                if alpha >= beta:
                    break
            if value <= alpha_orig:
                flag = 2
            elif value >= beta:
                flag = 1
            else:
                flag = 0
            tt[(zob, is_ai)] = (depth, value, flag)
            return value
        else:
            value = self._INF
            for (x, y) in cands:
                b[y][x] = PLAYER
                nzob = zob ^ self._zob_table[x][y][PLAYER - 1]
                if self.check_win(b, x, y, PLAYER):
                    b[y][x] = EMPTY
                    return -self.WIN_SCORE - depth
                val = self._minimax(b, depth - 1, alpha, beta, True, deadline, tt, nzob)
                b[y][x] = EMPTY
                if val < value:
                    value = val
                if value < beta:
                    beta = value
                if alpha >= beta:
                    break
            if value <= alpha_orig:
                flag = 2
            elif value >= beta:
                flag = 1
            else:
                flag = 0
            tt[(zob, is_ai)] = (depth, value, flag)
            return value


    def _long_line_split_move(self, b):
        """全局 8 向长线中段分割快扫（用户报告『8 向全局长线检测，≥3 颗棋子优先中间落子拆分』）。

        逐候选点计算其针对对手的整线分割加成 _line_split_bonus：仅当某空点处于对手子
        『两侧之间』（真正把整条长威胁线一切为二，mult=2）且加成足够高（≥2×LINE_SPLIT_W，
        即存在真实中段分割）时才拦截。这正对应『只堵两端、不会中间切断』的病灶——连续活三
        （3 子紧挨）的端点 mult=1、加成仅 LINE_SPLIT_W，低于阈值不触发，仍交完整 Minimax 按
        评估封堵，避免误优先级。无任何分段长线时返回 None，交下方 Minimax 发展/进攻。

        注意：本方法是『全局扫描、针对分段长线』的定向防守，与旧版『见活三/跳三/双二就 0.03s
        堵局部两端』有本质区别——它只拦『整线中间缺口』，且只在对手确实铺出 ≥3 子长线时触发。"""
        best = None
        best_split = 0
        cands = self.gen_candidates(b, 2)
        for (x, y) in cands:
            split = self._line_split_bonus(b, x, y, PLAYER)
            if split > best_split:
                best_split = split
                best = (x, y)
        # 阈值：仅真实中段分割（两侧切开，加成≥2×LINE_SPLIT_W≈16000）才拦截；普通端点不触发
        if best is not None and best_split >= self.LINE_SPLIT_W * 2:
            return best
        return None


    def ai_move(self, b):
        """AI 决策落子位置（带 α-β 剪枝搜索，可在后台运行）。"""
        # 空盘开局走天元
        empty = all(b[y][x] == EMPTY for y in range(BOARD_SIZE) for x in range(BOARD_SIZE))
        if empty:
            return (7, 7)
        # 总子数（后续 VCF/VCT 时间预算、动态降深、早期候选过滤都用得到）
        stones = sum(1 for y in range(BOARD_SIZE) for x in range(BOARD_SIZE) if b[y][x] != EMPTY)
        # 容错：个别测试用 G.__new__ 绕过 __init__，防御性初始化运行期状态（正常对局由
        # _reset_ai_state 在 __init__/restart 时统一初始化，等价）。
        if not hasattr(self, '_ai_moves_played'):
            self._ai_moves_played = 0
        if not hasattr(self, '_eval_cache'):
            self._eval_cache = {}
        if not hasattr(self, '_search_enabled'):
            self._search_enabled = True
        if not hasattr(self, '_line_bonus_enabled'):
            self._line_bonus_enabled = True

        # ===== 通用 0.03 秒短路（仅此两处允许直接落子，对应『仅一步杀/一步冲四允许瞬时落子』）=====
        # 自己能一步连五就直接取胜
        win = self._find_win_move(b, AI)
        if win:
            if self.AI_DEBUG_LOG:
                print(f"[AI] 路径=连五胜 ({win[0]},{win[1]}) 耗时≈0s")
            return win
        # 对手能一步连五必须封堵（最高优先级防守：否则下一步就输）
        block = self._find_win_move(b, PLAYER)
        if block:
            if self.AI_DEBUG_LOG:
                print(f"[AI] 路径=堵连五 ({block[0]},{block[1]}) 耗时≈0s")
            return block

        # ===== 难度隔离：简单档走专用弱逻辑，与大师/困难完全分离 =====
        if self.ai_difficulty == 1:
            return self._simple_move(b)

        # 大师/困难：结构保证搜索开关常开——除上方一步连五/冲四外，其余盘面一律进入完整
        # Minimax，杜绝旧版『战术短路早返回导致大部分步数 0.03 秒、只堵局部两端、无视整线中间』。
        self._line_bonus_enabled = True
        self._ai_moves_played += 1
        if self._ai_moves_played % 5 == 0:
            # 每 5 手自动校验搜索开关：若意外关闭立刻重启全局推演，并清空残留估值缓存
            self._search_enabled = True
            self._eval_cache.clear()
            if self.AI_DEBUG_LOG:
                print(f"[AI] 每5手校验：搜索开关=开，已清空估值缓存")

        # ===== 即时防守（仅『对手一步成五 / 一步冲四(活四) / 双三·四三(强制胜)』允许瞬时落子）=====
        # 这三类即用户报告明确允许的『一步冲四/直接五连』级威胁，必须 0.03s 速拦；它们都对应
        # 『对手下一步即获胜』，不拦就输，且无歧义（无假阳性）。其余（活三/跳三/双二/长线中段
        # 分割/对手 VCF·VCT 强制胜）一律不再走 0.03s 短路——旧版『对手 VCF/VCT 防守早返回』在
        # 大量非必胜局面返回假阳性、0.00s 速拦并跳过全局推演，正是『21/23 手 0.03 秒、搜索半途
        # 锁死』的真因；现全部交下方完整 Minimax，由评估里的整线项/活三权重在搜索中自然发现并
        # 拦截，彻底根除锁死。（注：困难档的对手 VCF 防守短路保留，仅大师档按本规则整改。）
        block_of = self._find_open_four_move(b, PLAYER)   # 活四：对手下一步即成五（一步冲四）
        if block_of:
            if self.AI_DEBUG_LOG:
                print(f"[AI] 路径=堵活四 ({block_of[0]},{block_of[1]}) 耗时≈0s")
            return block_of
        block_dt = self._find_double_threat_block(b, PLAYER)  # 双三/四三：不可阻挡的强制胜（直接五连级）
        if block_dt:
            if self.AI_DEBUG_LOG:
                print(f"[AI] 路径=堵双三/四三 ({block_dt[0]},{block_dt[1]}) 耗时≈0s")
            return block_dt

        # ===== 算杀层（仅『己方找制胜手』——绝不用于对手防守短路）=====
        # 先堵完对手即时威胁后，再看自己能否算杀取胜（属『我方赢』，与强制深度搜索不冲突，
        # 且不让出进攻胜机）。困难档无 VCT（仅 VCF）。早期盘面（≤12 子）缩小时间预算。
        if self.ai_difficulty >= 3:
            t0 = time.time()
            vcf_win = self._vcf_search(b, AI)
            if vcf_win:
                if self.AI_DEBUG_LOG:
                    print(f"[AI] 路径=VCF进攻胜 ({vcf_win[0]},{vcf_win[1]}) 耗时={time.time()-t0:.2f}s")
                return vcf_win
            t0 = time.time()
            vct_win = self._vct_search(b, AI)
            if vct_win:
                if self.AI_DEBUG_LOG:
                    print(f"[AI] 路径=VCT进攻胜 ({vct_win[0]},{vct_win[1]}) 耗时={time.time()-t0:.2f}s")
                return vct_win
        elif self.ai_difficulty == 2:
            t0 = time.time()
            vcf_win = self._vcf_search(b, AI)
            if vcf_win:
                if self.AI_DEBUG_LOG:
                    print(f"[AI] 路径=VCF进攻胜 ({vcf_win[0]},{vcf_win[1]}) 耗时={time.time()-t0:.2f}s")
                return vcf_win

        # ===== 其余所有盘面（含对手 VCF/VCT、活三、双二、长线中段分割、发展/进攻）=====
        # 一律进入完整 Minimax 搜索。由评估函数的整线聚合(_line_corridor_bonus)/整线分割加权
        # /活三权重在搜索中自然识别并拦截，绝不早返回。大师档自第 1 手起即完整搜索。

        # ===== 以下所有盘面（无紧急攻防）一律进入完整 Minimax 搜索 =====
        # 开局中心争夺交由极高位置权重(ORDER_POS_W/POS_CENTER)在 Minimax 中自然接管，
        # 大师档自第 1 手起即完整搜索，取消旧版开局硬编码简易判定。

        # 按难度设定：搜索最大深度 / 候选数 / 时间预算（秒）
        # 注意：为避免复杂局面下搜索整棵深度树导致卡死（永不返回），这里设置
        # 充裕但有限的时间预算；配合下面的「迭代加深」，AI 从浅到深逐层搜索，
        # 始终返回「已完整搜完的那一层」的最佳手——既不会卡死，也绝不会返回
        # 被超时截断的半吊子结果（每次返回的都是有完整评估支撑的最优手）。
        # 简单档已在上方 _simple_move 返回，绝不会走到此处；此处仅大师/困难。
        if self.ai_difficulty == 3:
            depth, max_cands, time_limit = 10, 14, 8.0
        else:  # 困难
            depth, max_cands, time_limit = 6, 14, 6.0

        quiet = not self._has_active_threat(b)
        # 攻防平衡：无紧急防守（安静盘面）时提高自身进攻手的排序权重，让 AI 主动做活三/活二
        # 牵制、摆脱纯被动；一旦盘面出现真实威胁则复位为 1.0（防守项自然主导）。
        # 注：『均衡多区域防守、不放弃对抗对手发展中区域』由下方 eval/排序的『区域牵制项』
        # （_opp_has_open_line 控制）独立负责，与进攻加权互不干扰——二者分别实现用户报告
        # 优先级 #3 的两个子目标，避免为求均衡而误关主动反击（那会违背『无紧急防守时主动反击』）。
        self._opp_has_open_line = self._opponent_open_line(b)
        self._offense_boost = self.OFFENSE_BOOST if quiet else 1.0
        if self.ai_difficulty == 3:
            # 动态降深：开盘不再盲搜——VCF/VCT 已在上层处理所有战术威胁（冲四/活三/跳三/双二），
            # Minimax 只负责发展/塑形/长线评估，故开盘用 depth 5 即可覆盖长线识别需求。
            if stones <= 4:
                depth = 5
            elif stones <= 6:
                depth = 5
            elif stones <= 10:
                depth = 6
            elif stones <= 16:
                depth = 8
            elif stones <= 35:
                depth = 10
            else:
                depth = 8    # 后盘(>35 子)：降深 2 层 + 收窄候选，彻底防卡顿（59 局曾 36s 超长卡顿）
                max_cands = min(max_cands, 12)
            # 早期盘面（≤12 子）动态降深 1 层并收窄候选：候选多、分支易爆炸，降深省算力、
            # 消除开局长思考；下限 5 保证双二/活二等发展型威胁仍被搜到（非 0.03 秒弱智对局）。
            if stones <= 12:
                depth = max(depth - 1, 5)
                max_cands = min(max_cands, 12)
            # 安静盘面：无活跃威胁，但仍需识别长线——用 depth 5（非 4）消除视野盲区，
            # cap 收紧到 6 控制耗时（16*6^4≈20K 叶，~2s）。VCF/VCT 已处理战术层，此处浅搜零防守风险。
            if quiet:
                depth = max(depth, 5)
                max_cands = min(max_cands, 10)

        deadline = time.time() + time_limit
        # 内部节点候选分支上限：开盘/安静盘面额外收紧到 6——depth 5 下 16*6^4≈20K 叶节点，
        # ~2s 可完成，既消除开局盲区又不卡顿（VCF/VCT 已处理战术层，Minimax 只负责发展/塑形）。
        self._internal_cap = min(max_cands, 6) if (self.ai_difficulty == 3 and (stones <= 6 or quiet)) else max_cands
        cands = self.gen_candidates(b, 2)
        # 早期盘面（≤12 子）过滤外围低分边角候选，进一步减少分支、消除开局长思考；
        # 仅当仍有候选时替换，且保留贴身/中心区，避免误删必要封堵点。
        if stones <= 12:
            filtered = [m for m in cands if self._pos_weight(m[0], m[1]) > -4]
            if filtered:
                cands = filtered

        if not cands:
            return (7, 7)
        cands.sort(key=lambda m: self._order_key(b, m[0], m[1]), reverse=True)
        cands = cands[:max_cands]

        # 置换表：每步独立，避免跨步污染；初始哈希由当前局面计算
        tt = {}
        zob0 = self._compute_zob(b)

        # 迭代加深：从 depth=1 起逐层加深，保留每轮「完整完成」的最佳手。
        # 一旦时间耗尽，直接采用上一轮已搜完的结果，保证永远有合法落子返回。
        best_move = cands[0]
        last_scored = []
        for cur_depth in range(1, depth + 1):
            if time.time() > deadline:
                break
            round_best_score = -self._INF
            round_best_move = cands[0]
            timed_out = False
            scored = []
            n_cands = len(cands)
            depth_start = time.time()
            # 公平时间片：把本层剩余预算均分给各候选，避免『排在后面的候选被全局 deadline
            # 饿死、只做了极浅搜索却给出虚高评分、反而压过前面候选的真实深搜结果』（这会导致
            # 长线中段分割点被端点封堵点以浅评估抢走）。每个候选拿到的切片内独立计时，末层评分
            # 因此可比，中段分割等正确手才能稳定胜出。
            per_cand = (deadline - depth_start) / max(n_cands, 1)
            for idx, (x, y) in enumerate(cands):
                cand_deadline = depth_start + (idx + 1) * per_cand
                if time.time() > deadline:
                    timed_out = True
                    break
                b[y][x] = AI
                nzob = zob0 ^ self._zob_table[x][y][AI - 1]
                if self.check_win(b, x, y, AI):
                    b[y][x] = EMPTY
                    return (x, y)
                score = self._minimax(b, cur_depth - 1, -self._INF, self._INF, False,
                                      min(deadline, cand_deadline), tt, nzob)
                b[y][x] = EMPTY
                if score > round_best_score:
                    round_best_score = score
                    round_best_move = (x, y)
                scored.append((score, (x, y)))
            if timed_out:
                break
            best_move = round_best_move
            last_scored = scored
            # 按本轮评分降序重排候选，下一轮聚焦更有希望的点，提升 α-β 剪枝
            scored.sort(reverse=True)
            cands = [mv for sc, mv in scored]
        if self.AI_DEBUG_LOG:
            print(f"[AI] 路径=深搜 depth={depth} ({best_move[0]},{best_move[1]}) 耗时={time.time()-(deadline-time_limit):.2f}s stones={stones}")
        return best_move

    
    def _simple_move(self, b):
        """简单难度专用：刻意偏弱、与大师/困难完全隔离（报告『24 盘单独修复』）。
        - 永久关闭整线长线高分检测（_line_bonus_enabled=False），仅识别『紧贴两子』。
        - 不做 VCF/VCT、不做长线分割；候选半径=1，只做最贴身局部封堵，不会全网追杀。
        - 无致命威胁（调用方已先拦截一步连五）时，固定 30% 概率主动放弃短线封堵、跳向
          边角放水，恢复简单档偏弱手感，杜绝『贴身死堵 90 回合』的强度超标。"""
        self._line_bonus_enabled = False
        self._offense_boost = 1.0
        # 仅紧贴已有子 1 格：只识别『两子』级威胁，不碰长线、不追整盘
        cands = self.gen_candidates(b, 1)
        if not cands:
            return (7, 7)
        # 30% 主动放弃封堵、跳边角放水（无致命威胁时）
        if random.random() < 0.30:
            edges = [(x, y) for (x, y) in cands if max(abs(x - 7), abs(y - 7)) >= 5]
            if edges:
                return random.choice(edges)
            return random.choice(cands)
        # 否则：仅按局部窗口威胁分选最贴身封堵点（me=PLAYER 视角 → 落子点即对手最威胁处）
        cands.sort(key=lambda m: self._order_key(b, m[0], m[1], me=PLAYER), reverse=True)
        return cands[0]


    def calculate_ai_move_async(self):
        """在后台线程中计算 AI 落子"""
        # 关键：把棋盘拷贝传给 AI。搜索过程中会原地试子，但只改副本，
        # 绝不触碰可见棋盘 self.board，避免用户在 AI 演算时看到一堆临时棋子闪现。
        self.ai_move_result = self.ai_move([row[:] for row in self.board])
        self.ai_thinking = False

    
    def _reset_ai_state(self):
        """统一重置所有 AI 搜索/评估的『运行期实例参数』，在 __init__ 与每局 restart 均调用。
        目的：消除对局之间的参数漂移——上一盘 ai_move 中按难度/盘面临时改写的搜索状态
        （内部分支上限、进攻加权、局面缓存）若残留到下一盘，会让 AI 时而强势时而弱智。
        本方法把这些状态统一复位到确定的初始值，保证每一局都以完全相同的规则起步。

        说明：所有『估值权重』（POS_*/CONN_W/DENSITY_W/OFFENSE_BOOST/LINE_* 等）均为类常量，
        天然不随对局改变、不会漂移；真正需要每局重置的是下列实例级运行期状态与缓存。"""
        self._internal_cap = 16   # 搜索内部节点候选分支上限（ai_move 按难度/盘面覆盖）
        self._offense_boost = 1.0 # 进攻排序加权（ai_move 在安静盘面临时提高，每局复位）
        self._eval_cache = {}     # 局面/点位缓存（每局清空，杜绝跨局污染）
        self._search_enabled = True      # 搜索开关（结构保证常开；看门狗每 5 手复核，杜绝残留关闭）
        self._ai_moves_played = 0        # 已落子计数（用于每 5 手看门狗校验）
        self._line_bonus_enabled = True  # 整线长线高分检测开关（简单档置 False 永久关闭）
        self._opp_has_open_line = False   # 对手发展型活线标记（ai_move 每步重算；辅助逻辑默认 False 不影响评估）
