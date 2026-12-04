"""V0.0.82 护栏：AI 造词只填「用户勾选了让 AI 学习」的任务。

用户 2026-11-23 定稿：
  · 填到哪条任务由用户在任务表单里手动勾选（task.ai_auto_learn）；
  · 没勾的任务一个词都不碰（默认全 False，老库零影响）；
  · 勾了的任务一级为空时，AI 高频词自动当入门票（一级永不严格）；
  · 开关要能存库、读回、经 Web 表单读写、详情接口吐回。
"""
from __future__ import annotations

import pytest


@pytest.fixture()
def db(tmp_path):
    from media_resource_manager.db import Database
    home = tmp_path / "home"
    home.mkdir()
    d = Database(home / "mrm.db")
    yield d
    d.close()


def _task(db, name="t", *, auto_learn, levels=None):
    from media_resource_manager.models import TaskConfig
    from media_resource_manager.repo import save_task
    t = TaskConfig(id=None, name=name, adapter_name="",
                   ai_label_levels=levels if levels is not None else [["入门票"]],
                   ai_auto_learn=auto_learn)
    t.id = save_task(db, t)
    return t


def _result(words):
    return {"words": [{"word": w, "hits": h, "samples": []}
                      for w, h in words], "method": "vocab", "scanned": 100}


# ── 任务级开关：存库 / 读回 ─────────────────────────────────────────────
def test_field_roundtrip(db):
    from media_resource_manager.repo import get_task
    on = _task(db, "on", auto_learn=True)
    off = _task(db, "off", auto_learn=False)
    assert get_task(db, on.id).ai_auto_learn is True
    assert get_task(db, off.id).ai_auto_learn is False


def test_default_is_false(db):
    """新任务默认不勾 —— 用户没让学就不许动他的白名单。"""
    from media_resource_manager.models import TaskConfig
    from media_resource_manager.repo import save_task, get_task
    t = TaskConfig(id=None, name="default", adapter_name="")
    t.id = save_task(db, t)
    assert get_task(db, t.id).ai_auto_learn is False


# ── 核心：只填勾选的任务 ────────────────────────────────────────────────
def test_only_checked_task_gets_words(db):
    from media_resource_manager import auto_vocab as av
    from media_resource_manager.repo import get_task
    from media_resource_manager import label_levels as lvl
    checked = _task(db, "checked", auto_learn=True)
    unchecked = _task(db, "unchecked", auto_learn=False)

    out = av.auto_apply_levels(db, _result([("高频词", 100), ("低频词", 5)]))
    assert out["tasks"] == 1, out
    assert any("高频词" in lv for lv in lvl.levels_of(get_task(db, checked.id)))
    # 没勾的任务：白名单一个字都没变
    assert lvl.levels_of(get_task(db, unchecked.id)) == [["入门票"]]


def test_checked_empty_level1_becomes_entry_ticket(db):
    """勾选任务一级为空 → AI 高频词自动补一级入门票，且一级不挂严格。"""
    from media_resource_manager import auto_vocab as av
    from media_resource_manager.repo import get_task
    from media_resource_manager import label_levels as lvl
    t = _task(db, "empty-l1", auto_learn=True, levels=[[]])
    out = av.auto_apply_levels(db, _result([("高频词", 100), ("中频词", 30),
                                            ("低频词", 5)]))
    assert out["tasks"] == 1 and out["added"] == 3, out
    t2 = get_task(db, t.id)
    levels, stricts = lvl.levels_of(t2), lvl.stricts_of(t2)
    assert "高频词" in levels[0], "高频词应自动成一级入门票"
    assert stricts[0] is False, "一级永不严格（铁律）"
    # V0.0.94：3 个词自动判 2 级，末级（第 2 级）挂严格
    assert stricts[1] is True, "末级仍挂严格"


def test_task_id_scope_still_honored(db):
    """指定 task_id 时只处理那一个，且它也必须勾了开关。"""
    from media_resource_manager import auto_vocab as av
    a = _task(db, "a", auto_learn=True)
    b = _task(db, "b", auto_learn=True)
    out = av.auto_apply_levels(db, _result([("高频词", 100)]), task_id=a.id)
    assert out["tasks"] == 1
    # b 没被指定 → 不动
    from media_resource_manager.repo import get_task
    from media_resource_manager import label_levels as lvl
    assert lvl.levels_of(get_task(db, b.id)) == [["入门票"]]


# ── Web 表单 / 详情字段齐套 ─────────────────────────────────────────────
def test_web_form_and_detail_carry_switch():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    webui = (root / "media_resource_manager" / "webui.py").read_text(encoding="utf-8")
    assert '"ai_auto_learn": "ai_auto_learn"' in webui, "表单映射缺 ai_auto_learn"
    assert '"ai_auto_learn", "keyword_subdir")' in webui or \
        '"keyword_subdir", "ai_auto_learn")' in webui, "BOOL 字段缺 ai_auto_learn"
    vue = (root / "media_resource_manager" / "webapp" / "src" / "views" /
           "Tasks.vue").read_text(encoding="utf-8")
    assert "ai_auto_learn: false" in vue, "blank() 缺默认关"
    assert "!!row.ai_auto_learn" in vue, "openEdit 缺回填"
    assert 'v-model="form.ai_auto_learn"' in vue, "模板缺勾选框"


def test_repo_insert_and_update_both_write_switch(db):
    """INSERT 和 UPDATE 两条 SQL 都必须写这一列（只改一条=编辑后丢失）。"""
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "media_resource_manager" /
           "repo.py").read_text(encoding="utf-8")
    assert src.count("ai_auto_learn") >= 6, "repo 读写映射不完整"
