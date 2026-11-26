"""V0.0.88 护栏：回避词 = 黑名单，合并成统一视图（保留热更新）。

用户拍板：
  · 回避词清单就是黑名单，和主题词里的排除词是同一个东西；
  · 运行中改黑/白名单要立即生效（热更新，绝不能破坏）。

实现：底层采集判定早就统一（find_terms.global_terms 的 avoid 已合并全局
排除词+判退回避词+学到的负权词，engine._taste_version 热更新覆盖 feedback），
这里只补只读统一视图 /api/blacklist/all + 前端黑名单总览，零风险。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_blacklist_all_endpoint_routed():
    w = _read("media_resource_manager/webui.py")
    assert 'path == "/api/blacklist/all"' in w, "统一黑名单端点没接路由"
    assert "def _api_blacklist_all" in w, "统一黑名单端点没实现"


def test_blacklist_view_merges_all_sources():
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_blacklist_all")
    seg = w[a:a + 3000]
    assert "global_blacklist" in seg, "没汇总手工排除词"
    assert "fb.list_all" in seg or "feedback" in seg, "没汇总判退回避词"
    assert "_learned_words" in seg, "没汇总学到的负权词"
    assert '"source"' in seg, "没标注来源"


def test_blacklist_view_is_readonly():
    """统一视图只读，绝不写账本（写会破坏热更新与判退统计）。"""
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_blacklist_all")
    seg = w[a:a + 3000]
    for forbidden in ("fb.remove", "fb.clear", "fb.record_rejection", ".save("):
        assert forbidden not in seg, f"统一视图不该写账本：{forbidden}"


def test_hot_update_still_covers_feedback():
    """热更新指纹必须还包含 feedback 账本，否则运行中改黑名单失效。"""
    e = _read("media_resource_manager/engine.py")
    a = e.index("def _taste_version")
    seg = e[a:a + 1200]
    assert "feedback_avoid.v1" in seg, "热更新指纹丢了 feedback 账本"
    assert "preferences" in seg, "热更新指纹丢了口味库"


def test_frontend_blacklist_overview():
    v = _read("media_resource_manager/webapp/src/views/Learning.vue")
    assert "blacklistAll" in v, "前端没调统一黑名单端点"
    assert "黑名单总览" in v, "没有统一视图标题"
    assert "blAll" in v and "loadBlacklist" in v, "没有统一视图状态/加载"
    assert "onMounted(() => { load(); loadFb(); loadBlacklist()" in v, "进入页面没加载统一视图"
    # 删/清空后要刷新统一视图
    assert v.count("await loadBlacklist()") >= 2, "删词/清空后没刷新统一视图"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 88), VERSION
