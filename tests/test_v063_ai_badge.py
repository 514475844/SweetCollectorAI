# V0.0.63 护栏：图库「已识别」标识
#
# 最初是方案 A+D：A=右上角紫色 ✓ 徽章，D=文字行胶囊。
# 2026-11-24 用户要求去掉右上角紫色对勾徽章（V0.0.92），只保留文字胶囊。
# 所以这里：徽章部分改为「必须已移除」，文字胶囊与数据链路继续钉住。
#
# 数据链路：后端 /api/view 列表必须带 ai 字段（0=待识别 / 1=已识别），
# 前端卡片按 it.ai 渲染。任何一环断了卡片就全显示成「待识别」或全亮。
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_api_images_returns_ai_field():
    """列表 SQL 两条分支都要 SELECT ai_state，_img_item 要映射成 ai。"""
    src = _read("media_resource_manager/webui.py")
    # V0.0.70 起又多了「向上翻页」分支（before 反向 SQL），合法第三处。
    # 钉的是「每条列表分支都要带 ai_state」，不钉死具体条数。
    assert src.count("review_reason, ai_state FROM images") >= 2, \
        "图库列表 SQL 缺 ai_state（每条分支都要带上）"
    assert '"ai": int(' in src, "_img_item 没把 ai_state 映射成 ai 字段"


def test_card_has_badge_and_chip():
    """V0.0.92：紫色徽章已去掉，文字胶囊两态照旧。"""
    grid = _read("media_resource_manager/webapp/src/components/ImageGrid.vue")
    # 徽章必须已移除（用户要求）
    assert 'class="ai-mark"' not in grid, "右上角紫色对勾徽章又回来了"
    assert '.ai-mark {' not in grid, "徽章样式残留"
    # 文字行胶囊两种状态都显示（识别状态仍可见）
    assert "已识别" in grid and "待识别" in grid
    assert '.ai-chip.none' in grid, "待识别灰胶囊样式缺失"
