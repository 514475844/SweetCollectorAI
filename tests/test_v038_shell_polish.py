"""V0.0.38 留下的三件事（V0.0.39 仍成立）。

用户的原始口径：
  · 「我的启动窗口动画呢」→ 启动画面＋主窗口淡入；
  · 「我都已经选中设置了，为什么任务里面的『全部』还能显示是被选中的」；
  · 限速开关同一项存在两处（一处即时保存、一处要按保存本页）。

⚠ 同版里的「自绘标题栏 / 圆角 / Iconify 四键」已在 V0.0.39 被用户否掉，
判据搬到 test_v037（改回系统窗口）与 test_v039（状态栏完全退出）里。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "media_resource_manager"
WEB = SRC / "webapp" / "src"


def _read(rel: str) -> str:
    p = ROOT / rel
    assert p.is_file(), f"缺文件 {rel}"
    return p.read_text(encoding="utf-8")


def _web(rel: str) -> str:
    p = WEB / rel
    assert p.is_file(), f"缺文件 {rel}"
    return p.read_text(encoding="utf-8")


# ───────────────── ① 启动形态（V0.0.83：无壳直弹浏览器）─────────────────
def test_splash_and_fade_in():
    """V0.0.83 去掉内置窗口：shell_main 不再创建启动画面，直接弹系统浏览器。

    老的 _show_splash/_finish_splash 函数作为历史代码保留（不调用、不执行），
    这里只钉死「新启动路径已经不走启动画面/内置窗口」。
    """
    s = _read("media_resource_manager/gui/web_shell.py")
    main = s.split("def shell_main(", 1)[1]
    assert "_show_splash" not in main, "新启动路径还在用启动画面"
    assert "webbrowser.open" in main, "没有弹系统默认浏览器"
    assert "_open_embedded_window" not in main, "还在开内置窗口（应已去掉 web 壳）"
    assert "start_hidden" in main and "tray_start_minimized" in main, \
        "「启动后最小化到托盘」没接进新启动路径"


# ───────────────── ② 侧栏：「全部」只在任务页高亮 ─────────────────
def test_task_subnav_highlights_only_on_tasks_page():
    app = _web("App.vue")
    assert "onTasksPage" in app, "没有区分「是不是任务页」"
    assert "onTasksPage && taskView === v.k" in app, \
        "子项选中态还是只看 status，站在别的页面也会亮"
    assert "route.path === '/tasks'" in app


# ───────────────── ③ 限速开关只留一处 ─────────────────
def test_rate_plan_switch_defined_once():
    vue = _web("views/Settings.vue")
    assert "'rate_plan_enabled'" not in vue, \
        "「采集与保存」里还留着第二个开关（两处状态会打架）"
    assert "planToggleEnabled" in vue
    # 提醒条要能一键启用，而不是让用户自己去找那个勾
    assert "立即启用" in vue


def test_version_bumped():
    import re as _re
    from media_resource_manager import VERSION
    m = _re.fullmatch(r"0\.0\.(\d+)", VERSION)
    assert m and int(m.group(1)) >= 38, f"版本回退：{VERSION}"
    assert f"V{VERSION}" in _read("build/pyinstaller.spec"), \
        "打包注释版本与 __init__.py 不一致"
