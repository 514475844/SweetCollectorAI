"""V0.0.81 护栏：AI 造词按频率自动分级入任务白名单。

  · 高频→一级（宽松入场券）、中频→二级、低频→三级（挂严格）；
  · 只填「已有一级词」的任务（没入门票不许挂严格，r29 铁律）；
  · 用户手填词不覆盖、幂等不重复堆词；
  · 开关可关。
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


def _task(db, name="t", levels=None, auto_learn=None):
    """V0.0.82：默认把「让 AI 学习」勾上 —— 本文件测的是分级算法本身，
    任务级开关的过滤另见 test_v082_ai_auto_learn_task.py。"""
    from media_resource_manager.models import TaskConfig
    from media_resource_manager.repo import save_task
    if auto_learn is None:
        auto_learn = True
    t = TaskConfig(id=None, name=name, adapter_name="",
                   ai_label_levels=levels or [["入门票"]],
                   ai_auto_learn=auto_learn)
    t.id = save_task(db, t)
    return t


def _result(words):
    return {"words": [{"word": w, "hits": h, "samples": []}
                      for w, h in words], "method": "vocab", "scanned": 100}


# ── 频率→分级映射 ──────────────────────────────────────────────────────
def test_freq_to_level_mapping():
    from media_resource_manager.auto_vocab import _freq_to_level
    lv, strict = _freq_to_level(0, 100)
    assert (lv, strict) == (1, False), "排名最前(高频)应进一级且不挂严格"
    lv, strict = _freq_to_level(25, 100)
    assert (lv, strict) == (2, False), "中段应进二级不严格"
    lv, strict = _freq_to_level(80, 100)
    assert (lv, strict) == (3, True), "靠后(低频)应进三级并挂严格"


def test_auto_apply_levels_basic(db):
    from media_resource_manager import auto_vocab as av
    from media_resource_manager.repo import get_task
    from media_resource_manager import label_levels as lvl
    t = _task(db)
    res = _result([("高频词", 100), ("中频词", 30), ("低频词", 5)])
    out = av.auto_apply_levels(db, res)
    assert out["tasks"] == 1 and out["added"] == 3, out
    t2 = get_task(db, t.id)
    levels = lvl.levels_of(t2)
    stricts = lvl.stricts_of(t2)
    assert "高频词" in levels[0], "高频词应在一级"
    assert "中频词" in levels[1], "中频词应在二级"
    assert "低频词" in levels[2], "低频词应在三级"
    assert stricts[2] is True, "三级应挂严格"
    assert stricts[0] is False, "一级永远不严格"


def test_skips_unchecked_task(db):
    """V0.0.82：没勾「让 AI 学习」的任务一律不填（默认关）。"""
    from media_resource_manager import auto_vocab as av
    from media_resource_manager.models import TaskConfig
    from media_resource_manager.repo import save_task
    t = TaskConfig(id=None, name="unchecked", adapter_name="",
                   ai_label_levels=[["入门票"]], ai_auto_learn=False)
    t.id = save_task(db, t)
    out = av.auto_apply_levels(db, _result([("高频词", 100)]))
    assert out["tasks"] == 0, "没勾选的任务不该被填分级"


def test_idempotent_and_protects_user_words(db):
    from media_resource_manager import auto_vocab as av
    from media_resource_manager.repo import get_task, set_preference, PREF_ORIGIN_USER
    from media_resource_manager import label_levels as lvl
    # 用户手填词"用户词"也是高频，不该被机器动
    set_preference(db, 0, "用户词", 2.0, kind="pos", origin=PREF_ORIGIN_USER)
    t = _task(db, levels=[["入门票", "用户词"]])
    res = _result([("用户词", 100), ("机器词", 50)])
    out1 = av.auto_apply_levels(db, res)
    t1 = get_task(db, t.id)
    snap = lvl.levels_of(t1)
    assert "用户词" in snap[0], "用户词保持在原层"
    assert any("机器词" in lv for lv in snap), "机器词应被分级写入"
    assert out1["added"] == 1, "用户词不该被当新词加"
    # 重复调用不应堆词
    out2 = av.auto_apply_levels(db, res)
    assert out2["added"] == 0, "重复分级不该再加词"
    assert lvl.levels_of(get_task(db, t.id)) == snap, "重复调用不该改结构"


def test_switch_can_disable(db):
    from media_resource_manager import auto_vocab as av
    t = _task(db)
    av.set_auto_levels_enabled(db, False)
    assert av.auto_levels_enabled(db) is False
    out = av.auto_apply_levels(db, _result([("高频词", 100)]))
    assert out["enabled"] is False and out["added"] == 0
    av.set_auto_levels_enabled(db, True)
    assert av.auto_levels_enabled(db) is True


def test_callback_wired():
    from pathlib import Path
    s = Path(__file__).resolve().parents[1] / "media_resource_manager" / "webui.py"
    src = s.read_text(encoding="utf-8")
    assert "av.auto_apply_levels(self.db, res)" in src, "扫描回调未接自动分级"
    # GET 和 POST 两个分发区都要注册（只在 POST 区加过一次导致真机 404）
    assert src.count('path == "/api/autovocab/levels-enabled"') >= 2, \
        "分级开关端点必须同时注册在 GET 和 POST 分发区"


def test_default_mapping_documented():
    """默认映射：高频宽松、低频严格（用户认可的方向）。"""
    from media_resource_manager import auto_vocab as av
    assert 0 < av.AUTO_LV_L1_RATIO < av.AUTO_LV_L1_RATIO + av.AUTO_LV_L2_RATIO < 1
    assert av.AUTO_LV_L1_CAP <= av.AUTO_LV_L2_CAP <= av.AUTO_LV_L3_CAP
    assert av.AUTO_MIN_HITS >= 1
