<p align="center">
  <a href="#简体中文">简体中文</a> · <a href="#繁體中文">繁體中文</a> · <a href="#english">English</a>
</p>

---

# <p align="center">📡 SenseWave</p>

<p align="center">
  <strong>轻量级 WiFi 空间智能感知引擎 CLI 工具</strong><br>
  纯 Python 实现 · 零外部依赖 · 跨平台兼容
</p>

<p align="center">
  <a href="https://github.com/gitstq/SenseWave"><img src="https://img.shields.io/badge/仓库-SenseWave-blue?logo=github" alt="GitHub"></a>
  <a href="https://pypi.org/project/sensewave"><img src="https://img.shields.io/badge/PyPI-sensewave-green?logo=pypi" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/Python-3.8%2B-blue?logo=python" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/许可证-MIT-yellow" alt="MIT License">
  <img src="https://img.shields.io/badge/平台-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey" alt="Cross Platform">
</p>

---

<a id="简体中文"></a>

## 🎉 项目介绍

### 定位

SenseWave 是一款面向**物联网与智能空间感知**领域的轻量级命令行工具。它利用现有 WiFi 网络基础设施中的 **RSSI（接收信号强度指示）** 变化，实现对人体存在、活动强度乃至生命体征的**非接触式智能感知**——无需额外传感器硬件，无需摄像头，无需可穿戴设备。

### 核心价值

- 🏠 **零硬件成本** —— 利用已有的 WiFi 路由器和无线网卡即可工作，无需采购任何专用传感器
- 🔒 **隐私友好** —— 不采集图像、音频等敏感数据，仅分析无线信号强度变化，天然保护用户隐私
- ⚡ **开箱即用** —— 纯 Python 实现，零外部依赖，`pip install` 一条命令搞定
- 🌍 **跨平台运行** —— Linux、macOS、Windows 三大平台全面兼容

### 解决的痛点

| 痛点 | SenseWave 的方案 |
|------|-----------------|
| 传统传感器方案部署成本高、需额外布线 | 复用现有 WiFi 基础设施，零额外硬件投入 |
| 摄像头方案引发隐私担忧 | 仅分析信号强度，不涉及任何视觉数据 |
| 现有开源工具依赖复杂、平台受限 | 纯标准库实现，pip install 即用，全平台兼容 |
| 缺乏统一的 CLI 工具链 | 10 个子命令覆盖从采集到报告的完整工作流 |

### 差异化亮点

相比 RuView 等同类项目，SenseWave 具有以下独特优势：

- 🐍 **纯 Python 实现** —— 零外部依赖，不依赖 C/C++ 库，安装部署极其简单
- 💻 **全平台兼容** —— Linux / macOS / Windows 原生支持，不局限于特定操作系统
- 🛠️ **丰富的 CLI 工具链** —— 10 个子命令，覆盖信号采集、人体检测、生命体征估算、告警、报告等全流程
- 📊 **内置可视化** —— ASCII 实时图表 + HTML 报告生成，数据呈现直观清晰
- 🖥️ **TUI 仪表板** —— 基于 curses 的实时终端面板，监控数据一目了然
- 🔐 **完整信号指纹系统** —— 支持指纹录入、匹配与删除，可用于设备识别与安全审计
- 🚨 **灵活告警引擎** —— 自定义告警规则，支持进入/离开/异常活动/长时间静止等多种事件类型
- 💾 **本地数据持久化** —— SQLite 存储 + CSV/JSON 导出，数据完全掌握在自己手中

---

## ✨ 核心特性

### 📡 WiFi 信号采集
- **跨平台扫描** —— 自动适配 Linux（`iwlist`/`nmcli`）、macOS（`airport`）、Windows（`netsh`）系统命令
- **智能降级** —— 无可用扫描工具时自动切换为**模拟模式**，方便开发调试和功能演示
- **多频段支持** —— 兼容 2.4GHz 和 5GHz 频段信号采集

### 👤 人体存在检测
- **RSSI 变化分析** —— 基于信号强度的统计特征（均值、方差、波动率）判断空间内是否有人
- **自适应阈值** —— 支持环境校准，自动建立基线，适应不同空间环境
- **置信度输出** —— 提供检测置信度评分，便于上层应用决策

### 🏃 活动强度估算
将人体活动分为四个等级，基于信号波动幅度和频率进行智能分类：

| 等级 | 描述 | 典型场景 |
|------|------|---------|
| 🧘 静止 | 信号几乎无变化 | 睡眠、静坐 |
| 🚶 轻微 | 信号小幅波动 | 办公、阅读 |
| 🏃 中等 | 信号明显波动 | 走动、家务 |
| 💪 剧烈 | 信号剧烈变化 | 运动、跳跃 |

### ❤️ 生命体征估算
- **呼吸频率估算** —— 基于 WiFi 信号相位变化的周期性分析
- **心率估算** —— 基于信号幅度变化的频域特征提取
- ⚠️ 以上估算为**实验性功能**，结果仅供参考，不可用于医疗诊断

### 🚨 事件检测与告警
支持多种事件类型的实时检测与告警通知：

- 🚪 **进入事件** —— 检测到新人进入监控区域
- 👋 **离开事件** —— 检测到人员离开监控区域
- ⚠️ **异常活动** —— 检测到超出正常范围的活动强度
- ⏰ **长时间静止** —— 检测到人员长时间未移动（可用于老人看护场景）

### 🔐 信号指纹管理
- 📝 **指纹录入** —— 记录设备的信号特征档案
- 🔍 **指纹匹配** —— 将实时信号与已录入指纹进行比对
- 🗑️ **指纹删除** —— 管理和清理过期指纹数据

### 💾 数据管理
- 🗄️ **SQLite 存储** —— 所有采集数据自动持久化到本地 SQLite 数据库
- 📄 **CSV 导出** —— 支持将数据导出为 CSV 格式，便于 Excel / 数据分析工具处理
- 📋 **JSON 导出** —— 支持将数据导出为 JSON 格式，便于程序化处理和 API 集成

### 📊 可视化报告
- 📉 **ASCII 图表** —— 在终端中直接渲染信号趋势图，无需额外工具
- 🌐 **HTML 报告** —— 生成精美的 HTML 格式分析报告，支持浏览器查看和分享

### 🖥️ TUI 仪表板
- 📺 **实时面板** —— 基于 curses 库的终端 UI，多面板同时展示信号强度、活动状态、事件日志
- ⌨️ **键盘交互** —— 支持键盘快捷键切换视图、暂停/恢复监控
- 🎨 **彩色输出** —— 状态指示、告警信息采用彩色高亮，关键信息一目了然

### 🎯 环境校准
- 📐 **基线校准** —— 在空载环境下采集信号基线，消除环境噪声干扰
- 🔄 **动态更新** —— 支持定期重新校准，适应环境变化

---

## 🚀 快速开始

### 环境要求

- **Python** 3.8 或更高版本
- **操作系统**：Linux / macOS / Windows
- **网络**：至少一个可用的 WiFi 网络接口

> 💡 **提示**：无需安装任何第三方库！SenseWave 完全基于 Python 标准库构建。

### 安装

**方式一：从 PyPI 安装（推荐）**

```bash
pip install sensewave
```

**方式二：从源码安装**

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e .
```

### 快速体验

安装完成后，即可通过 `sensewave` 命令使用：

```bash
# 扫描周围 WiFi 信号
sensewave scan

# 启动人体存在检测
sensewave detect

# 实时监控信号变化
sensewave monitor

# 估算生命体征（实验性）
sensewave vital

# 生成 HTML 格式分析报告
sensewave report --html

# 启动 TUI 仪表板
sensewave dashboard
```

### 查看帮助

```bash
# 查看所有子命令
sensewave --help

# 查看特定子命令的详细用法
sensewave scan --help
sensewave detect --help
sensewave monitor --help
```

---

## 📖 详细使用指南

### 1. WiFi 信号扫描

```bash
# 基础扫描
sensewave scan

# 指定扫描时长（秒）
sensewave scan --duration 30

# 指定扫描接口
sensewave scan --interface wlan0

# 持续扫描模式
sensewave scan --continuous
```

### 2. 实时监控

```bash
# 启动实时监控（默认 60 秒）
sensewave monitor

# 指定监控时长
sensewave monitor --duration 300

# 指定目标 BSSID
sensewave monitor --bssid AA:BB:CC:DD:EE:FF

# 设置采样间隔（毫秒）
sensewave monitor --interval 500
```

### 3. 人体存在检测

```bash
# 启动存在检测
sensewave detect

# 设置检测灵敏度（0.0 ~ 1.0）
sensewave detect --sensitivity 0.8

# 指定检测时长
sensewave detect --duration 120
```

### 4. 生命体征估算

```bash
# 启动生命体征估算
sensewave vital

# 指定估算时长
sensewave vital --duration 60

# 输出详细数据
sensewave vital --verbose
```

> ⚠️ **注意**：生命体征估算为实验性功能，基于 WiFi 信号相位和幅度变化的间接推算，**不可作为医疗诊断依据**。

### 5. 报告生成

```bash
# 生成 ASCII 文本报告
sensewave report

# 生成 HTML 报告
sensewave report --html

# 指定报告输出路径
sensewave report --html --output ./reports/

# 指定数据时间范围
sensewave report --from 2025-01-01 --to 2025-01-31
```

### 6. 环境校准

```bash
# 执行基线校准（确保空间内无人）
sensewave calibrate

# 指定校准采样次数
sensewave calibrate --samples 100

# 查看当前校准状态
sensewave calibrate --status
```

### 7. 信号指纹管理

```bash
# 录入新指纹
sensewave fingerprint add --name "MyPhone" --bssid AA:BB:CC:DD:EE:FF

# 列出所有已录入指纹
sensewave fingerprint list

# 匹配当前信号
sensewave fingerprint match

# 删除指定指纹
sensewave fingerprint delete --name "MyPhone"
```

### 8. 告警管理

```bash
# 查看告警规则
sensewave alert list

# 添加告警规则（检测到人员进入时告警）
sensewave alert add --type enter --notify console

# 添加告警规则（长时间静止超过 30 分钟时告警）
sensewave alert add --type stillness --threshold 1800 --notify console

# 删除告警规则
sensewave alert delete --id 1
```

### 9. 数据导出

```bash
# 导出为 CSV 格式
sensewave export --format csv --output ./data/

# 导出为 JSON 格式
sensewave export --format json --output ./data/

# 导出指定时间范围的数据
sensewave export --from 2025-01-01 --to 2025-01-31 --format csv
```

### 10. TUI 仪表板

```bash
# 启动 TUI 仪表板
sensewave dashboard

# 指定刷新间隔（秒）
sensewave dashboard --refresh 2
```

在 TUI 仪表板中，你可以：
- 📊 实时查看信号强度曲线
- 👤 查看人体存在检测状态
- 📋 浏览事件日志
- ⌨️ 按 `q` 退出，按 `p` 暂停/恢复

### 典型应用场景

| 场景 | 推荐命令组合 | 说明 |
|------|-------------|------|
| 🏠 智能家居感知 | `sensewave calibrate` → `sensewave monitor` | 先校准环境基线，再启动持续监控 |
| 👴 老人看护 | `sensewave detect --sensitivity 0.9` + `sensewave alert add --type stillness` | 高灵敏度检测 + 长时间静止告警 |
| 🏢 办公空间占用检测 | `sensewave detect` + `sensewave report --html` | 检测工位占用情况，生成日报 |
| 🔒 安全入侵检测 | `sensewave monitor` + `sensewave alert add --type enter` | 检测异常进入事件 |

---

## 💡 设计思路与迭代规划

### 设计理念

SenseWave 的核心设计理念是 **"简单即强大"**：

1. **零依赖哲学** —— 只使用 Python 标准库，消除环境配置的复杂性，让用户专注于感知逻辑本身
2. **模块化架构** —— 每个功能模块（扫描、分析、检测、报告）独立解耦，可单独使用也可灵活组合
3. **渐进式精度** —— 从基础的信号采集到高级的生命体征估算，用户可根据需求选择不同精度的功能
4. **数据自主可控** —— 所有数据存储在本地 SQLite，导出格式通用，用户完全掌控自己的数据

### 架构概览

```
sensewave/
├── __init__.py          # 包初始化
├── __main__.py          # 直接运行入口
├── cli.py               # CLI 命令解析与调度
├── config.py            # 配置管理
├── wifi_scanner.py      # WiFi 信号扫描
├── spatial_analyzer.py  # 空间分析引擎
├── vital_estimator.py   # 生命体征估算
├── event_detector.py    # 事件检测引擎
├── data_manager.py      # 数据持久化管理
├── report_generator.py  # 报告生成
├── tui_dashboard.py     # TUI 仪表板
└── utils.py             # 工具函数
```

### 迭代规划

#### v1.0（当前版本）
- ✅ WiFi 信号采集（跨平台 + 模拟模式）
- ✅ 人体存在检测
- ✅ 活动强度估算
- ✅ 生命体征估算（实验性）
- ✅ 事件检测与告警
- ✅ 信号指纹管理
- ✅ SQLite 数据存储 + CSV/JSON 导出
- ✅ ASCII 图表 + HTML 报告
- ✅ TUI 仪表板
- ✅ 环境校准

#### v1.1（规划中）
- 🔲 Web 仪表板（基于内置 HTTP 服务器的浏览器端可视化）
- 🔲 多房间支持（多接入点联合感知）
- 🔲 插件系统（支持自定义分析算法）

#### v2.0（远景规划）
- 🔲 机器学习模型集成（提升检测精度）
- 🔲 MQTT / WebSocket 实时推送
- 🔲 Docker 容器化部署
- 🔲 RESTful API 服务模式

---

## 📦 打包与部署指南

### 使用 pip 打包

```bash
# 安装打包工具
pip install build

# 构建 sdist 和 wheel
python -m build

# 生成的包在 dist/ 目录下
ls dist/
# sensewave-1.0.0.tar.gz
# sensewave-1.0.0-py3-none-any.whl
```

### 发布到 PyPI

```bash
# 安装 twine
pip install twine

# 上传到 PyPI（正式版）
twine upload dist/*

# 上传到 TestPyPI（测试版）
twine upload --repository testpypi dist/*
```

### 使用 Makefile

项目内置了 Makefile，简化常用操作：

```bash
make install      # 安装项目
make test         # 运行测试
make lint         # 代码检查
make clean        # 清理构建产物
make build        # 构建分发包
```

### 系统级部署

```bash
# 创建虚拟环境
python -m venv /opt/sensewave
source /opt/sensewave/bin/activate

# 安装
pip install sensewave

# 配置 systemd 服务（Linux）
# 创建 /etc/systemd/system/sensewave.service
```

示例 systemd 服务配置：

```ini
[Unit]
Description=SenseWave WiFi Sensing Service
After=network.target

[Service]
Type=simple
User=sensewave
ExecStart=/opt/sensewave/bin/sensewave monitor --continuous
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

## 🤝 贡献指南

我们欢迎并感谢所有形式的贡献！无论是提交 Bug 报告、改进文档，还是贡献代码。

### 贡献流程

1. 🍴 **Fork** 本仓库
2. 🌿 **创建特性分支**：`git checkout -b feature/your-feature-name`
3. 💾 **提交更改**：`git commit -m 'feat: 添加某功能'`
4. 📤 **推送到分支**：`git push origin feature/your-feature-name`
5. 📝 **创建 Pull Request**

### 提交规范

请遵循 [Conventional Commits](https://www.conventionalcommits.org/) 规范：

- `feat:` 新功能
- `fix:` 修复 Bug
- `docs:` 文档更新
- `style:` 代码格式调整（不影响逻辑）
- `refactor:` 代码重构
- `test:` 测试相关
- `chore:` 构建/工具链相关

### 开发环境搭建

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e ".[dev]"
pytest
```

### 代码规范

- 遵循 PEP 8 编码规范
- 所有公共函数和类需包含文档字符串
- 新功能需附带对应的单元测试
- 保持零外部依赖的原则

---

## 📄 开源协议

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。

```
MIT License

Copyright (c) 2025 SenseWave Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

<p align="center">
  <strong>用 WiFi 信号感知世界 —— SenseWave</strong><br>
  如果觉得项目有用，欢迎 ⭐ Star 支持一下！
</p>

---
---
<a id="繁體中文"></a>

## 🎉 專案介紹

### 定位

SenseWave 是一款面向**物聯網與智慧空間感知**領域的輕量級命令列工具。它利用現有 WiFi 網路基礎設施中的 **RSSI（接收訊號強度指示）** 變化，實現對人體存在、活動強度乃至生命體徵的**非接觸式智慧感知**——無需額外感測器硬體，無需攝影機，無需穿戴式裝置。

### 核心價值

- 🏠 **零硬體成本** —— 利用已有的 WiFi 路由器和無線網卡即可運作，無需採購任何專用感測器
- 🔒 **隱私友善** —— 不採集影像、音訊等敏感資料，僅分析無線訊號強度變化，天然保護使用者隱私
- ⚡ **開箱即用** —— 純 Python 實現，零外部依賴，`pip install` 一條指令搞定
- 🌍 **跨平台運行** —— Linux、macOS、Windows 三大平台全面相容

### 解決的痛點

| 痛點 | SenseWave 的方案 |
|------|-----------------|
| 傳統感測器方案部署成本高、需額外佈線 | 復用現有 WiFi 基礎設施，零額外硬體投入 |
| 攝影機方案引發隱私擔憂 | 僅分析訊號強度，不涉及任何視覺資料 |
| 現有開源工具依賴複雜、平台受限 | 純標準庫實現，pip install 即用，全平台相容 |
| 缺乏統一的 CLI 工具鏈 | 10 個子指令覆蓋從採集到報告的完整工作流程 |

### 差異化亮點

相比 RuView 等同類專案，SenseWave 具有以下獨特優勢：

- 🐍 **純 Python 實現** —— 零外部依賴，不依賴 C/C++ 函式庫，安裝部署極其簡單
- 💻 **全平台相容** —— Linux / macOS / Windows 原生支援，不侷限於特定作業系統
- 🛠️ **豐富的 CLI 工具鏈** —— 10 個子指令，覆蓋訊號採集、人體檢測、生命體徵估算、告警、報告等全流程
- 📊 **內建視覺化** —— ASCII 即時圖表 + HTML 報告生成，資料呈現直觀清晰
- 🖥️ **TUI 儀表板** —— 基於 curses 的即時終端面板，監控資料一目瞭然
- 🔐 **完整訊號指紋系統** —— 支援指紋錄入、比對與刪除，可用於裝置識別與安全稽核
- 🚨 **靈活告警引擎** —— 自訂告警規則，支援進入/離開/異常活動/長時間靜止等多種事件類型
- 💾 **本地資料持久化** —— SQLite 儲存 + CSV/JSON 匯出，資料完全掌握在自己手中

---

## ✨ 核心特性

### 📡 WiFi 訊號採集
- **跨平台掃描** —— 自動適配 Linux（`iwlist`/`nmcli`）、macOS（`airport`）、Windows（`netsh`）系統指令
- **智慧降級** —— 無可用掃描工具時自動切換為**模擬模式**，方便開發除錯和功能展示
- **多頻段支援** —— 相容 2.4GHz 和 5GHz 頻段訊號採集

### 👤 人體存在檢測
- **RSSI 變化分析** —— 基於訊號強度的統計特徵（均值、變異數、波動率）判斷空間內是否有人
- **自適應閾值** —— 支援環境校準，自動建立基線，適應不同空間環境
- **信賴度輸出** —— 提供檢測信賴度評分，便於上層應用決策

### 🏃 活動強度估算

將人體活動分為四個等級，基於訊號波動幅度和頻率進行智慧分類：

| 等級 | 描述 | 典型場景 |
|------|------|---------|
| 🧘 靜止 | 訊號幾乎無變化 | 睡眠、靜坐 |
| 🚶 輕微 | 訊號小幅波動 | 辦公、閱讀 |
| 🏃 中等 | 訊號明顯波動 | 走動、家事 |
| 💪 劇烈 | 訊號劇烈變化 | 運動、跳躍 |

### ❤️ 生命體徵估算
- **呼吸頻率估算** —— 基於 WiFi 訊號相位變化的週期性分析
- **心率估算** —— 基於訊號幅度變化的頻域特徵擷取
- ⚠️ 以上估算為**實驗性功能**，結果僅供參考，不可用於醫療診斷

### 🚨 事件檢測與告警
支援多種事件類型的即時檢測與告警通知：

- 🚪 **進入事件** —— 偵測到新人進入監控區域
- 👋 **離開事件** —— 偵測到人員離開監控區域
- ⚠️ **異常活動** —— 偵測到超出正常範圍的活動強度
- ⏰ **長時間靜止** —— 偵測到人員長時間未移動（可用於老人看護場景）

### 🔐 訊號指紋管理
- 📝 **指紋錄入** —— 記錄裝置的訊號特徵檔案
- 🔍 **指紋比對** —— 將即時訊號與已錄入指紋進行比對
- 🗑️ **指紋刪除** —— 管理和清理過期指紋資料

### 💾 資料管理
- 🗄️ **SQLite 儲存** —— 所有採集資料自動持久化到本地 SQLite 資料庫
- 📄 **CSV 匯出** —— 支援將資料匯出為 CSV 格式，便於 Excel / 資料分析工具處理
- 📋 **JSON 匯出** —— 支援將資料匯出為 JSON 格式，便於程式化處理和 API 整合

### 📊 視覺化報告
- 📉 **ASCII 圖表** —— 在終端中直接渲染訊號趨勢圖，無需額外工具
- 🌐 **HTML 報告** —— 生成精美的 HTML 格式分析報告，支援瀏覽器檢視和分享

### 🖥️ TUI 儀表板
- 📺 **即時面板** —— 基於 curses 函式庫的終端 UI，多面板同時展示訊號強度、活動狀態、事件日誌
- ⌨️ **鍵盤互動** —— 支援鍵盤快捷鍵切換檢視、暫停/恢復監控
- 🎨 **彩色輸出** —— 狀態指示、告警資訊採用彩色高亮，關鍵資訊一目瞭然

### 🎯 環境校準
- 📐 **基線校準** —— 在空載環境下採集訊號基線，消除環境雜訊干擾
- 🔄 **動態更新** —— 支援定期重新校準，適應環境變化

---

## 🚀 快速開始

### 環境要求

- **Python** 3.8 或更高版本
- **作業系統**：Linux / macOS / Windows
- **網路**：至少一個可用的 WiFi 網路介面

> 💡 **提示**：無需安裝任何第三方函式庫！SenseWave 完全基於 Python 標準函式庫構建。

### 安裝

**方式一：從 PyPI 安裝（推薦）**

```bash
pip install sensewave
```

**方式二：從原始碼安裝**

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e .
```

### 快速體驗

安裝完成後，即可透過 `sensewave` 指令使用：

```bash
# 掃描周圍 WiFi 訊號
sensewave scan

# 啟動人體存在檢測
sensewave detect

# 即時監控訊號變化
sensewave monitor

# 估算生命體徵（實驗性）
sensewave vital

# 生成 HTML 格式分析報告
sensewave report --html

# 啟動 TUI 儀表板
sensewave dashboard
```

### 查看說明

```bash
# 查看所有子指令
sensewave --help

# 查看特定子指令的詳細用法
sensewave scan --help
sensewave detect --help
sensewave monitor --help
```

---

## 📖 詳細使用指南

### 1. WiFi 訊號掃描

```bash
# 基礎掃描
sensewave scan

# 指定掃描時長（秒）
sensewave scan --duration 30

# 指定掃描介面
sensewave scan --interface wlan0

# 持續掃描模式
sensewave scan --continuous
```

### 2. 即時監控

```bash
# 啟動即時監控（預設 60 秒）
sensewave monitor

# 指定監控時長
sensewave monitor --duration 300

# 指定目標 BSSID
sensewave monitor --bssid AA:BB:CC:DD:EE:FF

# 設定採樣間隔（毫秒）
sensewave monitor --interval 500
```

### 3. 人體存在檢測

```bash
# 啟動存在檢測
sensewave detect

# 設定檢測靈敏度（0.0 ~ 1.0）
sensewave detect --sensitivity 0.8

# 指定檢測時長
sensewave detect --duration 120
```

### 4. 生命體徵估算

```bash
# 啟動生命體徵估算
sensewave vital

# 指定估算時長
sensewave vital --duration 60

# 輸出詳細資料
sensewave vital --verbose
```

> ⚠️ **注意**：生命體徵估算為實驗性功能，基於 WiFi 訊號相位和幅度變化的間接推算，**不可作為醫療診斷依據**。

### 5. 報告生成

```bash
# 生成 ASCII 文字報告
sensewave report

# 生成 HTML 報告
sensewave report --html

# 指定報告輸出路徑
sensewave report --html --output ./reports/

# 指定資料時間範圍
sensewave report --from 2025-01-01 --to 2025-01-31
```

### 6. 環境校準

```bash
# 執行基線校準（確保空間內無人）
sensewave calibrate

# 指定校準採樣次數
sensewave calibrate --samples 100

# 查看目前校準狀態
sensewave calibrate --status
```

### 7. 訊號指紋管理

```bash
# 錄入新指紋
sensewave fingerprint add --name "MyPhone" --bssid AA:BB:CC:DD:EE:FF

# 列出所有已錄入指紋
sensewave fingerprint list

# 比對目前訊號
sensewave fingerprint match

# 刪除指定指紋
sensewave fingerprint delete --name "MyPhone"
```

### 8. 告警管理

```bash
# 查看告警規則
sensewave alert list

# 新增告警規則（偵測到人員進入時告警）
sensewave alert add --type enter --notify console

# 新增告警規則（長時間靜止超過 30 分鐘時告警）
sensewave alert add --type stillness --threshold 1800 --notify console

# 刪除告警規則
sensewave alert delete --id 1
```

### 9. 資料匯出

```bash
# 匯出為 CSV 格式
sensewave export --format csv --output ./data/

# 匯出為 JSON 格式
sensewave export --format json --output ./data/

# 匯出指定時間範圍的資料
sensewave export --from 2025-01-01 --to 2025-01-31 --format csv
```

### 10. TUI 儀表板

```bash
# 啟動 TUI 儀表板
sensewave dashboard

# 指定重新整理間隔（秒）
sensewave dashboard --refresh 2
```

在 TUI 儀表板中，你可以：
- 📊 即時查看訊號強度曲線
- 👤 查看人體存在檢測狀態
- 📋 瀏覽事件日誌
- ⌨️ 按 `q` 退出，按 `p` 暫停/恢復

### 典型應用場景

| 場景 | 推薦指令組合 | 說明 |
|------|-------------|------|
| 🏠 智慧家居感知 | `sensewave calibrate` → `sensewave monitor` | 先校準環境基線，再啟動持續監控 |
| 👴 長者看護 | `sensewave detect --sensitivity 0.9` + `sensewave alert add --type stillness` | 高靈敏度檢測 + 長時間靜止告警 |
| 🏢 辦公空間佔用檢測 | `sensewave detect` + `sensewave report --html` | 偵測工位佔用情況，生成日報 |
| 🔒 安全入侵偵測 | `sensewave monitor` + `sensewave alert add --type enter` | 偵測異常進入事件 |

---

## 💡 設計思路與迭代規劃

### 設計理念

SenseWave 的核心設計理念是 **「簡單即強大」**：

1. **零依賴哲學** —— 只使用 Python 標準函式庫，消除環境配置的複雜性，讓使用者專注於感知邏輯本身
2. **模組化架構** —— 每個功能模組（掃描、分析、檢測、報告）獨立解耦，可單獨使用也可靈活組合
3. **漸進式精度** —— 從基礎的訊號採集到進階的生命體徵估算，使用者可根據需求選擇不同精度的功能
4. **資料自主可控** —— 所有資料儲存在本地 SQLite，匯出格式通用，使用者完全掌控自己的資料

### 架構概覽

```
sensewave/
├── __init__.py          # 套件初始化
├── __main__.py          # 直接運行入口
├── cli.py               # CLI 指令解析與調度
├── config.py            # 設定管理
├── wifi_scanner.py      # WiFi 訊號掃描
├── spatial_analyzer.py  # 空間分析引擎
├── vital_estimator.py   # 生命體徵估算
├── event_detector.py    # 事件偵測引擎
├── data_manager.py      # 資料持久化管理
├── report_generator.py  # 報告生成
├── tui_dashboard.py     # TUI 儀表板
└── utils.py             # 工具函式
```

### 迭代規劃

#### v1.0（目前版本）
- ✅ WiFi 訊號採集（跨平台 + 模擬模式）
- ✅ 人體存在檢測
- ✅ 活動強度估算
- ✅ 生命體徵估算（實驗性）
- ✅ 事件偵測與告警
- ✅ 訊號指紋管理
- ✅ SQLite 資料儲存 + CSV/JSON 匯出
- ✅ ASCII 圖表 + HTML 報告
- ✅ TUI 儀表板
- ✅ 環境校準

#### v1.1（規劃中）
- 🔲 Web 儀表板（基於內建 HTTP 伺服器的瀏覽器端視覺化）
- 🔲 多房間支援（多接入點聯合感知）
- 🔲 外掛系統（支援自訂分析演算法）

#### v2.0（遠景規劃）
- 🔲 機器學習模型整合（提升偵測精度）
- 🔲 MQTT / WebSocket 即時推送
- 🔲 Docker 容器化部署
- 🔲 RESTful API 服務模式

---

## 📦 打包與部署指南

### 使用 pip 打包

```bash
# 安裝打包工具
pip install build

# 建構 sdist 和 wheel
python -m build

# 生成的套件在 dist/ 目錄下
ls dist/
# sensewave-1.0.0.tar.gz
# sensewave-1.0.0-py3-none-any.whl
```

### 發佈到 PyPI

```bash
# 安裝 twine
pip install twine

# 上傳到 PyPI（正式版）
twine upload dist/*

# 上傳到 TestPyPI（測試版）
twine upload --repository testpypi dist/*
```

### 使用 Makefile

專案內建了 Makefile，簡化常用操作：

```bash
make install      # 安裝專案
make test         # 執行測試
make lint         # 程式碼檢查
make clean        # 清理建構產物
make build        # 建構分發套件
```

### 系統級部署

```bash
# 建立虛擬環境
python -m venv /opt/sensewave
source /opt/sensewave/bin/activate

# 安裝
pip install sensewave

# 設定 systemd 服務（Linux）
# 建立 /etc/systemd/system/sensewave.service
```

範例 systemd 服務設定：

```ini
[Unit]
Description=SenseWave WiFi Sensing Service
After=network.target

[Service]
Type=simple
User=sensewave
ExecStart=/opt/sensewave/bin/sensewave monitor --continuous
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

## 🤝 貢獻指南

我們歡迎並感謝所有形式的貢獻！無論是提交 Bug 回報、改進文件，還是貢獻程式碼。

### 貢獻流程

1. 🍴 **Fork** 本儲存庫
2. 🌿 **建立特性分支**：`git checkout -b feature/your-feature-name`
3. 💾 **提交變更**：`git commit -m 'feat: 新增某功能'`
4. 📤 **推送到分支**：`git push origin feature/your-feature-name`
5. 📝 **建立 Pull Request**

### 提交規範

請遵循 [Conventional Commits](https://www.conventionalcommits.org/) 規範：

- `feat:` 新功能
- `fix:` 修復 Bug
- `docs:` 文件更新
- `style:` 程式碼格式調整（不影響邏輯）
- `refactor:` 程式碼重構
- `test:` 測試相關
- `chore:` 建構/工具鏈相關

### 開發環境搭建

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e ".[dev]"
pytest
```

### 程式碼規範

- 遵循 PEP 8 編碼規範
- 所有公共函式和類別需包含文件字串
- 新功能需附帶對應的單元測試
- 保持零外部依賴的原則

---

## 📄 開源協議

本專案基於 [MIT License](https://opensource.org/licenses/MIT) 開源。

```
MIT License

Copyright (c) 2025 SenseWave Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

<p align="center">
  <strong>用 WiFi 訊號感知世界 —— SenseWave</strong><br>
  如果覺得專案有用，歡迎 ⭐ Star 支持一下！
</p>

---
---
<a id="english"></a>

## 🎉 Introduction

### What is SenseWave?

SenseWave is a lightweight command-line tool designed for **IoT and smart spatial sensing**. It leverages **RSSI (Received Signal Strength Indicator)** fluctuations from existing WiFi network infrastructure to enable **non-contact intelligent sensing** of human presence, activity levels, and even vital signs -- no additional sensor hardware, cameras, or wearable devices required.

### Core Value Proposition

- 🏠 **Zero Hardware Cost** -- Works with your existing WiFi router and wireless adapter; no specialized sensors to purchase
- 🔒 **Privacy-Friendly** -- Analyzes only signal strength variations; no images, audio, or other sensitive data collected
- ⚡ **Ready to Use** -- Pure Python implementation with zero external dependencies; just `pip install` and go
- 🌍 **Cross-Platform** -- Full support for Linux, macOS, and Windows

### Problems We Solve

| Pain Point | SenseWave's Solution |
|------------|---------------------|
| High deployment costs of traditional sensor solutions requiring extra wiring | Reuses existing WiFi infrastructure with zero additional hardware |
| Privacy concerns with camera-based approaches | Analyzes signal strength only; no visual data involved |
| Existing open-source tools have complex dependencies and platform limitations | Pure standard library implementation; pip install and run on any platform |
| Lack of a unified CLI toolchain | 10 subcommands covering the complete workflow from data collection to reporting |

### What Sets Us Apart

Compared to similar projects like RuView, SenseWave offers these unique advantages:

- 🐍 **Pure Python** -- Zero external dependencies, no C/C++ libraries needed, incredibly simple to install and deploy
- 💻 **Fully Cross-Platform** -- Native support for Linux / macOS / Windows, not limited to any specific OS
- 🛠️ **Rich CLI Toolchain** -- 10 subcommands covering signal collection, human detection, vital sign estimation, alerting, and reporting
- 📊 **Built-in Visualization** -- ASCII real-time charts + HTML report generation for intuitive data presentation
- 🖥️ **TUI Dashboard** -- curses-based real-time terminal panel for at-a-glance monitoring
- 🔐 **Complete Signal Fingerprint System** -- Supports fingerprint enrollment, matching, and deletion for device identification and security auditing
- 🚨 **Flexible Alert Engine** -- Custom alert rules supporting enter/leave/abnormal activity/prolonged stillness event types
- 💾 **Local Data Persistence** -- SQLite storage + CSV/JSON export; your data stays entirely under your control

---

## ✨ Core Features

### 📡 WiFi Signal Collection
- **Cross-Platform Scanning** -- Automatically adapts to Linux (`iwlist`/`nmcli`), macOS (`airport`), and Windows (`netsh`) system commands
- **Smart Fallback** -- Automatically switches to **simulation mode** when no scanning tools are available, convenient for development and demos
- **Multi-Band Support** -- Compatible with both 2.4GHz and 5GHz frequency bands

### 👤 Human Presence Detection
- **RSSI Variation Analysis** -- Determines human presence based on statistical features of signal strength (mean, variance, fluctuation rate)
- **Adaptive Thresholds** -- Supports environmental calibration to automatically establish baselines for different spaces
- **Confidence Scoring** -- Provides detection confidence ratings for downstream application decision-making

### 🏃 Activity Level Estimation

Classifies human activity into four levels based on signal fluctuation amplitude and frequency:

| Level | Description | Typical Scenario |
|-------|-------------|-----------------|
| 🧘 Stationary | Minimal signal variation | Sleeping, sitting still |
| 🚶 Light | Small signal fluctuations | Office work, reading |
| 🏃 Moderate | Noticeable signal fluctuations | Walking, household chores |
| 💪 Vigorous | Dramatic signal changes | Exercise, jumping |

### ❤️ Vital Sign Estimation
- **Respiration Rate Estimation** -- Based on periodic analysis of WiFi signal phase changes
- **Heart Rate Estimation** -- Based on frequency-domain feature extraction from signal amplitude variations
- ⚠️ These estimations are **experimental features**; results are for reference only and should not be used for medical diagnosis

### 🚨 Event Detection & Alerting
Real-time detection and alert notifications for multiple event types:

- 🚪 **Entry Events** -- Detects when someone enters the monitored area
- 👋 **Exit Events** -- Detects when someone leaves the monitored area
- ⚠️ **Abnormal Activity** -- Detects activity levels outside the normal range
- ⏰ **Prolonged Stillness** -- Detects when a person has not moved for an extended period (useful for elderly care scenarios)

### 🔐 Signal Fingerprint Management
- 📝 **Fingerprint Enrollment** -- Records signal characteristic profiles for devices
- 🔍 **Fingerprint Matching** -- Compares real-time signals against enrolled fingerprints
- 🗑️ **Fingerprint Deletion** -- Manages and cleans up expired fingerprint data

### 💾 Data Management
- 🗄️ **SQLite Storage** -- All collected data is automatically persisted to a local SQLite database
- 📄 **CSV Export** -- Export data in CSV format for processing with Excel or data analysis tools
- 📋 **JSON Export** -- Export data in JSON format for programmatic processing and API integration

### 📊 Visualization & Reporting
- 📉 **ASCII Charts** -- Renders signal trend charts directly in the terminal; no additional tools needed
- 🌐 **HTML Reports** -- Generates polished HTML analysis reports viewable in any browser and easy to share

### 🖥️ TUI Dashboard
- 📺 **Real-Time Panels** -- curses-based terminal UI with multiple panels showing signal strength, activity status, and event logs simultaneously
- ⌨️ **Keyboard Interaction** -- Keyboard shortcuts to switch views, pause/resume monitoring
- 🎨 **Color Output** -- Status indicators and alerts are color-highlighted for at-a-glance readability

### 🎯 Environmental Calibration
- 📐 **Baseline Calibration** -- Collects signal baselines in an unoccupied environment to eliminate ambient noise
- 🔄 **Dynamic Updates** -- Supports periodic recalibration to adapt to environmental changes

---

## 🚀 Quick Start

### Prerequisites

- **Python** 3.8 or later
- **Operating System**: Linux / macOS / Windows
- **Network**: At least one available WiFi network interface

> 💡 **Tip**: No third-party libraries to install! SenseWave is built entirely on the Python standard library.

### Installation

**Option 1: Install from PyPI (Recommended)**

```bash
pip install sensewave
```

**Option 2: Install from Source**

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e .
```

### Quick Demo

Once installed, start using SenseWave right away with the `sensewave` command:

```bash
# Scan surrounding WiFi signals
sensewave scan

# Start human presence detection
sensewave detect

# Real-time signal monitoring
sensewave monitor

# Estimate vital signs (experimental)
sensewave vital

# Generate an HTML analysis report
sensewave report --html

# Launch the TUI dashboard
sensewave dashboard
```

### Getting Help

```bash
# View all subcommands
sensewave --help

# View detailed usage for a specific subcommand
sensewave scan --help
sensewave detect --help
sensewave monitor --help
```

---

## 📖 Detailed Usage Guide

### 1. WiFi Signal Scanning

```bash
# Basic scan
sensewave scan

# Specify scan duration (seconds)
sensewave scan --duration 30

# Specify network interface
sensewave scan --interface wlan0

# Continuous scanning mode
sensewave scan --continuous
```

### 2. Real-Time Monitoring

```bash
# Start real-time monitoring (default 60 seconds)
sensewave monitor

# Specify monitoring duration
sensewave monitor --duration 300

# Specify target BSSID
sensewave monitor --bssid AA:BB:CC:DD:EE:FF

# Set sampling interval (milliseconds)
sensewave monitor --interval 500
```

### 3. Human Presence Detection

```bash
# Start presence detection
sensewave detect

# Set detection sensitivity (0.0 ~ 1.0)
sensewave detect --sensitivity 0.8

# Specify detection duration
sensewave detect --duration 120
```

### 4. Vital Sign Estimation

```bash
# Start vital sign estimation
sensewave vital

# Specify estimation duration
sensewave vital --duration 60

# Verbose output
sensewave vital --verbose
```

> ⚠️ **Note**: Vital sign estimation is an experimental feature based on indirect inference from WiFi signal phase and amplitude changes. **It should not be used as a basis for medical diagnosis.**

### 5. Report Generation

```bash
# Generate ASCII text report
sensewave report

# Generate HTML report
sensewave report --html

# Specify report output path
sensewave report --html --output ./reports/

# Specify data time range
sensewave report --from 2025-01-01 --to 2025-01-31
```

### 6. Environmental Calibration

```bash
# Run baseline calibration (ensure the space is unoccupied)
sensewave calibrate

# Specify number of calibration samples
sensewave calibrate --samples 100

# View current calibration status
sensewave calibrate --status
```

### 7. Signal Fingerprint Management

```bash
# Enroll a new fingerprint
sensewave fingerprint add --name "MyPhone" --bssid AA:BB:CC:DD:EE:FF

# List all enrolled fingerprints
sensewave fingerprint list

# Match current signal
sensewave fingerprint match

# Delete a specific fingerprint
sensewave fingerprint delete --name "MyPhone"
```

### 8. Alert Management

```bash
# View alert rules
sensewave alert list

# Add an alert rule (alert on person entering)
sensewave alert add --type enter --notify console

# Add an alert rule (alert on prolonged stillness over 30 minutes)
sensewave alert add --type stillness --threshold 1800 --notify console

# Delete an alert rule
sensewave alert delete --id 1
```

### 9. Data Export

```bash
# Export as CSV
sensewave export --format csv --output ./data/

# Export as JSON
sensewave export --format json --output ./data/

# Export data for a specific time range
sensewave export --from 2025-01-01 --to 2025-01-31 --format csv
```

### 10. TUI Dashboard

```bash
# Launch the TUI dashboard
sensewave dashboard

# Specify refresh interval (seconds)
sensewave dashboard --refresh 2
```

Inside the TUI dashboard, you can:
- 📊 View real-time signal strength curves
- 👤 Check human presence detection status
- 📋 Browse the event log
- ⌨️ Press `q` to quit, `p` to pause/resume

### Typical Use Cases

| Scenario | Recommended Commands | Description |
|----------|---------------------|-------------|
| 🏠 Smart Home Sensing | `sensewave calibrate` then `sensewave monitor` | Calibrate the environment baseline first, then start continuous monitoring |
| 👴 Elderly Care | `sensewave detect --sensitivity 0.9` + `sensewave alert add --type stillness` | High-sensitivity detection + prolonged stillness alerts |
| 🏢 Office Space Occupancy | `sensewave detect` + `sensewave report --html` | Detect desk occupancy and generate daily reports |
| 🔒 Security Intrusion Detection | `sensewave monitor` + `sensewave alert add --type enter` | Detect unauthorized entry events |

---

## 💡 Design Philosophy & Roadmap

### Design Principles

SenseWave is built on the core philosophy of **"Simplicity is Power"**:

1. **Zero-Dependency Philosophy** -- Uses only the Python standard library, eliminating environment configuration complexity so users can focus on sensing logic
2. **Modular Architecture** -- Each functional module (scanning, analysis, detection, reporting) is independently decoupled and can be used alone or flexibly combined
3. **Progressive Precision** -- From basic signal collection to advanced vital sign estimation, users can choose different precision levels based on their needs
4. **Data Sovereignty** -- All data is stored in a local SQLite database with universal export formats; users retain full control over their data

### Architecture Overview

```
sensewave/
├── __init__.py          # Package initialization
├── __main__.py          # Direct execution entry point
├── cli.py               # CLI command parsing and dispatch
├── config.py            # Configuration management
├── wifi_scanner.py      # WiFi signal scanning
├── spatial_analyzer.py  # Spatial analysis engine
├── vital_estimator.py   # Vital sign estimation
├── event_detector.py    # Event detection engine
├── data_manager.py      # Data persistence management
├── report_generator.py  # Report generation
├── tui_dashboard.py     # TUI dashboard
└── utils.py             # Utility functions
```

### Roadmap

#### v1.0 (Current Release)
- ✅ WiFi signal collection (cross-platform + simulation mode)
- ✅ Human presence detection
- ✅ Activity level estimation
- ✅ Vital sign estimation (experimental)
- ✅ Event detection & alerting
- ✅ Signal fingerprint management
- ✅ SQLite data storage + CSV/JSON export
- ✅ ASCII charts + HTML reports
- ✅ TUI dashboard
- ✅ Environmental calibration

#### v1.1 (Planned)
- 🔲 Web dashboard (browser-based visualization via built-in HTTP server)
- 🔲 Multi-room support (multi-access-point joint sensing)
- 🔲 Plugin system (custom analysis algorithms)

#### v2.0 (Long-Term Vision)
- 🔲 Machine learning model integration (improved detection accuracy)
- 🔲 MQTT / WebSocket real-time push
- 🔲 Docker containerized deployment
- 🔲 RESTful API service mode

---

## 📦 Packaging & Deployment Guide

### Building with pip

```bash
# Install build tools
pip install build

# Build sdist and wheel
python -m build

# Generated packages are in the dist/ directory
ls dist/
# sensewave-1.0.0.tar.gz
# sensewave-1.0.0-py3-none-any.whl
```

### Publishing to PyPI

```bash
# Install twine
pip install twine

# Upload to PyPI (production)
twine upload dist/*

# Upload to TestPyPI (staging)
twine upload --repository testpypi dist/*
```

### Using the Makefile

The project includes a Makefile to simplify common operations:

```bash
make install      # Install the project
make test         # Run tests
make lint         # Code linting
make clean        # Clean build artifacts
make build        # Build distribution packages
```

### System-Level Deployment

```bash
# Create a virtual environment
python -m venv /opt/sensewave
source /opt/sensewave/bin/activate

# Install
pip install sensewave

# Configure as a systemd service (Linux)
# Create /etc/systemd/system/sensewave.service
```

Example systemd service configuration:

```ini
[Unit]
Description=SenseWave WiFi Sensing Service
After=network.target

[Service]
Type=simple
User=sensewave
ExecStart=/opt/sensewave/bin/sensewave monitor --continuous
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

## 🤝 Contributing

We welcome and appreciate contributions of all kinds -- whether it's filing bug reports, improving documentation, or contributing code.

### Contribution Workflow

1. 🍴 **Fork** this repository
2. 🌿 **Create a feature branch**: `git checkout -b feature/your-feature-name`
3. 💾 **Commit your changes**: `git commit -m 'feat: add some feature'`
4. 📤 **Push to the branch**: `git push origin feature/your-feature-name`
5. 📝 **Create a Pull Request**

### Commit Convention

Please follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation update
- `style:` Code formatting (no logic changes)
- `refactor:` Code refactoring
- `test:` Test-related changes
- `chore:` Build/toolchain changes

### Setting Up the Development Environment

```bash
git clone https://github.com/gitstq/SenseWave.git
cd SenseWave
pip install -e ".[dev]"
pytest
```

### Code Standards

- Follow PEP 8 coding conventions
- All public functions and classes must include docstrings
- New features must include corresponding unit tests
- Maintain the zero-external-dependency principle

---

## 📄 License

This project is licensed under the [MIT License](https://opensource.org/licenses/MIT).

```
MIT License

Copyright (c) 2025 SenseWave Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

<p align="center">
  <strong>Sense the World with WiFi Signals -- SenseWave</strong><br>
  If you find this project useful, please give it a ⭐ Star!
</p>
