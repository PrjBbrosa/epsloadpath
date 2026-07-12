"""浏览器回归套件的公共夹具与门控。

设计目标：
- 绝不影响默认套件。默认执行 ``pytest tests/`` 时，本目录用例被统一标记
  ``browser`` 并跳过（不消耗 passed 计数），因此默认套件数量保持不变。
- 仅当传入 ``--run-browser`` 选项或设置环境变量 ``EPS_BROWSER_TESTS=1`` 时才真正运行。
- Playwright 未安装、Chrome 无法启动、或 8080 端口已被占用时，均优雅跳过而非报错。

服务生命周期由 session 级 ``server`` 夹具自管理：以子进程方式启动
``PYTHONPATH=src python -m epsloadpath.ui.app``，轮询就绪后交给用例，teardown 终止进程。

端口说明：应用入口 ``epsloadpath.ui.app`` 未暴露端口参数，NiceGUI 固定监听 8080。
因此本套件不改端口，而是在启动前检测 8080 是否空闲：若已被占用（例如本机正运行着
一份工作台实例），则跳过全部浏览器用例，避免误连到一个代码可能不一致的外部实例。
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

# tests/browser -> tests -> 仓库根目录
REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"

HOST = "127.0.0.1"
PORT = 8080
BASE_URL = f"http://{HOST}:{PORT}"

# 服务启动就绪的最长等待时间（秒）
READY_TIMEOUT_S = 45.0
# 单个页面首屏交互绑定完成的稳定等待（毫秒）
PAGE_SETTLE_MS = 1200


# --------------------------------------------------------------------------- #
# 门控：命令行开关 / 环境变量 / 收集期跳过
# --------------------------------------------------------------------------- #
def pytest_addoption(parser: pytest.Parser) -> None:
    """注册 ``--run-browser`` 开关。

    注意：当以 ``pytest tests/`` 方式从上级目录调用时，本子目录 conftest 属于
    "非初始 conftest"，命令行不会识别 ``--run-browser``；此时应改用
    ``pytest tests/browser --run-browser`` 或 ``EPS_BROWSER_TESTS=1`` 环境变量。
    """
    parser.addoption(
        "--run-browser",
        action="store_true",
        default=False,
        help="运行 tests/browser 下的 Playwright 浏览器回归（默认跳过）",
    )


def pytest_configure(config: pytest.Config) -> None:
    """兜底注册 marker（pyproject 已注册，此处避免独立调用子目录时告警）。"""
    config.addinivalue_line(
        "markers",
        "browser: Playwright 浏览器端到端回归；默认跳过，需 --run-browser 或 EPS_BROWSER_TESTS=1",
    )


def _browser_enabled(config: pytest.Config) -> bool:
    """是否启用浏览器回归：环境变量或命令行开关任一命中即启用。"""
    if os.environ.get("EPS_BROWSER_TESTS") == "1":
        return True
    try:
        return bool(config.getoption("--run-browser"))
    except (ValueError, KeyError):
        return False


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """未启用时，跳过所有带 ``browser`` 标记的用例；不触碰其它用例。"""
    if _browser_enabled(config):
        return
    skip_marker = pytest.mark.skip(
        reason="浏览器回归默认跳过：加 --run-browser 选项或设 EPS_BROWSER_TESTS=1 后运行"
    )
    for item in items:
        if item.get_closest_marker("browser") is not None:
            item.add_marker(skip_marker)


# --------------------------------------------------------------------------- #
# 端口与就绪探测
# --------------------------------------------------------------------------- #
def _port_in_use(host: str, port: int) -> bool:
    """检测 TCP 端口是否已被监听。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex((host, port)) == 0


def _http_ready(url: str) -> bool:
    """对首页发起一次 GET，能取到 HTTP 响应即视为就绪。"""
    try:
        with urllib.request.urlopen(url, timeout=2.0) as resp:
            return 200 <= resp.status < 500
    except (urllib.error.HTTPError,) as exc:
        # 服务已响应（即便是 4xx）也算就绪
        return 400 <= exc.code < 500
    except (urllib.error.URLError, ConnectionError, OSError):
        return False


# --------------------------------------------------------------------------- #
# session 级：应用子进程
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def server() -> str:
    """启动并托管工作台子进程，产出可访问的 base URL。"""
    if _port_in_use(HOST, PORT):
        pytest.skip(f"{HOST}:{PORT} 已被占用（可能有实例在运行），跳过浏览器回归以免误连外部实例")

    log_path = REPO_ROOT / ".browser-test-server.log"
    env = dict(os.environ)
    # 关键：清除 pytest 注入的环境变量。否则子进程里 NiceGUI 的 is_pytest() 会误判为
    # 测试模式，转而索取未设置的 NICEGUI_SCREEN_TEST_PORT 并崩溃。
    for key in list(env):
        if key.startswith("PYTEST_") or key == "NICEGUI_SCREEN_TEST_PORT":
            env.pop(key, None)
    # 复现任务约定的启动方式：PYTHONPATH=src python -m epsloadpath.ui.app
    # 缓存目录交由应用 _prepare_cache_env() 落到系统临时目录，不在仓库内留痕。
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")

    log_file = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "epsloadpath.ui.app"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )

    def _read_log_tail() -> str:
        try:
            log_file.flush()
            return log_path.read_text(encoding="utf-8")[-2000:]
        except OSError:
            return "（无法读取服务日志）"

    try:
        deadline = time.time() + READY_TIMEOUT_S
        while time.time() < deadline:
            if proc.poll() is not None:
                pytest.fail(f"应用子进程提前退出（code={proc.returncode}）。日志尾部：\n{_read_log_tail()}")
            if _http_ready(BASE_URL + "/"):
                break
            time.sleep(0.3)
        else:
            proc.terminate()
            pytest.fail(f"应用未在 {READY_TIMEOUT_S:.0f}s 内就绪。日志尾部：\n{_read_log_tail()}")

        yield BASE_URL
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        log_file.close()
        try:
            log_path.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# session 级：Playwright + Chrome
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def _browser():
    """启动 Chrome（channel=chrome）；不可用时优雅跳过。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("未安装 playwright，跳过浏览器回归")

    playwright = sync_playwright().start()
    try:
        browser = playwright.chromium.launch(channel="chrome")
    except Exception as exc:  # noqa: BLE001 - 环境缺 Chrome 时任何异常都应转跳过
        playwright.stop()
        pytest.skip(f"无法以 channel=chrome 启动浏览器：{exc}")

    try:
        yield browser
    finally:
        browser.close()
        playwright.stop()


# --------------------------------------------------------------------------- #
# function 级：每用例独立页面（状态隔离）
# --------------------------------------------------------------------------- #
@pytest.fixture
def page(server: str, _browser):
    """为每个用例创建全新的浏览器上下文与页面。

    ``@ui.page("/")`` 为每个连接独立持有 WorkbenchState，故一页一态、天然隔离；
    工况/对比/扫描等服务端会话级状态不会跨用例串扰。
    ``page.console_errors`` 收集本页所有 console error，供首页用例断言 0 error。
    """
    context = _browser.new_context(viewport={"width": 1680, "height": 1100})
    page = context.new_page()

    console_errors: list[str] = []
    page.console_errors = console_errors  # type: ignore[attr-defined]
    page.on(
        "console",
        lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None,
    )
    page.on("pageerror", lambda err: console_errors.append(f"[pageerror] {err}"))

    page.goto(server + "/", wait_until="networkidle")
    # 等首屏拓扑与键盘/视口绑定脚本执行完毕
    page.wait_for_selector("[data-block]", timeout=15000)
    page.wait_for_timeout(PAGE_SETTLE_MS)

    try:
        yield page
    finally:
        context.close()


# --------------------------------------------------------------------------- #
# 交互动作助手（多个用例复用）
# --------------------------------------------------------------------------- #
def _set_block_torque(page, block_id: str, value: float) -> None:
    """选中块，改写其 torque_input_Nm 输入并重算。

    先 Tab 失焦触发一次自动重算，再点击"重新计算"确保结果刷新；两处等待均避开
    P2-1 修复前的 blur/click 竞态窗口。
    """
    page.click(f'[data-block="{block_id}"]')
    page.wait_for_timeout(700)
    field = page.locator(".q-field", has_text="torque_input_Nm").locator("input").first
    field.click()
    field.press("Meta+a")
    field.type(str(value))
    field.press("Tab")
    page.wait_for_timeout(1300)
    page.click("text=重新计算")
    page.wait_for_timeout(1300)


def _open_dock(page, tab_text: str) -> None:
    """点击底部 dock 的某个标签（如 '工况 CASES'、'SWEEP 扫描'）。"""
    page.get_by_text(tab_text, exact=False).first.click()
    page.wait_for_timeout(600)


def _save_case(page, name: str) -> None:
    """在工况面板填名称并保存当前工况快照。"""
    page.locator(".q-field", has_text="工况名称").locator("input").first.fill(name)
    page.wait_for_timeout(200)
    page.click("text=保存当前工况")
    page.wait_for_timeout(800)


@pytest.fixture
def actions() -> SimpleNamespace:
    """把复用交互封装为命名空间，供用例调用。"""
    return SimpleNamespace(
        set_block_torque=_set_block_torque,
        open_dock=_open_dock,
        save_case=_save_case,
    )
