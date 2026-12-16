# NO_Lose_money（No Lose Money）

Windows 本地 OA 工作日志与打卡提醒自动化助手：到点打开网页、复用登录态、识别页面状态并强提醒，减少忘记打卡或漏填工作日志的风险。

[![GitHub stars](https://img.shields.io/github/stars/Mortal0428/NO_Lose_money?style=flat-square)](https://github.com/Mortal0428/NO_Lose_money/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/Mortal0428/NO_Lose_money?style=flat-square)](https://github.com/Mortal0428/NO_Lose_money/forks)
[![Last commit](https://img.shields.io/github/last-commit/Mortal0428/NO_Lose_money?style=flat-square)](https://github.com/Mortal0428/NO_Lose_money/commits)
[![Repo size](https://img.shields.io/github/repo-size/Mortal0428/NO_Lose_money?style=flat-square)](https://github.com/Mortal0428/NO_Lose_money)

## 功能特性

- **GUI 配置界面**：在桌面窗口中维护打卡地址、执行时间、工作日志内容等配置并保存（`src/no_lose/gui.py`）。
- **浏览器自动化**：基于 Playwright 打开 OA / 打卡网页，复用本地浏览器 profile 保持登录态，识别已打卡、需登录、需验证码等页面状态。
- **验证码识别与自动登录**：可选启用登录流程，使用 ddddocr 识别图片验证码并自动重试（次数可配置）。
- **工作日志自动填写**：按配置填写问题描述、是否解决、明日安排，可选自动提交（默认不自动提交）。
- **定时执行与失败重试**：支持每日定点自动执行、系统/联网时间源、失败自动重试与 Windows 定时任务脚本。
- **提醒与桌宠**：到点强提醒（声音与重复提醒可配置），桌宠窗口显示运行状态。
- **本地审计日志**：每次运行结果写入 `logs/runs.jsonl`，便于排查失败原因。
- **打包分发**：提供 PyInstaller 打包脚本（`build.py` / `NoLoseMoney.spec`）与 Inno Setup 安装脚本（`installer.iss`）。

> 使用边界：请仅在你有权使用的系统上、按所在单位的规定使用自动化功能；需要人工确认（验证码、二次验证等）时以人工操作为准。

## 快速开始

环境要求：Windows、Python 3（使用说明中为 Python 3.13）。

```powershell
git clone https://github.com/Mortal0428/NO_Lose_money.git
cd NO_Lose_money
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .\config.example.json .\config.json
```

然后编辑 `config.json`（或启动 GUI 后在界面中修改）：

- `clock_url`：打卡 / OA 网页地址；
- `clock_out_time` / `scheduler.run_at`：执行时间，例如 `18:00`；
- `login`：是否启用自动登录及账号字段（见下方安全提示）；
- `worklog`：工作日志的问题描述、是否解决、明日安排；
- `selectors`：页面状态识别文字（打卡成功、已打卡、登录、验证码、打卡按钮）。

启动 GUI：

```powershell
.\scripts\run_gui.ps1
```

单次运行（无 GUI 流程）：

```powershell
.\scripts\run_once.ps1
```

安装 / 卸载每日定时任务：

```powershell
.\scripts\install_task.ps1 -ClockTime "18:30"
.\scripts\uninstall_task.ps1
```

打包为 Windows 程序（输出 `dist/NoLoseMoney/NoLoseMoney.exe`）：

```powershell
pip install pyinstaller
python build.py
```

> 安全提示：`config.json` 可能包含账号等敏感信息，已被 `.gitignore` 忽略，请勿提交到仓库或分享给他人；优先复用浏览器登录态，避免明文保存密码。

## 项目结构

```text
NO_Lose_money/
├── main.py                  # PyInstaller 打包入口，启动 GUI
├── config.example.json      # 配置模板（复制为 config.json 后修改）
├── requirements.txt         # playwright / plyer / ddddocr / Pillow
├── build.py                 # PyInstaller 打包脚本
├── NoLoseMoney.spec         # PyInstaller 配置
├── installer.iss            # Inno Setup 安装包脚本
├── docs/
│   ├── 使用说明.md           # 详细使用说明
│   └── ORIGINAL-README.md   # 标准化前的原 README 存档
├── scripts/                 # 运行、定时任务与调试脚本（PowerShell / Python）
└── src/no_lose/
    ├── gui.py               # GUI 主界面
    ├── browser_flow.py      # 浏览器自动化流程
    ├── config.py            # 配置加载
    ├── runner.py            # 单次运行入口
    ├── notifier.py          # 提醒通知
    ├── audit_log.py         # 本地审计日志
    ├── pet_window.py        # 桌宠窗口
    └── time_source.py       # 时间源（系统 / 联网）
```

## 文档

- [使用说明](docs/使用说明.md)：安装、首次配置、手动/定时执行与设置项说明。
- [原 README 存档](docs/ORIGINAL-README.md)：项目早期的设计边界与运行说明。

## 许可证

本仓库未声明开源许可证（无 LICENSE 文件），默认保留全部权利；如需使用请先联系作者。
