# -*- coding: utf-8 -*-
"""必赢辅助（AssistMixin）：与大师同构的辅助推荐点计算及必胜/必败标注。"""
import pygame
import math
import time
import random
import json
import os
from datetime import datetime

from .constants import *


class AssistMixin:

    def _assist_minimax(self, b, depth, alpha, beta, is_me_turn, deadline, me):
        """玩家视角 α-β 搜索：is_me_turn=True 时轮到 me 落子（最大化）。
        候选排序复用大师的 _order_key（局部窗口 + 整线分割 + 中心偏置），
        并按运行期 _internal_cap 预筛分支——与 ai_move 同强度、同性能，
        彻底替换原先昂贵的 _evaluate_for 全板排序（既弱又慢）。"""
        if depth <= 0 or time.time() > deadline:
            return self._evaluate_for(b, me)
        cands = self.gen_candidates(b, 2)
        if not cands:
            return self._evaluate_for(b, me)
        opp = AI if me == PLAYER else PLAYER
        # 内部节点分支上限：与 ai_move 一致的 _internal_cap 预筛——候选多时用极廉价的
        # 邻域子数先挑前 K 个，再仅对这 K 个跑完整 _order_key 排序，压低单节点开销。
        cap = self._internal_cap
        if len(cands) > cap:
            cands.sort(key=lambda m: self._neighbor_count(b, m[0], m[1]), reverse=True)
            cands = cands[:cap]
        # 按「轮到谁走」的视角排序并始终降序：把当前方最强的着法先试，
        # 既提升 α-β 剪枝效率，也确保对手的制胜手不会被提前剪掉（否则会误报必胜）。
        persp = me if is_me_turn else opp
        cands.sort(key=lambda m: self._order_key(b, m[0], m[1], persp), reverse=True)
        if is_me_turn:
            value = -self._INF
            for (x, y) in cands:
                b[y][x] = me
                if self.check_win(b, x, y, me):
                    b[y][x] = EMPTY
                    return self.WIN_SCORE + depth
                val = self._assist_minimax(b, depth - 1, alpha, beta, False, deadline, me)
                b[y][x] = EMPTY
                if val > value:
                    value = val
                if value > alpha:
                    alpha = value
                if alpha >= beta:
                    break
            return value
        else:
            value = self._INF
            for (x, y) in cands:
                b[y][x] = opp
                if self.check_win(b, x, y, opp):
                    b[y][x] = EMPTY
                    return -self.WIN_SCORE - depth
                val = self._assist_minimax(b, depth - 1, alpha, beta, True, deadline, me)
                b[y][x] = EMPTY
                if val < value:
                    value = val
                if value < beta:
                    beta = value
                if alpha >= beta:
                    break
            return value


    def _assist_search_params(self):
        """必赢辅助的搜索参数：随难度挂钩，与 AI 同档同深度，才能和大师真正对线。"""
        if self.ai_difficulty == 1:      # 简单
            return (2, 10, 0.6)
        elif self.ai_difficulty == 3:    # 大师：搜 12 层，充裕但有限的时间预算（配合迭代加深，绝不卡死）
            return (12, 16, 12.0)
        else:                            # 困难
            return (6, 14, 6.0)


    def _assist_suggest(self, b, me):
        """返回玩家当前最优落子点：(x, y, winning, losing)。
        逻辑与大师 ai_move 同构：即时连五/活四/冲四算杀(VCF/VCT) + 战术短路层
        (活四/双三/活三/跳三/双二封堵、开局争中心、主动做活三) + 动态深度 α-β 搜索。
        复用大师的全部启发（_order_key 排序、_internal_cap、_offense_boost、动态降深），
        使辅助推荐与大师同强度，不再因排序弱/缺战术层而给出次优手。

        胜负标记语义（关键修正，避免误报）：
        - winning(必胜)：玩家自身有强制胜（连五 / 活四 / VCF / VCT）。由威胁空间搜索判定，
          玩家先手、无轮次错位，可靠。
        - losing(必败)：仅两种可靠来源——①明确必败形：对手已有 ≥2 个互异成五点（活四
          成型，堵不完），任何难度都能识别；②「轮次正确的」α-β 搜索评分判负。VCF/VCT
          防守层假设对手先手、单威胁也会报"胜"（假阳性），只用于「定位封堵点」，绝不
          用于判定必败，杜绝把可解威胁（如可封堵的活三）标成必败。
        - 着法：优先采用战术短路层 / VCF/VCT 防守层给出的精确封堵点（与大师同强度、零漏防），
          否则采用 α-β 搜索最佳手。"""
        opp = AI if me == PLAYER else PLAYER
        # 每次建议统一重置搜索运行期状态，消除跨步/跨线程参数漂移（与每局 restart 同机制）
        self._reset_ai_state()
        # 空盘开局走天元
        empty = all(b[y][x] == EMPTY for y in range(BOARD_SIZE) for x in range(BOARD_SIZE))
        if empty:
            return (7, 7, False, False)

        # ---- 必胜判定（玩家先手，威胁空间搜索可靠，立即返回）----
        win = self._find_win_move(b, me)
        if win:
            return (win[0], win[1], True, False)
        of = self._find_open_four_move(b, me)
        if of:
            return (of[0], of[1], True, False)
        if self.ai_difficulty >= 3:
            vcf_win = self._vcf_search(b, me)
            if vcf_win:
                return (vcf_win[0], vcf_win[1], True, False)
            vct_win = self._vct_search(b, me)
            if vct_win:
                return (vct_win[0], vct_win[1], True, False)

        # ---- 战术短路层（与大师同序）：优先确定「精确封堵点」forced_move ----
        # 层序关键：战术层的精确封堵点（如双三交点）必须优先于 VCF/VCT 防守层——
        # 对手视角算杀假设对手先手，单威胁也会报"胜"（假阳性），只能作兜底不能抢占。
        forced_move = None
        # 必败判定（轮次正确）：对手已有 ≥2 个互异的一步成五点（活四已成型），
        # 玩家先手只能堵一个，必败。自身即时反杀已在上方必胜层排除。
        opp_win_pts = []
        for yy in range(BOARD_SIZE):
            for xx in range(BOARD_SIZE):
                if b[yy][xx] == EMPTY:
                    b[yy][xx] = opp
                    if self.check_win(b, xx, yy, opp):
                        opp_win_pts.append((xx, yy))
                    b[yy][xx] = EMPTY
        forced_losing = len(opp_win_pts) >= 2
        # 对手一步连五 → 必须封堵（多点时堵排序评分最高的，最顽强抵抗）
        if opp_win_pts:
            forced_move = opp_win_pts[0] if len(opp_win_pts) == 1 else max(
                opp_win_pts, key=lambda m: self._order_key(b, m[0], m[1], me))
        # 对手一步形成活四 → 抢先堵住成四点
        if forced_move is None:
            block_of = self._find_open_four_move(b, opp)
            if block_of:
                forced_move = block_of
        # 对手双威胁点（双三/四三，多线交汇必杀）→ 封堵交点
        if forced_move is None:
            block_dt = self._find_double_threat_block(b, opp)
            if block_dt:
                forced_move = block_dt
        # 对手活三 → 堵延伸点
        if forced_move is None:
            block_ot = self._find_open_three_move(b, opp)
            if block_ot:
                forced_move = block_ot
        # 对手跳活三 → 堵缺口
        if forced_move is None:
            block_jt = self._find_jump_three_move(b, opp)
            if block_jt:
                forced_move = block_jt
        # 对手双活二交叉（下一步即双三杀）→ 堵交点
        if forced_move is None:
            block_dt2 = self._find_double_two_block(b, opp)
            if block_dt2:
                forced_move = block_dt2
        # ---- VCF/VCT 防守兜底：战术层未命中时，用算杀定位深层组合威胁的封堵点 ----
        if forced_move is None:
            if self.ai_difficulty >= 3:
                opp_vcf = self._vcf_search(b, opp, time_limit=self.VCF_DEFENSE_TIME, max_depth=15)
                if opp_vcf:
                    forced_move = opp_vcf
                else:
                    opp_vct = self._vct_search(b, opp, time_limit=self.VCT_DEFENSE_TIME, max_depth=10)
                    if opp_vct:
                        forced_move = opp_vct
            elif self.ai_difficulty == 2:
                opp_vcf = self._vcf_search(b, opp, time_limit=self.VCF_DEFENSE_TIME, max_depth=15)
                if opp_vcf:
                    forced_move = opp_vcf
        # 开局中心争夺：玩家自身落子数 < OPENING_MOVES 时，强制天元 5x5 中心区贴身落子
        if forced_move is None:
            me_stones = sum(row.count(me) for row in b)
            if me_stones < self.OPENING_MOVES:
                opening = self._opening_move(b)
                if opening:
                    forced_move = opening
        # 进攻层：对手无紧急威胁时主动创造自身威胁（活三/跳三/双活二），困难/大师档启用
        if forced_move is None and self.ai_difficulty >= 2:
            atk = self._find_make_three_move(b, me)
            if atk:
                forced_move = atk

        # ---- 动态深度 α-β 搜索：确定最终着法 + 必败标记（轮次正确）----
        max_depth, max_cands, time_limit = self._assist_search_params()
        stones = sum(1 for y in range(BOARD_SIZE) for x in range(BOARD_SIZE) if b[y][x] != EMPTY)
        quiet = not self._has_active_threat(b)
        # 攻防平衡：无活跃威胁（安静盘面）时提高自身进攻手排序权重，主动做活三/活二牵制；
        # 一旦出现真实威胁则复位为 1.0（防守项自然主导）。
        self._offense_boost = self.OFFENSE_BOOST if quiet else 1.0
        if self.ai_difficulty == 3:
            # 动态降深：开盘/安静盘面用 depth 5（非 3）覆盖长线识别，配合 cap 控制耗时
            if stones <= 4:
                max_depth = 5
            elif stones <= 6:
                max_depth = 5
            elif stones <= 10:
                max_depth = 7
            elif stones <= 16:
                max_depth = 9
            else:
                max_depth = 12
            if quiet:
                max_depth = max(max_depth, 5)
                max_cands = min(max_cands, 10)
            # 内部节点分支上限：开盘/安静盘面收紧到 6，控制耗时（VCF/VCT 已处理战术层）
            self._internal_cap = min(max_cands, 6) if (stones <= 6 or quiet) else max_cands
        else:
            self._internal_cap = max_cands

        deadline = time.time() + time_limit
        cands = self.gen_candidates(b, 2)
        if not cands:
            if forced_move:
                return (forced_move[0], forced_move[1], False, False)
            return (7, 7, False, False)
        cands.sort(key=lambda m: self._order_key(b, m[0], m[1], me), reverse=True)
        cands = cands[:max_cands]

        best_score = -self._INF
        best_move = cands[0]
        winning = False

        # === 迭代加深：从 depth=1 开始，每次 +1，直到 max_depth 或超时 ===
        # 深度 1 只需几十毫秒就能扫完所有候选，保证不会因超时只评估了第一个。
        # 随着深度增加，逐步缩小候选范围，集中算力深搜最有希望的点。
        cand_moves_global = None
        cand_scores_global = None
        for cur_depth in range(1, max_depth + 1):
            if time.time() > deadline:
                break

            # 按上一轮评分重新排序（首轮用静态排序），深层缩小候选范围
            if cur_depth > 1 and cand_moves_global is not None:
                paired = [(s, m) for m, s in zip(cand_moves_global, cand_scores_global)]
                paired.sort(reverse=True)
                # 深层只保留 top half 候选，节省时间
                active_cands = min(max_cands, max(4, len(paired) // 2)) if cur_depth >= 4 else max_cands
                cands = [m for s, m in paired[:active_cands]]
                cand_scores_global = [s for s, m in paired[:active_cands]]

            round_best_score = -self._INF
            round_best_move = cands[0]
            cand_moves_global = list(cands)
            cand_scores_global = []

            for (x, y) in cands:
                if time.time() > deadline:
                    break
                b[y][x] = me
                # 落子即连五 -> 必胜（任何深度都能立即发现）
                if self.check_win(b, x, y, me):
                    b[y][x] = EMPTY
                    return (x, y, True, False)
                # 形成活四 -> 对手必输，必胜
                if self._forms_open_four(b, x, y, me):
                    b[y][x] = EMPTY
                    return (x, y, True, False)
                score = self._assist_minimax(b, cur_depth - 1, -self._INF, self._INF,
                                            False, deadline, me)
                b[y][x] = EMPTY
                cand_scores_global.append(score)
                if score > round_best_score:
                    round_best_score = score
                    round_best_move = (x, y)
                if score > best_score:
                    best_score = score
                    best_move = (x, y)

            # 本轮完成：用本轮结果无条件覆盖全局最佳（更深的搜索更准确）
            if cand_scores_global:  # 本轮至少评估了1个候选
                best_score = round_best_score
                best_move = round_best_move

        winning = best_score >= self.WIN_SCORE - 5000
        # 必败 = 明确必败形（对手活四，≥2 成五点，任何难度都可靠）或轮次正确的搜索评分判负
        losing = forced_losing or best_score <= -self.WIN_SCORE + 10000
        final_move = forced_move if forced_move is not None else best_move
        return (final_move[0], final_move[1], winning, losing)


    def calculate_assist_async(self):
        """后台线程：计算必赢辅助推荐点（只操作棋盘副本，不触碰可见棋盘）。"""
        self.assist_hint = self._assist_suggest([row[:] for row in self.board], PLAYER)
        self.assist_thinking = False
