from __future__ import annotations

import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import http.server
import socketserver
import subprocess
import shutil
import webbrowser
from pathlib import Path
from typing import Any

from no_lose.audit_log import LOG_PATH, TEXT_LOG_PATH, write_event
from no_lose.browser_flow import run_browser_flow
from no_lose.config import DEFAULT_CONFIG_PATH, EXAMPLE_CONFIG_PATH, load_config
from no_lose.demo_flow import run_frontend_demo_flow
from no_lose.pet_window import PetWindow, PetWindowOptions
from no_lose.time_source import format_countdown, get_current_time, seconds_until_run, should_run_now, today_key


def launch_browser_app(url: str) -> subprocess.Popen | None:
    """Launch Microsoft Edge or Google Chrome in standalone App mode with isolated profile."""
    # Ensure profile_dir is outside the temporary _MEIPASS folder in frozen builds
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        profile_dir = exe_dir / "runtime" / "gui-profile"
    else:
        profile_dir = Path(__file__).resolve().parent / "runtime" / "gui-profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    # Clean up SingletonLock to avoid browser launch hang after abnormal exit
    lock_file = profile_dir / "SingletonLock"
    if lock_file.exists():
        try:
            lock_file.unlink()
        except Exception:
            pass
    
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    
    exe_path = None
    for name in ("msedge", "chrome"):
        path = shutil.which(name)
        if path:
            exe_path = path
            break
            
    if not exe_path:
        for p in candidates:
            if os.path.exists(p):
                exe_path = p
                break
                
    if exe_path:
        # Launch browser in standalone isolated app mode
        cmd = [
            exe_path,
            f"--app={url}",
            f"--user-data-dir={profile_dir.resolve()}",
            "--window-size=1180,680",
            "--no-first-run",
            "--no-default-browser-check"
        ]
        try:
            return subprocess.Popen(cmd)
        except Exception:
            pass
            
    # Fallback to default system browser tab
    webbrowser.open(url)
    return None


def find_free_port() -> int:
    """Try to bind to 18999, fallback to auto allocated port."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("", 18999))
        s.close()
        return 18999
    except Exception:
        pass
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class AppHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        # Disable console flooding of request logs
        pass

    def do_GET(self):
        path = self.path.split('?')[0]
        if path == "/favicon.ico":
            project_dir = Path(__file__).resolve().parent.parent.parent
            target_file = project_dir / "assets" / "NoLoseMoney.ico"
            if target_file.exists() and target_file.is_file():
                self.send_response(200)
                self.send_header('Content-Type', 'image/x-icon')
                self.end_headers()
                with target_file.open('rb') as f:
                    self.wfile.write(f.read())
                return
            else:
                self.send_error(404, "Favicon not found")
                return
                
        assets_dir = Path(__file__).resolve().parent / "assets"
        if path in ("/", "/dashboard.html"):
            target_file = assets_dir / "dashboard.html"
        else:
            rel_path = path.lstrip('/')
            target_file = assets_dir / rel_path
            
        if target_file.exists() and target_file.is_file():
            self.send_response(200)
            suffix = target_file.suffix.lower()
            if suffix == ".html":
                self.send_header('Content-Type', 'text/html; charset=utf-8')
            elif suffix == ".css":
                self.send_header('Content-Type', 'text/css; charset=utf-8')
            elif suffix == ".js":
                self.send_header('Content-Type', 'application/javascript; charset=utf-8')
            elif suffix in (".png", ".webp", ".jpg", ".jpeg"):
                self.send_header('Content-Type', f'image/{suffix.replace(".", "")}')
            self.end_headers()
            with target_file.open('rb') as f:
                self.wfile.write(f.read())
        else:
            self.send_error(404, "File not found")

    def do_POST(self):
        path = self.path.split('?')[0]
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = b""
        if content_length > 0:
            post_data = self.rfile.read(content_length)
            
        data = {}
        if post_data:
            try:
                data = json.loads(post_data.decode('utf-8'))
            except Exception:
                pass

        global_app = AppGui.instance
        if not global_app:
            self.send_error(500, "App instance not ready")
            return
            
        if path == "/api/loadConfig":
            cfg = global_app.load_raw_config()
            self._send_json(cfg)
        elif path == "/api/loadHolidays":
            holidays_data = {}
            holidays_file = Path(__file__).resolve().parent / "assets" / "holidays.json"
            if holidays_file.exists():
                try:
                    with holidays_file.open("r", encoding="utf-8") as hf:
                        holidays_data = json.load(hf)
                except Exception:
                    pass
            self._send_json(holidays_data)
        elif path == "/api/updateHolidays":
            year = data.get("year", "")
            if not year:
                import time
                year = time.strftime("%Y")
            success, msg = global_app.update_holidays_manually(year)
            global_app.status_queue.put(f"智能更新状态：{msg}")
            self._send_json({"success": success, "message": msg})
        elif path == "/api/saveConfig":
            success = global_app.save_config(data)
            self._send_json({"success": success})
        elif path == "/api/startAutomation":
            global_app.start_automation()
            self._send_json({"status": "started"})
        elif path == "/api/stopAutomation":
            global_app.stop_automation()
            self._send_json({"status": "stopped"})
        elif path == "/api/startDemo":
            global_app.start_demo()
            self._send_json({"status": "started"})
        elif path == "/api/minimizeToPet":
            global_app.close_requested_via_api = True
            global_app.show_pet()
            self._send_json({"status": "ok"})
        elif path == "/api/closeApp":
            global_app.close_requested_via_api = True
            action = data.get("action", "")
            if action == "force_close":
                self._send_json({"status": "closed"})
                threading.Thread(target=global_app.close).start()
            elif action == "minimize":
                self._send_json({"status": "minimized"})
                threading.Thread(target=global_app.show_pet).start()
            else:
                cfg = global_app.load_raw_config()
                pet_enabled = cfg.get("pet", {}).get("enabled", True)
                minimize_to_pet = cfg.get("pet", {}).get("minimize_to_pet", False)
                if pet_enabled and minimize_to_pet:
                    self._send_json({"status": "minimized"})
                    threading.Thread(target=global_app.show_pet).start()
                else:
                    self._send_json({"status": "closed"})
                    threading.Thread(target=global_app.close).start()
        elif path == "/api/pollStatus":
            with global_app.web_status_lock:
                msgs = list(global_app.web_status_buffer)
                global_app.web_status_buffer.clear()
            self._send_json(msgs)
        elif path == "/api/pollScheduler":
            status_text = global_app.get_scheduler_status()
            self._send_json({"statusText": status_text})
        else:
            self.send_error(404, "API endpoint not found")

    def _send_json(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))


class AppGui:
    instance: AppGui | None = None

    def __init__(self, tk_root: tk.Tk) -> None:
        AppGui.instance = self
        self.tk_root = tk_root
        self.config_path = DEFAULT_CONFIG_PATH
        self.status_queue: queue.Queue[str] = queue.Queue()
        self.is_running = False
        self._cancel_event = threading.Event()
        self.last_auto_run_date = ""
        self.active_threads = []
        self.kill_flag = threading.Event()
        self.close_requested_via_api = False
        
        # Tkinter mascot window refs on main thread
        self.pet_window = None
        self.tk_queue = queue.Queue()
        self.poll_job = None
        
        # Register Tkinter task poller in main thread loop
        def poll_tk_queue():
            while True:
                try:
                    task = self.tk_queue.get_nowait()
                    task()
                except queue.Empty:
                    break
                except Exception:
                    pass
            if not self.kill_flag.is_set():
                try:
                    self.poll_job = self.tk_root.after(100, poll_tk_queue)
                except Exception:
                    pass
                
        try:
            self.poll_job = self.tk_root.after(100, poll_tk_queue)
        except Exception:
            pass
        
        # Web status buffers
        self.web_status_buffer = []
        self.web_status_lock = threading.Lock()
        
        # Browser process reference
        self.browser_proc = None
        self.port = 18999
        
        # 异步静默尝试联网更新节假日数据
        threading.Thread(target=self._update_holidays_from_network, daemon=True).start()

    def load_raw_config(self) -> dict[str, Any]:
        path = self.config_path if self.config_path.exists() else EXAMPLE_CONFIG_PATH
        try:
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)
        except Exception:
            try:
                with EXAMPLE_CONFIG_PATH.open("r", encoding="utf-8") as file:
                    return json.load(file)
            except Exception:
                return {}

    def save_config(self, data: dict[str, Any]) -> bool:
        temp_path = self.config_path.with_suffix(".tmp")
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with temp_path.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
            temp_path.replace(self.config_path)
            self.status_queue.put("配置保存成功。")
            
            # If pet window is alive, update its options on the fly!
            if self.pet_window is not None and self.tk_queue is not None:
                def _update():
                    if self.pet_window is not None and self.pet_window.winfo_exists():
                        config = load_config(self.config_path)
                        options = PetWindowOptions(
                            scale=config.pet.scale,
                            animation_interval_ms=config.pet.animation_interval_ms,
                            show_status_bubble=config.pet.show_status_bubble,
                            opacity=config.pet.opacity
                        )
                        self.pet_window.update_options(options)
                self.tk_queue.put(_update)
                
            return True
        except Exception as exc:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception:
                    pass
            self.status_queue.put(f"配置保存失败：{exc}")
            return False

    def start_automation(self) -> None:
        if self.is_running:
            self.status_queue.put("自动化已在运行中，请等待。")
            return
        self.is_running = True
        self._cancel_event.clear()
        self.status_queue.put("正在启动浏览器并执行自动填写...")
        t = threading.Thread(target=self._run_automation, daemon=True)
        t.start()
        self.active_threads.append(t)

    def start_demo(self) -> None:
        if self.is_running:
            self.status_queue.put("当前有任务在运行中，请等待。")
            return
        self.is_running = True
        self._cancel_event.clear()
        self.status_queue.put("正在启动本地前台演示...")
        t = threading.Thread(target=self._run_demo_automation, daemon=True)
        t.start()
        self.active_threads.append(t)

    def stop_automation(self) -> None:
        self._cancel_event.set()
        self.status_queue.put("正在停止自动化流程...")

    def _run_demo_automation(self) -> None:
        success = False
        try:
            result = run_frontend_demo_flow(load_config(self.config_path))
            success = (result.status.value in ("success", "already_done"))
            self.status_queue.put(f"前台演示完成：{result.status.value} / {result.detail}")
        except Exception as exc:
            self.status_queue.put(f"前台演示失败：{exc}")
        finally:
            self.is_running = False
            self._update_stats(success)
            self.status_queue.put("__DONE__")

    def _run_automation(self) -> None:
        success = False
        try:
            config = load_config(self.config_path)
            max_retries = 1 if not config.gui.auto_retry_on_failure else max(1, config.gui.max_full_retries)
            for attempt in range(1, max_retries + 1):
                if self._cancel_event.is_set():
                    self.status_queue.put("已手动停止自动化。")
                    return
                if attempt > 1:
                    self.status_queue.put(f"第 {attempt}/{max_retries} 次重试...")
                result = run_browser_flow(config, cancel_event=self._cancel_event)
                if result.status.value in ("success", "already_done"):
                    success = True
                    self.status_queue.put(f"执行完成：{result.status.value} / {result.detail}")
                    return
                if attempt < max_retries:
                    self.status_queue.put(f"本次未成功（{result.detail}），3秒后自动重试...")
                    for _ in range(6):
                        if self._cancel_event.is_set():
                            self.status_queue.put("已手动停止自动化。")
                            return
                        time.sleep(0.5)
            self.status_queue.put(f"执行完成：{result.status.value} / {result.detail}")
        except Exception as exc:
            self.status_queue.put(f"执行失败：{exc}")
        finally:
            self.is_running = False
            self._update_stats(success)
            self.status_queue.put("__DONE__")

    def _update_stats(self, success: bool) -> None:
        try:
            cfg = self.load_raw_config()
            stats = cfg.setdefault("stats", {
                "total_runs": 0,
                "success_runs": 0,
                "failed_runs": 0,
                "history": []
            })
            stats["total_runs"] = stats.get("total_runs", 0) + 1
            if success:
                stats["success_runs"] = stats.get("success_runs", 0) + 1
            else:
                stats["failed_runs"] = stats.get("failed_runs", 0) + 1
                
            today = time.strftime("%m-%d")
            history = stats.setdefault("history", [])
            found = False
            for item in history:
                if item.get("date") == today:
                    item["count"] = item.get("count", 0) + 1
                    found = True
                    break
            if not found:
                history.append({"date": today, "count": 1})
            if len(history) > 7:
                stats["history"] = history[-7:]
                
            self.save_config(cfg)
        except Exception:
            pass

    def get_scheduler_status(self) -> str:
        try:
            config = load_config(self.config_path)
            if not config.scheduler.enabled:
                return "自动执行已启用：未开启自动执行"
            current = get_current_time(config.scheduler.time_source)
            now = current.value
            countdown = format_countdown(seconds_until_run(now, config.scheduler.run_at))
            return f"自动执行已启用：下次执行时间 {config.scheduler.run_at} / 距离下一次 {countdown}"
        except Exception as e:
            return f"获取调度状态失败: {e}"

    def _poll_queues(self) -> None:
        """Poll the python status queue and forward to pet and web buffer."""
        while not self.kill_flag.is_set():
            try:
                msg = self.status_queue.get(timeout=0.2)
                
                # Push to web buffer
                with self.web_status_lock:
                    self.web_status_buffer.append(msg)
                
                # Forward status to tkinter pet window
                if self.tk_queue is not None:
                    def _update_pet(message=msg):
                        if self.pet_window is not None and self.pet_window.winfo_exists():
                            short = message[:24] if len(message) > 24 else message
                            self.pet_window.set_status(short)
                    self.tk_queue.put(_update_pet)
            except queue.Empty:
                pass
            except Exception:
                pass

    def _poll_scheduler(self) -> None:
        """Calculate countdowns and trigger scheduler check (pure python thread)."""
        while not self.kill_flag.is_set():
            try:
                config = load_config(self.config_path)
                if not config.scheduler.enabled:
                    if self.kill_flag.wait(5):
                        break
                    continue

                current = get_current_time(config.scheduler.time_source)
                now = current.value

                # 校验今日打卡规则
                raw_cfg = self.load_raw_config()
                sched_cfg = raw_cfg.get("scheduler", {})
                workdays = sched_cfg.get("workdays", [1, 2, 3, 4, 5])
                exclude_dates = sched_cfg.get("exclude_dates", [])
                force_work_dates = sched_cfg.get("force_work_dates", [])
                
                import datetime
                today_dt = datetime.datetime.now()
                current_weekday = today_dt.isoweekday()  # 1-7 (周一到周日)
                today_str = today_dt.strftime("%Y-%m-%d")
                current_year_str = today_dt.strftime("%Y")
                
                # 读取本地节假日数据，校验是否属于法定节假日/补班日
                is_official_holiday = False
                is_official_workday = False
                
                holidays_file = Path(__file__).resolve().parent / "assets" / "holidays.json"
                if holidays_file.exists():
                    try:
                        with holidays_file.open("r", encoding="utf-8") as hf:
                            hdata = json.load(hf)
                            year_data = hdata.get(current_year_str, {})
                            if today_str in year_data.get("holidays", []):
                                is_official_holiday = True
                            elif today_str in year_data.get("workdays", []):
                                is_official_workday = True
                    except Exception:
                        pass
                
                # 优先级判定链：
                # 1. 强制上班 (今日上班) -> 放行
                # 2. 强制不上班 (今日不上班) -> 拦截
                # 3. 法定节假日放假 -> 拦截
                # 4. 调休补班工作日 -> 放行
                # 5. 常规周工作日 -> 放行
                should_trigger = False
                
                if today_str in force_work_dates:
                    should_trigger = True
                elif today_str in exclude_dates:
                    should_trigger = False
                elif is_official_holiday:
                    should_trigger = False
                elif is_official_workday:
                    should_trigger = True
                elif current_weekday in workdays:
                    should_trigger = True
                else:
                    should_trigger = False

                if not should_trigger:
                    if self.kill_flag.wait(5):
                        break
                    continue

                # Check if we should trigger run now
                if not self.is_running and should_run_now(now, config.scheduler.run_at):
                    run_date = today_key(now)
                    if not (config.scheduler.run_once_per_day and self.last_auto_run_date == run_date):
                        self.last_auto_run_date = run_date
                        self.status_queue.put(f"到达自动执行时间：{config.scheduler.run_at}，开始自动填写。")
                        self.start_automation()

            except Exception:
                pass
            if self.kill_flag.wait(5):
                break

    def close(self) -> None:
        self.kill_flag.set()
        self._cancel_event.set()
        
        # Join active threads to release file locks (like playwright node driver) before exiting
        for t in list(self.active_threads):
            if t.is_alive() and t != threading.current_thread():
                t.join(timeout=1.0)
                
        if hasattr(self, "poll_job") and self.poll_job is not None:
            try:
                self.tk_root.after_cancel(self.poll_job)
            except Exception:
                pass
            self.poll_job = None
        if hasattr(self, "check_job") and self.check_job is not None:
            try:
                self.tk_root.after_cancel(self.check_job)
            except Exception:
                pass
            self.check_job = None
        if self.pet_window is not None:
            try:
                self.pet_window.destroy()
            except Exception:
                pass
            self.pet_window = None
        if self.tk_root is not None:
            try:
                self.tk_root.destroy()
            except Exception:
                pass
        if self.browser_proc is not None:
            try:
                self.browser_proc.terminate()
            except Exception:
                pass
        sys.exit(0)

    def show_pet(self) -> None:
        cfg = self.load_raw_config()
        if not cfg.get("pet", {}).get("enabled", True):
            self.close()
            return

        if self.tk_queue is None:
            return
            
        # Kill current browser UI process
        if self.browser_proc is not None:
            try:
                self.browser_proc.terminate()
                self.browser_proc = None
            except Exception:
                pass
                
        def _create():
            if self.pet_window is not None:
                try:
                    self.pet_window.destroy()
                except Exception:
                    pass
            config = load_config(self.config_path)
            options = PetWindowOptions(
                scale=config.pet.scale,
                animation_interval_ms=config.pet.animation_interval_ms,
                show_status_bubble=config.pet.show_status_bubble,
                opacity=config.pet.opacity
            )
            self.pet_window = PetWindow(
                self.tk_root,
                on_restore=self.restore_from_pet,
                on_run_now=self.start_automation,
                on_exit=self.close,
                options=options
            )
            self.pet_window.deiconify()
            current_status = self.get_scheduler_status()
            self.pet_window.set_status(current_status)
                
        self.tk_queue.put(_create)

    def _update_holidays_from_network(self) -> None:
        """Asynchronously download the latest official Chinese holidays list from Timor API."""
        time.sleep(15)
        current_year = time.strftime("%Y")
        try:
            self.update_holidays_manually(current_year)
        except Exception:
            pass

    def update_holidays_manually(self, year: str) -> tuple[bool, str]:
        """Manually trigger download of official holidays list for a specific year."""
        import urllib.request
        import urllib.error
        
        url = f"https://timor.tech/api/holiday/year/{year}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.0.0 Safari/537.36"
        }
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as response:
                content = response.read().decode("utf-8")
                res_data = json.loads(content)
                if res_data.get("code") == 0 and isinstance(res_data.get("holiday"), dict):
                    holiday_dict = res_data["holiday"]
                    holidays_list = []
                    workdays_list = []
                    names_dict = {}
                    
                    for k, v in holiday_dict.items():
                        date_str = f"{year}-{k}"
                        name = v.get("name", "")
                        if v.get("holiday") is True:
                            holidays_list.append(date_str)
                            if name:
                                names_dict[date_str] = name
                        elif v.get("holiday") is False:
                            try:
                                parts = k.split("-")
                                month = int(parts[0])
                                day = int(parts[1])
                                import datetime
                                dt = datetime.date(int(year), month, day)
                                if dt.isoweekday() in (6, 7): # 周六或周日补班
                                    workdays_list.append(date_str)
                                    if name:
                                        names_dict[date_str] = name
                            except Exception:
                                pass
                                
                    if holidays_list:
                        holidays_file = Path(__file__).resolve().parent / "assets" / "holidays.json"
                        local_data = {}
                        if holidays_file.exists():
                            try:
                                with holidays_file.open("r", encoding="utf-8") as hf:
                                    local_data = json.load(hf)
                            except Exception:
                                pass
                        local_data[year] = {
                            "holidays": sorted(list(set(holidays_list))),
                            "workdays": sorted(list(set(workdays_list))),
                            "names": names_dict
                        }
                        with holidays_file.open("w", encoding="utf-8") as hf:
                            json.dump(local_data, hf, ensure_ascii=False, indent=2)
                        return True, f"成功同步并保存了 {year} 年的假期数据。"
                    else:
                        return False, "API 未返回有效的假期列表。"
                else:
                    return False, f"API 状态异常: {res_data.get('code')}"
        except Exception as e:
            return False, f"网络更新失败: {e}"

    def restore_from_pet(self) -> None:
        if self.tk_queue is None:
            return
            
        # 防抖处理：如果浏览器应用主窗口已经启动且在运行中，则忽略
        if self.browser_proc is not None:
            ret = self.browser_proc.poll()
            if ret is None:
                return
            
        def _hide():
            if self.pet_window is not None:
                self.pet_window.withdraw()
        self.tk_queue.put(_hide)
        
        # Relaunch browser app window
        url = f"http://127.0.0.1:{self.port}"
        self.browser_proc = launch_browser_app(url)
        self.close_requested_via_api = False


class CloseConfirmDialog(tk.Toplevel):
    def __init__(self, master, on_minimize, on_exit):
        super().__init__(master)
        self.title("关闭 No Lose Money")
        self.geometry("380x180")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg="#1f2937")
        
        # Center the window on screen
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = (screen_width - 380) // 2
        y = (screen_height - 180) // 2
        self.geometry(f"+{x}+{y}")
        
        # Label
        lbl = tk.Label(
            self,
            text="您已关闭 No Lose Money 主窗口，请选择程序运行方式：",
            bg="#1f2937",
            fg="#f3f4f6",
            font=("Microsoft YaHei UI", 10, "bold"),
            wraplength=340,
            justify=tk.LEFT
        )
        lbl.pack(pady=20, padx=20)
        
        # Buttons Frame
        btn_frame = tk.Frame(self, bg="#1f2937")
        btn_frame.pack(fill=tk.X, padx=20, pady=10)
        
        def do_minimize():
            self.destroy()
            on_minimize()
            
        def do_exit():
            self.destroy()
            on_exit()
            
        self.protocol("WM_DELETE_WINDOW", do_minimize)
            
        # Minimize button
        btn_min = tk.Button(
            btn_frame,
            text="最小化至后台 (桌宠模式)",
            bg="#0071e3",
            fg="white",
            activebackground="#005bb5",
            activeforeground="white",
            font=("Microsoft YaHei UI", 9, "bold"),
            command=do_minimize,
            relief=tk.FLAT,
            padx=10,
            pady=5
        )
        btn_min.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)
        
        # Exit button
        btn_exit = tk.Button(
            btn_frame,
            text="彻底退出程序",
            bg="#ef4444",
            fg="white",
            activebackground="#dc2626",
            activeforeground="white",
            font=("Microsoft YaHei UI", 9, "bold"),
            command=do_exit,
            relief=tk.FLAT,
            padx=10,
            pady=5
        )
        btn_exit.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=5)


def main() -> None:
    # Initialize Tkinter root window on main thread and hide it
    root = tk.Tk()
    root.withdraw()

    app = AppGui(root)
    app.port = find_free_port()
    
    # Start polling threads
    t_queue = threading.Thread(target=app._poll_queues, daemon=True)
    t_sched = threading.Thread(target=app._poll_scheduler, daemon=True)
    
    t_queue.start()
    t_sched.start()
    
    app.active_threads.extend([t_queue, t_sched])
    
    # Start local HTTP server in background thread
    def start_http():
        server_address = ("127.0.0.1", app.port)
        with socketserver.TCPServer(server_address, AppHTTPRequestHandler) as httpd:
            httpd.serve_forever()
            
    t_http = threading.Thread(target=start_http, daemon=True)
    t_http.start()
    app.active_threads.append(t_http)
    
    # Relaunch browser app window
    url = f"http://127.0.0.1:{app.port}"
    app.browser_proc = launch_browser_app(url)
    
    app.check_job = None
    def check_browser_life():
        if app.browser_proc is not None:
            ret = app.browser_proc.poll()
            if ret is not None:
                app.browser_proc = None
                
                # Check if it was closed via API (/api/closeApp or /api/minimizeToPet)
                if app.close_requested_via_api:
                    return
                
                # Check if pet is enabled
                cfg = app.load_raw_config()
                pet_enabled = cfg.get("pet", {}).get("enabled", True)
                if not pet_enabled:
                    app.close()
                    return
                
                # Otherwise, native window closed. Show popup on main thread.
                is_pet_active = app.pet_window is not None and app.pet_window.winfo_exists() and app.pet_window.winfo_ismapped()
                if not is_pet_active:
                    def show_confirm():
                        dialog = CloseConfirmDialog(
                            root,
                            on_minimize=app.show_pet,
                            on_exit=app.close
                        )
                        dialog.focus_force()
                    app.tk_queue.put(show_confirm)
        if not app.kill_flag.is_set():
            try:
                app.check_job = root.after(1000, check_browser_life)
            except Exception:
                pass
            
    try:
        app.check_job = root.after(1000, check_browser_life)
    except Exception:
        pass
    
    # Run Tkinter mainloop on main thread safely
    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.close()


if __name__ == "__main__":
    main()
