# -*- coding: utf-8 -*-
"""GomokuGame 主类：组装各职责 mixin，持有 AI 调参常量与游戏主流程（__init__/菜单/悔棋/重开/事件循环 run）。"""
import pygame
import sys
import math
import threading
import json
import os
import time
import random
from datetime import datetime

from .constants import *
from .managers import SoundManager, GameTimer, Statistics, ConfigManager, ThemeManager
from .evaluation import EvaluationMixin
from .threats import ThreatMixin
from .search import SearchMixin
from .assist import AssistMixin
from .render import RenderMixin
from .records import RecordMixin


class GomokuGame(EvaluationMixin, ThreatMixin, SearchMixin, AssistMixin, RenderMixin, RecordMixin):
    """五子棋游戏主类"""
    
    # 评分权重
    SCORE = {
        "FIVE": 1000000,      # 连五
        "FOUR": 100000,       # 活四
        "THREE": 10000,       # 活三
        "TWO": 1000,          # 活二
        "BLOCK_FOUR": 90000,  # 冲四
        "BLOCK_THREE": 9000,  # 眠三
        "BLOCK_TWO": 900      # 眠二
    }
    
    # ===================== 强 AI（α-β 剪枝搜索） =====================
    WIN_SCORE = 10_000_000      # 连五必胜
    FOUR_SCORE = 100_000        # 冲四/活四（单窗口，活四由两个窗口叠加约 20 万）
    OPEN_FOUR_SCORE = 500_000   # 活四（两端皆可延伸，≈双冲四，强烈必堵）
    OPEN_THREE_SCORE = 10_000   # 活三
    JUMP_THREE_SCORE = 5_000    # 跳活三（P_P P / P P_P，填缺口成四；单侧开放时仍为真威胁）
    THREE_SCORE = 1_000
    JUMP_TWO_SCORE = 800        # 跳二（P_P，潜伏威胁，高于普通二）
    TWO_SCORE = 100
    ONE_SCORE = 10
    _INF = float('inf')

    # ===================== 复合棋型评估新分值（Phase 3 复合评估） =====================
    # 基础棋型分值（无禁手，黑先手有天然优势）
    EVAL_FIVE = 100000           # 五连 → 直接胜负
    EVAL_OPEN_FOUR = 10000       # 活四 → 无解威胁
    EVAL_CHONG_FOUR = 1000       # 冲四 → VCF核心
    EVAL_OPEN_THREE = 300        # 活三 → VCV核心
    EVAL_SLEEP_THREE = 80        # 眠三 → 单向威胁
    EVAL_OPEN_TWO = 20           # 活二 → 基础铺垫
    EVAL_SLEEP_TWO = 5           # 眠二 → 弱铺垫
    # 黑棋先手优势全局补偿（压制黑棋扩张）
    BLACK_FIRST_ADV = 800
    # 一子双活二惩罚系数（多线交叉点：该点价值×2）
    DOUBLE_TWO_MULT = 2.0
    # 三子交叉多线额外惩罚
    CROSS_LINE_PENALTY = 150
    # 天元/中心枢纽点位额外加分
    CENTER_HUB_BONUS = 50
    # 孤立边角废子惩罚（无联动时总分扣减）
    ISOLATED_EDGE_PEN = 60

    # ===================== 大师强化：软性塑形项权重 =====================
    # 位置权重：以天元(7,7)为中心的对称梯度（切比雪夫距离），中心最高、边角为负，
    # 单调递减，杜绝开局/安静盘面漂向远端边角。
    POS_CENTER = 7       # 天元(dist=0)位置分峰值
    POS_STEP = 2         # 每远离中心一圈递减的分值（dist=7 边角 → 7-14=-7）
    EDGE_PENALTY = 4     # 最外围 2 圈(dist>=6)额外位置惩罚：压低边角基础分，无致命威胁不跟玩家去远端边缘
    POS_W = 1.0          # 位置项总权重
    ORDER_POS_W = 8      # 候选排序中的位置偏置权重：安静盘面据此把选点拉向中心
                         # （量级远小于任一真实棋型分，仅在攻防近似相等时决定选点）
    CONN_W = 4           # 自身连片（进攻）权重：奖励在己方优势线持续做活三/冲四
    DENSITY_W = 6        # 贴身分割（防守）权重：奖励贴身切割对手、抑制脱先远端边角（单侧面积，量级减半故放大）
    CONTEST_W = 50       # 区域牵制权重：对手有发展型活线（活二及以上）时，己方贴身对手的棋子给正向
                        # 贡献（距对手≤2 给 (3-距离)*CONTEST_W），抑制『脱先远端边角、放弃对抗对手发展中区域』。
                        # 量级远小于任一真实棋型分，仅作均衡多区域防守的牵制 nudges，绝不压过战术选点。
    LINE_CORRIDOR_W = 300  # 长线活通道聚合权重：把跨多段的长斜线/直线整体计为高威胁（见 _line_corridor_bonus）
    STACK_W = 40         # 对手活二叠加惩罚基数：活二越多越危险
    STACK_THRESH = 4     # 活二叠加触发阈值（已含重叠窗口的近似放大）
    DOUBLE_TWO_W = 20000   # 对手双活二交点（潜在双三强制胜前兆）惩罚：驱动 AI 在完整 Minimax
                        # 中主动封堵双二交点，不依赖 0.03s 速拦（与用户『仅 2 种场景瞬时落子』一致）。
                        # 量级≈2×活三（双二→双三=强制胜，威胁高于单活三），且仅当对手确布出双二配置时触发。
    DIRS = [(1, 0), (0, 1), (1, 1), (1, -1)]  # 四方向，供直线扫描/候选排序复用

    # ===================== 开局中心争夺（前两手硬编码加权） =====================
    OPENING_MOVES = 2          # AI 的第 1~2 手强制争夺中心（此期间只在中心区落子）
    OPENING_CENTER_R = 2       # 中心优选区半径（切比雪夫距离≤2，即以天元为心的 5x5 区）
    OPENING_EDGE_RING = 2      # 最外围 N 圈（两行两列）判为边角，开局绝不落子
    # ===================== 整线全局威胁：分割打分（横竖斜） =====================
    LINE_SPLIT_MIN = 3         # 一条活通道内对手子数 ≥ 此值 → 整线空位防守翻倍、鼓励中间分割
    LINE_SPLIT_W = 8000        # 整线分割防守加成基数（落在长威胁线的中间缺口价值远高于只堵一端，上调）
    VERTICAL_BONUS_W = 1.5     # 竖线长线威胁专项加权系数：竖线成型难度低、威胁大，额外放大
    DIAG_BONUS_W = 1.4        # 斜线长线威胁专项加权系数：斜长线更易被『只堵两端』漏判，额外放大（用户报告重点）
    # ===================== 攻防平衡 =====================
    OFFENSE_BOOST = 1.5        # 无紧急防守（安静盘面）时对「自身进攻手」的候选排序加权系数
                                 # （注：过高会让 AI 在『无紧急威胁』下优先造自己的形、无视对手发展，
                                 # 反而漏防双二/活二；保持 1.5 既主动进攻又不压过防守）

    # ===================== VCF / VCT 威胁空间搜索 =====================
    # VCF (Victory by Continuous Fours)：连续冲四强制胜。只搜冲四着法（对手必须应），
    # 树极窄（每层通常 1~5 分支），可搜 20+ 层，找到 Minimax 永远看不到的深度强制胜。
    VCF_MAX_DEPTH = 22         # VCF 最大搜索深度（半回合数：攻方冲四 + 守方堵 = 2 层/回合）
    VCF_TIME_LIMIT = 4.0       # VCF 时间预算（秒）；VCF 极快，通常远不到此限制
    # VCT (Victory by Continuous Threats)：连续活三+冲四强制胜。比 VCF 多了活三着法，
    # 活三有 2 个堵点（需都验证），树比 VCF 宽但远窄于全搜索。
    VCT_MAX_DEPTH = 12         # VCT 最大搜索深度
    VCT_TIME_LIMIT = 6.0       # VCT 时间预算（秒）
    VCT_DEFENSE_TIME = 4.0     # VCT 防守搜索时间预算（比进攻短，优先让进攻层跑完）
    VCF_DEFENSE_TIME = 2.5     # VCF 防守搜索时间预算
    # 调试日志：每手打印走了哪条决策路径（VCF胜/VCF防/VCT胜/VCT防/深搜/短路）
    AI_DEBUG_LOG = True

    
    def __init__(self):
        self.board = [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        self.history = []
        self.game_state = GAME_RUNNING
        self.current_player = PLAYER
        self.step = 0
        self.winner = EMPTY
        self.ai_difficulty = 3  # 1=简单，2=困难，3=大师（默认大师）
        self._reset_ai_state()   # 统一初始化 AI 搜索/评估运行期参数（与每局重开共用同一入口）

        self.sound_manager = SoundManager()
        self.timer = GameTimer()
        # Zobrist 置换表随机数（固定种子保证可复现，跨进程一致）
        _r = random.Random(20240724)
        self._zob_table = [[[_r.randint(1, 2**63 - 1) for _ in range(2)]
                            for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
        self.move_records = []  # 棋谱记录
        
        # 新增功能模块
        self.statistics = Statistics()  # 战绩统计
        self.config_manager = ConfigManager()  # 配置管理
        self.theme_manager = ThemeManager()  # 主题管理
        
        # AI 相关
        self.ai_thinking = False
        self.ai_move_result = None
        self.ai_thread = None

        # 必赢辅助相关（提示玩家当前最优落子点，并标注是否必胜）
        self.win_assist = False          # 是否开启必赢辅助
        self.assist_hint = None          # (x, y, winning, losing) 推荐点及是否必胜/必败
        self.assist_thinking = False     # 后台计算辅助建议中
        self.assist_thread = None
        
        # UI 相关
        self.popup_show = False
        self.popup_text = ""
        self.menu_open = False
        self.active_menu = None
        self.mouse_pos = (0, 0)
        self.hover_pos = None  # 鼠标悬停位置
        
        # 初始化 Pygame
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("五子棋 - 人机对战")
        self.clock = pygame.time.Clock()
        
        # 字体（强制使用支持 emoji 的字体）
        try:
            from gui_components import EmojiFont
            self.font_large = EmojiFont.get_font(60)
            self.font_menu = EmojiFont.get_font(24)
            self.font_popup = EmojiFont.get_font(32)
            self.font_small = EmojiFont.get_font(18)
            print("✓ 所有字体已使用 EmojiFont")
            
            # 测试 emoji 渲染
            test_surface = self.font_menu.render("测试", True, (0, 0, 0))
            print(f"✓ 字体测试 - 文字渲染宽度：{test_surface.get_width()}")
        except Exception as e:
            print(f"⚠️ EmojiFont 加载失败：{e}，使用备用方案")
            # 备用方案：使用 seguisym
            try:
                self.font_large = pygame.font.SysFont('seguisym', 60)
                self.font_menu = pygame.font.SysFont('seguisym', 24)
                self.font_popup = pygame.font.SysFont('seguisym', 32)
                self.font_small = pygame.font.SysFont('seguisym', 18)
                print("✓ 使用 Segoe UI Symbol 字体")
            except:
                # 最后的备用
                self.font_large = pygame.font.SysFont("microsoft yahei", 60)
                self.font_menu = pygame.font.SysFont("microsoft yahei", 24)
                self.font_popup = pygame.font.SysFont("microsoft yahei", 32)
                self.font_small = pygame.font.SysFont("microsoft yahei", 18)
                print("✓ 使用微软雅黑字体")
        
        # 菜单项
        self.main_menu = [
            {"name": "游戏", "items": [
                {"text": "新游戏", "shortcut": "F2"},
                {"text": "悔棋", "shortcut": "Ctrl+Z"},
                {"text": "-"},  # 分隔线
                {"text": "难度：简单", "sub": "✓" if self.ai_difficulty == 1 else ""},
                {"text": "难度：困难", "sub": "✓" if self.ai_difficulty == 2 else ""},
                {"text": "难度：大师", "sub": "✓" if self.ai_difficulty == 3 else ""},
                {"text": "必赢辅助", "sub": "关"},
                {"text": "切换主题", "sub": self.theme_manager.themes[self.theme_manager.current_theme]['name']},
                {"text": "-"},  # 分隔线
                {"text": "保存棋谱"},
                {"text": "查看战绩"},
                {"text": "-"},  # 分隔线
                {"text": "退出", "shortcut": "Alt+F4"}
            ]},
            {"name": "帮助", "items": [
                {"text": "关于"},
                {"text": "操作说明"}
            ]}
        ]
        
        # 菜单动画相关
        self.menu_animation = 0.0  # 0.0-1.0 完成度
        self.menu_animating = False
        self.menu_target_height = 0
        
        # GUI 组件
        self.popup = None  # 精美弹窗
        self.notification = None  # 通知提示
        self.piece_animations = []  # 棋子动画列表

    
    def check_menu_click(self, pos):
        """检查菜单点击（支持分隔线和更多功能）"""
        x, y = pos
        if y > MENU_HEIGHT:
            if self.active_menu is not None and self.menu_open:
                x0 = 12 + self.active_menu * 85
                items = self.main_menu[self.active_menu]["items"]
                for i, item_data in enumerate(items):
                    if item_data["text"] == "-":
                        continue  # 跳过分隔线
                    item_rect = pygame.Rect(x0 + 5, MENU_HEIGHT + 8 + i * 32 - 2, 190, 30)
                    if item_rect.collidepoint(pos):
                        self.menu_act(self.active_menu, i, item_data)
                        self.menu_open = False
                        self.active_menu = None
                        return True
            self.menu_open = False
            self.active_menu = None
            return False
        
        cx = 12
        for i, m in enumerate(self.main_menu):
            w = self.font_menu.size(m["name"])[0]
            if pygame.Rect(cx - 6, 2, w + 12, 24).collidepoint(pos):
                self.active_menu = i
                self.menu_open = not self.menu_open
                return True
            cx += w + 28
        
        self.active_menu = None
        self.menu_open = False
        return False

    
    def menu_act(self, m, i, item_data):
        """执行菜单动作（增强版）"""
        try:
            action = item_data["text"]
            
            if m == 0:  # 游戏菜单
                if action == "新游戏":
                    self.restart()
                elif action == "悔棋":
                    self.undo()
                elif action.startswith("难度："):
                    diff = {"难度：简单": 1, "难度：困难": 2, "难度：大师": 3}.get(action)
                    if diff:
                        self.set_difficulty(diff)
                        # 更新三个难度项的 ✓ 标记
                        for it in self.main_menu[0]["items"][3:6]:
                            it["sub"] = "✓" if it["text"] == action else ""
                elif action == "必赢辅助":
                    self.toggle_win_assist()
                elif action == "切换主题":
                    self.toggle_theme()
                    # 更新菜单显示
                    current_theme_name = self.theme_manager.themes[self.theme_manager.current_theme]['name']
                    self.main_menu[0]["items"][5]["sub"] = current_theme_name
                elif action == "保存棋谱":
                    self.save_game_record()
                elif action == "查看战绩":
                    self.show_statistics()
                elif action == "退出":
                    pygame.quit()
                    sys.exit()
            elif m == 1:  # 帮助菜单
                if action == "关于":
                    self.show_about()
                elif action == "操作说明":
                    self.show_help()
        except Exception as e:
            print(f"菜单操作出错：{type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
            self.show_message(f"❌ 操作失败\n{type(e).__name__}\n{str(e)}")

    
    def toggle_theme(self):
        """切换主题"""
        themes = list(self.theme_manager.themes.keys())
        current_index = themes.index(self.theme_manager.current_theme)
        next_index = (current_index + 1) % len(themes)
        next_theme = themes[next_index]
        
        self.theme_manager.set_theme(next_theme)
        colors = self.theme_manager.get_current_colors()
        
        # 更新全局颜色
        global BOARD_BG, LINE_COLOR, STAR_POINT
        BOARD_BG = colors['board_bg']
        LINE_COLOR = colors['line_color']
        STAR_POINT = colors['star_point']
        
        theme_name = self.theme_manager.themes[next_theme]['name']
        self.show_message(f"✓ 已切换主题\n\n{theme_name}")

    
    def show_statistics(self):
        """显示战绩统计"""
        stats = self.statistics
        win_rate = stats.get_win_rate()
        avg_steps = stats.get_avg_steps()
        avg_time = stats.format_time(stats.get_avg_time()) if hasattr(stats, 'format_time') else f"{avg_time:.1f}秒"
        
        stat_text = (
            f"战绩统计\n\n"
            f"总对局：{stats.games_played} 场\n"
            f"胜：{stats.player_wins} 场\n"
            f"负：{stats.ai_wins} 场\n"
            f"平：{stats.draws} 场\n\n"
            f"胜率：{win_rate:.1f}%\n"
            f"平均步数：{avg_steps:.1f}\n"
            f"平均用时：{avg_time}"
        )
        self.show_message(stat_text)

    
    def show_help(self):
        """显示操作说明"""
        help_text = (
            f"操作说明\n\n"
            f"【基本操作】\n"
            f"• 鼠标左键点击棋盘落子\n"
            f"• 黑棋（玩家）先行\n\n"
            f"【快捷键】\n"
            f"• F2 - 新游戏\n"
            f"• Ctrl+Z - 悔棋\n"
            f"• Alt+F4 - 退出\n\n"
        f"【菜单功能】\n"
        f"• 可直接选简单/困难/大师三档难度\n"
        f"• 可切换主题、开启必赢辅助\n"
        f"• 自动保存每局棋谱\n"
        f"• 随时查看战绩统计"
        )
        self.show_message(help_text)

    
    def set_difficulty(self, diff):
        """直接设定难度（1=简单 2=困难 3=大师），用于菜单三选项。
        切换时彻底隔离：清空所有估值缓存、复位运行期搜索参数与搜索开关，并按难度设定
        长线检测开关，杜绝『大师防守缓存串入简单模式』导致简单档强度超标。"""
        self.ai_difficulty = diff
        self._reset_ai_state()                      # 清空缓存 + 复位 _internal_cap/_offense_boost/搜索开关
        self._line_bonus_enabled = (diff != 1)      # 简单档永久关闭整线长线高分检测
        self.show_message(f"当前难度：{self._diff_name()}")


    def _diff_name(self):
        """返回当前难度的中文名称。"""
        return {1: "简单", 2: "困难", 3: "大师"}.get(self.ai_difficulty, "困难")

    
    # ===================== 必赢辅助（玩家视角搜索 + 必胜判定） =====================

    def toggle_win_assist(self):
        """切换必赢辅助：关 -> 开 -> 关（菜单项）"""
        self.win_assist = not self.win_assist
        # 切换时清除残留提示，下一帧主循环会按需重新计算
        self.assist_hint = None
        self.assist_thinking = False
        self.assist_thread = None
        self.main_menu[0]["items"][4]["sub"] = "开" if self.win_assist else "关"
        if self.win_assist:
            self.show_message("必赢辅助：已开启\n\n开启后会在棋盘上用绿圈标出\n当前局面下的最优落子点：\n能强制获胜标「必胜」，\n已必输标「必败·最优解」，\n否则标「最优解」。辅助深度\n随难度挂钩（大师档搜 12 层）。")
        else:
            self.show_message("必赢辅助：已关闭")


    def restart(self):
        """重新开始游戏"""
        self.close_popup()
        self._reset_ai_state()   # 每局统一重置 AI 运行期参数/缓存，消除对局间参数漂移
        self.board = [[EMPTY] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        self.history = []
        self.move_records = []
        self.game_state = GAME_RUNNING
        self.current_player = PLAYER
        self.step = 0
        self.winner = EMPTY
        self.timer.reset()
        self.ai_thinking = False
        self.ai_move_result = None
        self.ai_thread = None
        self.assist_hint = None
        self.assist_thinking = False
        self.assist_thread = None

        try:
            pygame.time.set_timer(pygame.USEREVENT + 1, 0)
        except Exception:
            pass
        
        # 重新开局时启动计时（确保通过菜单/结束弹窗重开后也能正常计时）
        self.timer.start()
        
        # 更新菜单中的难度显示（三个难度项同步 ✓ 标记）
        for idx, it in enumerate(self.main_menu[0]["items"][3:6]):
            it["sub"] = "✓" if it["text"] == f"难度：{self._diff_name()}" else ""
        
        print("=== 新游戏开始 ===")

    
    def undo(self):
        """悔棋"""
        if self.game_state != GAME_RUNNING or len(self.history) < 2:
            self.show_message("无法悔棋")
            return
        
        # 撤销两步（玩家和 AI 各一步）
        for _ in range(2):
            if self.history:
                x, y = self.history.pop()
                self.board[y][x] = EMPTY
        
        self.step -= 2
        self.current_player = PLAYER
        print(f"悔棋成功，当前步数：{self.step}")


    def run(self):
        """游戏主循环"""
        self.restart()
        
        while True:
            self.mouse_pos = pygame.mouse.get_pos()
            
            # 事件处理
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                
                # 处理游戏结束弹窗显示
                if event.type == pygame.USEREVENT + 1:
                    if self.game_state in [PLAYER_WIN, AI_WIN, DRAW]:
                        if self.game_state == PLAYER_WIN:
                            self.show_message("获胜！\n\n恭喜您赢得了比赛！\n\n", transparent_bg=False, show_new_game=True)
                        elif self.game_state == AI_WIN:
                            self.show_message("失败！\n\nAI 赢得了比赛！\n\n", transparent_bg=False, show_new_game=True)
                        else:  # DRAW
                            self.show_message("平局！\n\n双方握手言和！\n\n", transparent_bg=False, show_new_game=True)
                    pygame.time.set_timer(pygame.USEREVENT + 1, 0)  # 关闭定时器
                
                if event.type == pygame.MOUSEBUTTONDOWN:
                    # 检查是否点击了弹窗
                    if self.popup_show and GUI_AVAILABLE and hasattr(self, 'popup') and self.popup:
                        if hasattr(self.popup, "visible") and not self.popup.visible:
                            self.close_popup()
                            continue
                        result = self.popup.handle_click(event.pos)
                        if result == 'ok':
                            # 点击查看棋谱 - 关闭弹窗即可（棋谱已自动保存）
                            self.close_popup()
                            continue
                        elif result == 'new_game':
                            # 点击新游戏，重新开始
                            self.close_popup()
                            self.restart()
                            continue
                        elif result is True:  # 兼容旧的返回值
                            self.close_popup()
                            continue
                    elif self.popup_show:
                        self.close_popup()
                        continue
                    
                    if self.check_menu_click(event.pos):
                        continue
                
                # 玩家落子
                if self.game_state == GAME_RUNNING and self.current_player == PLAYER and event.type == pygame.MOUSEBUTTONDOWN:
                    mx, my = event.pos
                    if my < MENU_HEIGHT:
                        continue
                    
                    x = round((mx - MARGIN) / GRID)
                    y = round((my - MENU_HEIGHT - MARGIN) / GRID)
                    
                    if 0 <= x < BOARD_SIZE and 0 <= y < BOARD_SIZE and self.board[y][x] == EMPTY:
                        # 玩家落子
                        self.timer.lap(is_ai=False)
                        move_time = self.timer.last_move_time
                        
                        self.step += 1
                        self.board[y][x] = PLAYER
                        self.history.append((x, y))
                        # 玩家落子后清除辅助提示，下一回合（轮到玩家时）重新计算
                        self.assist_hint = None
                        self.assist_thinking = False
                        self.assist_thread = None
                        self.sound_manager.play_click()
                        
                        # 添加棋子动画
                        if GUI_AVAILABLE:
                            cx = MARGIN + x * GRID
                            cy = MENU_HEIGHT + MARGIN + y * GRID
                            anim = PieceAnimation(cx, cy, is_black=True)
                            self.piece_animations.append(anim)
                        
                        coord = f"{chr(65 + x)}{y + 1}"
                        record = {
                            'step': self.step,
                            'player': PLAYER,
                            'coord': coord,
                            'time': move_time
                        }
                        self.move_records.append(record)
                        print(f"第 {self.step} 步：玩家 -> {coord} (用时：{move_time:.2f}秒)")
                        
                        # 自动保存棋谱
                        self.auto_save_record()
                        
                        if self.check_win(self.board, x, y, PLAYER):
                            self.game_state = PLAYER_WIN
                            self.winner = PLAYER
                            self.timer.stop()
                            # 游戏结束，自动保存完整棋谱
                            self.auto_save_record(force_save=True)
                            # 显示获胜弹窗（延迟一点显示，让玩家看到最后一步）
                            pygame.time.set_timer(pygame.USEREVENT + 1, 500)  # 500ms 后显示
                        elif self.step == BOARD_SIZE * BOARD_SIZE:
                            self.game_state = DRAW
                            self.timer.stop()
                            # 游戏结束，自动保存完整棋谱
                            self.auto_save_record(force_save=True)
                            pygame.time.set_timer(pygame.USEREVENT + 1, 500)
                        else:
                            self.current_player = AI
            
            # AI 回合 - 使用后台计算，不阻塞界面
            if self.game_state == GAME_RUNNING and self.current_player == AI and not self.ai_thinking:
                if self.ai_move_result is None:
                    # 开始后台计算
                    self.ai_thinking = True
                    self.ai_thread = threading.Thread(target=self.calculate_ai_move_async)
                    self.ai_thread.start()
                elif not self.ai_thinking and self.ai_move_result is not None:
                    # 计算完成，执行落子
                    ax, ay = self.ai_move_result
                    self.timer.lap(is_ai=True)
                    move_time = self.timer.last_move_time
                    
                    self.step += 1
                    self.board[ay][ax] = AI
                    self.history.append((ax, ay))
                    self.sound_manager.play_click()
                    
                    # 添加棋子动画
                    if GUI_AVAILABLE:
                        cx = MARGIN + ax * GRID
                        cy = MENU_HEIGHT + MARGIN + ay * GRID
                        anim = PieceAnimation(cx, cy, is_black=False)
                        self.piece_animations.append(anim)
                    
                    coord = f"{chr(65 + ax)}{ay + 1}"
                    record = {
                        'step': self.step,
                        'player': AI,
                        'coord': coord,
                        'time': move_time
                    }
                    self.move_records.append(record)
                    print(f"第 {self.step} 步：AI -> {coord} (用时：{move_time:.2f}秒)")
                    
                    # 自动保存棋谱
                    self.auto_save_record()
                    
                    if self.check_win(self.board, ax, ay, AI):
                        self.game_state = AI_WIN
                        self.winner = AI
                        self.timer.stop()
                        # 游戏结束，自动保存完整棋谱
                        self.auto_save_record(force_save=True)
                        # 显示获胜弹窗（延迟一点显示）
                        pygame.time.set_timer(pygame.USEREVENT + 1, 500)
                    elif self.step == BOARD_SIZE * BOARD_SIZE:
                        self.game_state = DRAW
                        self.timer.stop()
                        # 游戏结束，自动保存完整棋谱
                        self.auto_save_record(force_save=True)
                        pygame.time.set_timer(pygame.USEREVENT + 1, 500)
                    else:
                        self.current_player = PLAYER
                    
                    # 重置 AI 状态
                    self.ai_move_result = None
            
            # 必赢辅助：玩家回合且开启时，后台计算推荐点（不阻塞界面）
            if (self.game_state == GAME_RUNNING and self.win_assist
                    and self.current_player == PLAYER and not self.ai_thinking
                    and self.assist_hint is None and not self.assist_thinking):
                self.assist_thinking = True
                self.assist_thread = threading.Thread(target=self.calculate_assist_async)
                self.assist_thread.start()

            # 绘制
            self.draw_board()
            
            # 绘制所有棋子
            for y in range(BOARD_SIZE):
                for x in range(BOARD_SIZE):
                    if self.board[y][x] == PLAYER:
                        self.draw_piece(x, y, True)
                    elif self.board[y][x] == AI:
                        self.draw_piece(x, y, False)
            
            # 最后一手高亮：画在棋子之上，玩家与 AI 通用，确保清晰可辨
            if self.history:
                lx, ly = self.history[-1]
                cx = MARGIN + lx * GRID
                cy = MENU_HEIGHT + MARGIN + ly * GRID
                r = GRID // 2 - 2
                # 金色外环（比棋子略大，描边 3px）
                pygame.draw.circle(self.screen, (255, 215, 0), (cx, cy), r + 2, 3)

            # 必赢辅助提示：在棋盘上用绿圈标出推荐点，并在顶部显示文字
            if (self.win_assist and self.assist_hint and self.game_state == GAME_RUNNING
                    and self.current_player == PLAYER):
                hx, hy, hwin, hlost = self.assist_hint
                cx = MARGIN + hx * GRID
                cy = MENU_HEIGHT + MARGIN + hy * GRID
                r = GRID // 2 - 2
                # 绿色双圈推荐标记（推荐点为空位，不会被棋子覆盖）
                pygame.draw.circle(self.screen, (0, 175, 0), (cx, cy), r + 4, 3)
                pygame.draw.circle(self.screen, (0, 175, 0), (cx, cy), r + 9, 2)
                # 顶部文字提示：必胜(绿) / 必败·最优解(红) / 最优解(绿)
                coord = f"{chr(65 + hx)}{hy + 1}"
                if hwin:
                    tag = "必胜"
                    badge_color = (0, 140, 45)        # 绿色：能赢
                elif hlost:
                    tag = "必败·最优解"
                    badge_color = (180, 30, 30)        # 红色：已输，建议重开
                else:
                    tag = "最优解"
                    badge_color = (0, 140, 45)         # 绿色：普通最优解
                hint_text = f"★ 辅助推荐：{coord} · {tag}"
                hint_surf = self.font_small.render(hint_text, True, (255, 255, 255))
                hint_rect = hint_surf.get_rect(center=(SCREEN_WIDTH // 2, MENU_HEIGHT + 16))
                hint_badge = hint_rect.inflate(24, 12)
                pygame.draw.rect(self.screen, badge_color, hint_badge)
                self.screen.blit(hint_surf, hint_rect)
            
            # 绘制高亮（鼠标悬停）和 AI 思考提示
            if self.game_state == GAME_RUNNING and self.current_player == PLAYER:
                mx, my = self.mouse_pos
                if my >= MENU_HEIGHT + MARGIN:
                    hx = round((mx - MARGIN) / GRID)
                    hy = round((my - MENU_HEIGHT - MARGIN) / GRID)
                    if 0 <= hx < BOARD_SIZE and 0 <= hy < BOARD_SIZE and self.board[hy][hx] == EMPTY:
                        # 半透明预览
                        cx = MARGIN + hx * GRID
                        cy = MENU_HEIGHT + MARGIN + hy * GRID
                        s = pygame.Surface((GRID, GRID), pygame.SRCALPHA)
                        pygame.draw.circle(s, (0, 0, 0, 100), (GRID // 2, GRID // 2), GRID // 2 - 2)
                        self.screen.blit(s, (cx - GRID // 2, cy - GRID // 2))
            
            # AI 思考中的提示（演算期间显示，让用户明确当前是 AI 在算，而非棋盘在变）
            if self.ai_thinking:
                think_text = "● AI 思考中…"
                think_surf = self.font_small.render(think_text, True, (255, 255, 255))
                text_rect = think_surf.get_rect(center=(SCREEN_WIDTH // 2, MENU_HEIGHT + 16))
                badge = text_rect.inflate(24, 12)
                pygame.draw.rect(self.screen, (200, 60, 30), badge)
                self.screen.blit(think_surf, text_rect)
            
            self.draw_win()
            self.draw_info()
            self.draw_menu_bar()
            self.draw_drop_menus()
            self.draw_popup()
            
            # 绘制通知
            if GUI_AVAILABLE and hasattr(self, 'notification') and self.notification:
                dt = self.clock.get_time() / 1000.0
                self.notification.update(dt)
                self.notification.draw(self.screen)
                if not self.notification.visible:
                    self.notification = None
            
            pygame.display.flip()
            self.clock.tick(30)
