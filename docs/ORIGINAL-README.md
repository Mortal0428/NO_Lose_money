# no_lose

`no_lose` 是一个 Windows 本地网页打卡提醒助手。第一版目标是降低忘记下班打卡的风险：到点自动打开打卡网页、保留浏览器登录态、识别基础页面状态、弹出强提醒，并记录每天执行结果。

## 当前边界

第一版不做验证码绕过，也不做未经授权的完全无人值守打卡。推荐流程是：

```text
到点触发
  -> 打开打卡网页
  -> 复用浏览器登录态
  -> 尝试识别已打卡/登录/验证码/按钮状态
  -> 需要人工时持续提醒
  -> 写入本地日志
```

如果公司或打卡平台提供正式 API、免验证码授权或内部自动化许可，可以在后续版本扩展为全自动。

## 目录结构

```text
E:\no_lose\
  config.example.json
  requirements.txt
  src\no_lose\
    runner.py
    config.py
    browser_flow.py
    notifier.py
    audit_log.py
  scripts\
    run_once.ps1
    install_task.ps1
    uninstall_task.ps1
  logs\
```

## 安装

建议在项目目录下创建虚拟环境：

```powershell
cd E:\no_lose
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

## 配置

复制配置模板：

```powershell
Copy-Item .\config.example.json .\config.json
```

然后修改 `config.json`：

- `clock_url`：你的打卡网页地址。
- `clock_out_time`：下班打卡时间，例如 `18:00`。
- `selectors.success_text`：页面打卡成功时出现的文字。
- `selectors.already_done_text`：页面已打卡时出现的文字。
- `selectors.login_required_text`：页面要求登录时出现的文字。
- `selectors.manual_required_text`：页面要求验证码或人工确认时出现的文字。
- `selectors.clock_button_text`：页面上的打卡按钮文字。

不要把真实密码写入 `config.json`。第一版优先使用 Playwright 的本地浏览器 profile 保持登录态。

## 单次运行

```powershell
.\scripts\run_once.ps1
```

第一次运行时，浏览器会打开打卡页面。你可以手动登录一次，后续会尽量复用本地浏览器 profile。

## 安装每日定时任务

默认每天 `18:00` 触发：

```powershell
.\scripts\install_task.ps1
```

指定时间：

```powershell
.\scripts\install_task.ps1 -ClockTime "18:30"
```

卸载定时任务：

```powershell
.\scripts\uninstall_task.ps1
```

## 日志

运行日志写入：

```text
E:\no_lose\logs\runs.jsonl
```

每行是一条 JSON 事件，包含触发时间、结果状态和失败原因。

## 后续可扩展方向

- 接入 Windows Credential Manager 管理凭据。
- 根据真实打卡页面补充更准确的状态识别规则。
- 增加企业微信、邮件或手机推送兜底。
- 在公司明确授权时接入正式 API 或自动化白名单。