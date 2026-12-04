"""V0.0.94 护栏（用户 2026-11-29 提的三条）：

1. 黑名单/白名单「曾用词」历史 —— 后端接口早有，网页必须真的接上入口；
2. AI 自动填白名单的级数不能写死三级，要按学到的词数自动判断；
3. 界面不许口语 —— 目录选择器按钮文案要书面。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "media_resource_manager" / "webapp" / "src"


# ── 1) 曾用词入口 ────────────────────────────────────────────────────────
def test_tasks_page_wires_word_history():
    """网页任务表单必须调 api.words() 并把曾用词按钮挂到各级词框上。"""
    src = (WEB / "views" / "Tasks.vue").read_text(encoding="utf-8")
    assert "api.words()" in src, "网页没调后端历史词接口"
    assert "loadWordHistory()" in src, "打开任务表单时没加载历史词"
    assert "historyFor(i)" in src, "白名单各级没接曾用词"
    assert "曾用词" in src and "全部填入" in src, "缺曾用词按钮文案"
    assert "fillBlackFromHistory" in src, "黑名单没接曾用词"


def test_history_uses_same_backend_pool():
    """必须用后端同一个池（api.words → /api/words/history），不许前端另存。"""
    api = (WEB / "api.js").read_text(encoding="utf-8")
    assert "words: () => req('/api/words/history')" in api
    webui = (ROOT / "media_resource_manager" / "webui.py").read_text(encoding="utf-8")
    assert 'path == "/api/words/history"' in webui
    assert "ai_label_history" in webui and "ai_excl_history" in webui


# ── 2) 自动判断级数 ───────────────────────────────────────────────────────
def test_auto_levels_are_not_hardcoded_three():
    """源码里不许再有写死三级的 cap 常量。"""
    src = (ROOT / "media_resource_manager" / "auto_vocab.py").read_text(encoding="utf-8")
    for old in ("AUTO_LV_L1_CAP", "AUTO_LV_L2_CAP", "AUTO_LV_L3_CAP",
                "AUTO_LV_L1_RATIO", "AUTO_LV_L2_RATIO"):
        assert old not in src, f"写死三级的常量 {old} 还在"
    assert "def auto_level_count" in src, "缺自动算级数的函数"
    assert "auto_level_caps(len(usable))" in src, "引擎没用动态每级容量"


def test_auto_level_count_scales():
    from media_resource_manager import auto_vocab as av
    assert av.auto_level_count(1) == 2
    assert av.auto_level_count(25) == 2
    assert av.auto_level_count(51) == 3
    assert av.auto_level_count(1000) == 20
    assert av.auto_level_count(100000) == 20


def test_apply_levels_uses_more_than_three_for_large_vocab(tmp_path):
    """大量词时真的写出超过 3 级，末级挂严格、一级不严格。"""
    from media_resource_manager.db import Database
    from media_resource_manager.models import TaskConfig
    from media_resource_manager.repo import save_task, get_task
    from media_resource_manager import auto_vocab as av
    from media_resource_manager import label_levels as lvl

    home = tmp_path / "home"
    home.mkdir()
    db = Database(home / "mrm.db")
    t = TaskConfig(id=None, name="big", adapter_name="",
                   ai_label_levels=[["入门票"]], ai_auto_learn=True)
    t.id = save_task(db, t)
    words = [{"word": f"词{i:03d}", "hits": 1000 - i, "samples": []}
             for i in range(200)]
    out = av.auto_apply_levels(db, {"words": words, "method": "vocab", "scanned": 500})
    assert out["tasks"] == 1 and out["added"] == 200, out
    lv = lvl.levels_of(get_task(db, t.id))
    st = lvl.stricts_of(get_task(db, t.id))
    assert len(lv) >= 6, f"200 词应自动分出至少 6 级，实际 {len(lv)}"
    assert st[0] is False, "一级永不严格"
    assert st[-1] is True, "末级挂严格"
    assert sum(bool(x) for x in st) == 1, "只该有末级一级严格，避免误杀"
    db.close()


# ── 3) 界面文案 ───────────────────────────────────────────────────────────
def test_folder_picker_copy_is_formal():
    src = (WEB / "components" / "FolderPicker.vue").read_text(encoding="utf-8")
    assert "就用这个文件夹" not in src, "口语按钮文案还在"
    assert "选用此目录" in src, "应换成书面语按钮文案"
