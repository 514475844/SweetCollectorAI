"""V0.0.92 护栏：去紫色已识别对勾 + 灯箱放大后能拖动、不误触下载。

用户 2026-11-24 报的两个问题：
  1. 图片卡片右上角的紫色「已识别」对勾要去掉（下方文字胶囊保留）；
  2. 灯箱滚轮放大后，鼠标变成拖动样式却拖不动，一拖就触发下载。
     根因：灯箱 img 没关浏览器原生拖图，原生 drag 抢走 pointer 事件，
     松手时 click 落到工具条「下载」按钮上。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRID = ROOT / "media_resource_manager/webapp/src/components/ImageGrid.vue"


def _grid() -> str:
    return GRID.read_text(encoding="utf-8")


def test_purple_ai_mark_removed():
    s = _grid()
    # 紫色圆点徽章的模板与样式都必须消失
    assert 'class="ai-mark"' not in s, "紫色已识别对勾还在（模板）"
    assert ".ai-mark {" not in s, "紫色已识别对勾还在（样式）"
    assert "rgba(109, 94, 252" not in s, "紫色徽章背景色残留"
    # 但文字胶囊「✦ 已识别 / ✧ 待识别」要保留 —— 去掉的是图标不是信息
    assert "ai-chip" in s and "已识别" in s, "连文字识别状态也误删了"


def test_lightbox_native_drag_disabled():
    """灯箱 img 必须关掉浏览器原生拖图，否则拖动会被原生 drag 抢走。"""
    s = _grid()
    # 取灯箱 img 模板段（含 draggable / dragstart 的那段）
    i = s.index('class="{ zoomed: lbZoom > 1 }"')
    seg = s[i:i + 500]
    assert 'draggable="false"' in seg, "灯箱 img 没关原生拖图"
    assert "@dragstart.prevent" in seg, "没拦住 dragstart（松手会误触下载）"
    # CSS 兜底
    assert "-webkit-user-drag: none" in s, "缺 CSS 原生拖图兜底"


def test_lightbox_drag_then_swallow_click():
    """拖动必须真的改 pan，且拖完那次 click 要被吞掉（防误触全屏/下载）。"""
    s = _grid()
    for token in (
        "function onDragStart(e)",
        "e.preventDefault()",          # 阻止原生 drag
        "lbDragged = true",            # 记录真拖动
        "lbPan.value = { x: drag.px + dx, y: drag.py + dy }",
        "function onLbClick()",
        "if (lbDragged) { lbDragged = false; return }",
    ):
        assert token in s, f"灯箱拖动链缺：{token}"
    # 模板里的 click 必须改走 onLbClick，不能还是旧的直接切全屏
    assert '@click.stop="onLbClick"' in s, "灯箱 img click 没走抑制逻辑"
    assert 'lbZoom <= 1 && (lbFs = !lbFs)' not in s, "旧的全屏切换写法残留"


def test_lightbox_cursor_is_grab():
    s = _grid()
    assert ".lb-stage img.zoomed { cursor: grab; }" in s, "放大后不是拖动光标"
    assert ".lb-stage img.zoomed:active { cursor: grabbing; }" in s, "拖动中没有 grabbing 光标"
