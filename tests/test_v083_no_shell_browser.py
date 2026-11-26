"""V0.0.83 护栏：彻底去掉 web 壳 + 网页端退出按钮 + 启动最小化到托盘。

用户 2026-11-23 定稿：
  · 恢复网页端退出按钮，放到设置下方，醒目；
  · 这个版本彻底去掉 web 壳，启动软件直接弹系统默认浏览器；
  · 设置里勾了「启动后最小化到图标」就不弹网页，只留托盘。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ── 1) 去壳 + 弹浏览器 ────────────────────────────────────────────────
def test_shell_main_opens_system_browser_no_embedded_window():
    s = _read("media_resource_manager/gui/web_shell.py")
    main = s.split("def shell_main(", 1)[1]
    assert "webbrowser.open" in main, "启动没弹系统默认浏览器"
    assert "_open_embedded_window" not in main, "还在开 QtWebEngine 内置窗口"
    assert "_open_app_window" not in main, "还在开 --app 外部窗口"
    assert "_make_control_window" not in main, "还在弹控制小窗"
    # Qt 仍在（托盘/单实例/退出轮询用），但不再导入 WebEngine
    assert "QtWebEngineWidgets" not in main, "还在导入 web 壳内核"


def test_browser_kept_alive_and_quit_via_hook():
    main = _read("media_resource_manager/gui/web_shell.py").split("def shell_main(", 1)[1]
    # 无窗口也要保活事件循环
    assert "setQuitOnLastWindowClosed(False)" in main, "没关掉「最后窗口关闭即退出」"
    assert "keeper" in main, "没有保活 QWidget，进程会秒退"
    # 网页退出按钮走 quit_hook + QTimer 轮询（跨线程安全）
    assert "ctx[\"server\"].quit_hook = quit_evt.set" in main
    assert "_quit_poll.start(300)" in main


# ── 2) 启动最小化到托盘 ───────────────────────────────────────────────
def test_start_minimized_skips_browser_popup():
    main = _read("media_resource_manager/gui/web_shell.py").split("def shell_main(", 1)[1]
    assert "tray_start_minimized" in main, "没读「启动后最小化到托盘」设置"
    # 只有 start_hidden=False 才弹网页
    assert "if not start_hidden:\n        _open_page()" in main, \
        "最小化启动时仍会弹网页"
    # 托盘在静默启动下仍安装
    assert "_install_tray" in main and "show_label=\"打开网页界面\"" in main


def test_tray_show_label_customizable():
    tray = _read("media_resource_manager/gui/tray.py")
    assert "show_label=\"显示主窗口\"" in tray, "托盘默认文案变了（老行为回归）"
    a = tray.index("a_show = QAction(")
    assert "show_label" in tray[a:a + 60], "托盘菜单没用自定义文案"


def test_single_instance_wake_opens_browser():
    s = _read("media_resource_manager/gui/web_shell.py")
    a = s.index("def _attach_single_instance_wakeup")
    seg = s[a:s.index("def shell_main(", a)]
    assert "on_wake" in seg, "单实例唤醒没接回调（仍想叫内置窗口）"
    main = s.split("def shell_main(", 1)[1]
    assert "on_wake=_open_page" in main, "第二次双击程序没弹网页"


# ── 3) 网页端退出按钮 ─────────────────────────────────────────────────
def test_quit_button_in_settings_bottom():
    st = _read("media_resource_manager/webapp/src/views/Settings.vue")
    # 卡片在保存条之后（文件底部区域）
    savebar = st.index('class="savebar card"')
    quit_zone = st.index('class="card quit-zone"')
    assert quit_zone > savebar, "退出卡片不在保存条下方"
    assert "@click=\"askQuit\"" in st
    assert "确认退出" in st and "quitArmed" in st, "没有两步确认"
    assert ".quit-btn.armed" in st, "醒目样式（确认态）缺失"


def test_quit_button_removed_from_status_bar():
    app = _read("media_resource_manager/webapp/src/App.vue")
    assert "askQuit" not in app, "状态栏退出按钮没删干净"
    assert "isNativeShell" not in app, "状态栏还在判断 native shell"


def test_quit_api_hook_set_by_host():
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_app_quit")
    seg = w[a:a + 1200]
    assert "quit_hook" in seg, "退出接口没用 quit_hook"
    assert "V0.0.83" in seg, "退出接口注释没更新无壳语义"


# ── 4) 版本 ───────────────────────────────────────────────────────────
def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 83), VERSION
    assert f"V{VERSION}" in _read("build/pyinstaller.spec")
