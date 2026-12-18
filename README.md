# 五子棋游戏 · 人机对战（模块化版 v4.0）

一款 Python + Pygame 实现的**人机对战五子棋**。具有智能 AI、实时计时、悔棋、棋谱保存等功能。

AI 采用 **VCF/VCT 威胁空间搜索 + α-β 剪枝 Minimax + 置换表**，默认「大师」难度，能发现多步强制胜路，而非单步贪心。

![Version](https://img.shields.io/badge/Version-4.0-blue)
![Python](https://img.shields.io/badge/Python-3.10+-green)
![Pygame](https://img.shields.io/badge/Pygame-2.6.1-red)

---

## ✨ 功能

### 游戏
- 人机对战（玩家黑棋先手 vs AI）
- 三档难度：简单 / 困难 / 大师（默认大师）
- 悔棋（撤销玩家与 AI 各一步）
- AI 后台线程计算，界面不卡顿

### 计时与棋谱
- 实时计时：双方累计用时、单步用时
- 对局结束自动保存棋谱到 `game_records/`
- 手动保存棋谱、查看历史战绩

### 界面
- 15×15 木质棋盘 + 星位点
- 立体棋子、最后一步红圈标记、落子悬停预览
- 渐变菜单、弹窗动画、多行文本渲染

---

## 🚀 快速开始

### 环境要求
- Python 3.10+
- Pygame 2.6.1+

### 安装与运行
```bash
pip install pygame
python 五子棋.py
```

### 打包为 exe
```bash
pip install pyinstaller
pyinstaller Gomoku.spec
# 产物在 dist/Gomoku.exe
```

> 注意：`dist_new*/` 下的 exe 是早期中间构建，源码改动不会生效，请以 `Gomoku.spec` 重新打包。

---

## 📁 项目结构

```
Gomoku/
├─ 五子棋.py              # 程序入口（兼容薄壳：仅做 import + 启动）
├─ gui_components.py      # GUI 组件（渐变按钮、字体等）
├─ Gomoku.spec            # PyInstaller 打包配置
├─ gomoku_game/           # 核心包（v4.0 模块化实现）
│  ├─ constants.py        # 全局常量 + GUI 导入 + stdout UTF-8 容错
│  ├─ managers.py         # 音效 / 计时 / 战绩 / 配置 / 主题 管理器
│  ├─ evaluation.py       # 局面评估与候选排序（EvaluationMixin）
│  ├─ threats.py          # 棋型识别与战术着法（ThreatMixin）
│  ├─ search.py           # VCF/VCT + Minimax 搜索引擎（SearchMixin）
│  ├─ assist.py           # 必赢辅助（AssistMixin）
│  ├─ render.py           # 界面渲染（RenderMixin）
│  ├─ records.py          # 棋谱与关于（RecordMixin）
│  ├─ game.py             # GomokuGame 主类（组装 mixin + 主流程）
│  └─ __init__.py
├─ tests/                 # 验证 / 回归脚本（无头运行，stub pygame）
│  ├─ test_*.py           # 18 个测试脚本
│  └─ repro_*.py / replay_*.py / demo_*.py / verify_*.py  # 复现脚本
├─ UPDATE_v3.2.md         # 历史版本说明
└─ game_records/          # 对局棋谱（运行时生成，已 gitignore）
```

> 早期实验性的 `gomoku/` 包与单体版 `五子棋_monolith_backup.py` 已移除，旧版本可在 git 历史中查阅。

---

## 🧠 AI 算法

搜索引擎位于 `gomoku_game/search.py`，决策主流程为 `ai_move()`：

1. **即时判定**：自己能一步连五则直接取胜；对手能一步连五则必须封堵。
2. **VCF（连续冲四胜）**：只生成冲四着法，最大深度 22 层（半回合），树窄、能找到长强制胜。
3. **VCT（连续活三+冲四胜）**：在 VCF 基础上加入活三着法，最大深度 12 层。
4. **α-β Minimax**：迭代加深 + Zobrist 置换表 + 候选排序，用于非强制胜局面。

### 难度设置

| 难度 | 说明 |
| --- | --- |
| 简单（1） | 较浅搜索，适合新手 |
| 困难（2） | 中等深度，会封堵与制造威胁 |
| 大师（3，默认） | 完整 VCF/VCT + 深搜，识别多步必胜陷阱 |

局面评估与棋型识别在 `evaluation.py` / `threats.py`，关键评分常量定义于这两个模块（如连五、活四、冲四、活三等按权值评分）。

---

## 🧪 测试

`tests/` 下的脚本**不依赖 pytest**，直接运行即可；它们用 stub 替换 pygame，可在无图形界面环境跑：

```bash
# 从仓库根目录运行
python tests/test_tt.py
python tests/test_double_threat.py
python tests/test_search_correct.py
```

复现脚本：`tests/repro_23.py`、`tests/replay_38.py`、`tests/demo_gapped.py`、`tests/verify_scenarios.py`（用于复现特定对局与行为验证）。

---

## ⚙️ 配置

游戏常量（棋盘大小、格子间距、颜色、AI 参数等）集中在 `gomoku_game/constants.py`；评分与搜索参数在 `evaluation.py` / `threats.py` / `search.py` 顶部。运行时配置保存在 `config.json`（已 gitignore）。

---

## 📄 许可证

本项目仅供学习和交流使用。
