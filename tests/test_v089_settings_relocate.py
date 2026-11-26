"""V0.0.89 护栏：三个设置项挪位置。

用户拍板：
  · 创建桌面快捷方式 → 托盘右键（网页管不到 Windows 快捷方式）；
  · 保存时转 JPG → 网页设置（已存在）；
  · 监视文件夹自动建任务 → 网页设置（已存在）。

去 web 壳后不再有 exe 界面，这三项都必须能从网页/托盘够到。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_shortcut_in_tray_menu():
    tray = _read("media_resource_manager/gui/tray.py")
    assert "on_shortcut=None" in tray, "托盘菜单没接快捷方式回调参数"
    assert "创建/删除桌面快捷方式" in tray, "托盘右键没有快捷方式菜单项"
    a = tray.index("创建/删除桌面快捷方式")
    assert "on_shortcut" in tray[a - 120:a + 200], "菜单项没连到回调"


def test_shortcut_wired_in_shell():
    s = _read("media_resource_manager/gui/web_shell.py")
    assert "def _toggle_shortcut" in s, "没实现快捷方式切换动作"
    assert "on_shortcut=_toggle_shortcut" in s, "托盘没传快捷方式回调"
    # 复用现成 shortcut 模块，不重写
    a = s.index("def _toggle_shortcut")
    seg = s[a:a + 2500]
    assert "from .. import shortcut" in seg
    assert "create_desktop_launcher" in seg and "remove_desktop_launcher" in seg


def test_convert_to_jpg_in_web_settings():
    st = _read("media_resource_manager/webapp/src/views/Settings.vue")
    assert "k: 'convert_to_jpg'" in st, "转 JPG 开关不在网页设置里"
    assert "转成 JPG" in st


def test_watchfolder_in_web_settings():
    st = _read("media_resource_manager/webapp/src/views/Settings.vue")
    for k in ("watch_enabled", "watch_dir", "watch_interval_sec"):
        assert f"k: '{k}'" in st, f"监视文件夹设置 {k} 不在网页"
    w = _read("media_resource_manager/webui.py")
    assert '"watch_enabled"' in w, "后端不可写监视文件夹设置"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 89), VERSION
