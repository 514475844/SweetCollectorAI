# -*- coding: utf-8 -*-
"""V0.0.85：抓取范围三档（仅当前页/当前图集/整站）+ site_home 护栏。"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_resolve_grab_scope_defaults_and_values():
    from media_resource_manager.engine import resolve_grab_scope

    class T:
        def __init__(self, v):
            self.grab_scope = v

    assert resolve_grab_scope(T("page")) == "page"
    assert resolve_grab_scope(T("gallery")) == "gallery"
    assert resolve_grab_scope(T("site")) == "site"
    # 老任务/脏值一律回退 gallery
    assert resolve_grab_scope(T(None)) == "gallery"
    assert resolve_grab_scope(T("")) == "gallery"
    assert resolve_grab_scope(T("garbage")) == "gallery"
    assert resolve_grab_scope(object()) == "gallery"


def test_site_home_strips_path():
    from media_resource_manager.crawler.site_entries import site_home

    assert site_home("https://www.pictoa.com/albums/foo/123.html") == \
        "https://www.pictoa.com/"
    assert site_home("https://konachan.com/post/show/123?x=1") == \
        "https://konachan.com/"
    assert site_home("http://example.com:8080/a/b") == \
        "http://example.com:8080/"
    assert site_home("") is None
    assert site_home("not a url") is None


def test_engine_three_scope_routing():
    """引擎里三档路由的关键支路都在（防止被后续改动抹掉）。"""
    s = _read("media_resource_manager/engine.py")
    assert "grab_scope = resolve_grab_scope(task)" in s
    assert 'grab_scope == "site"' in s
    assert 'grab_scope == "page"' in s
    assert "eff_depth, eff_pages = 0, 1" in s       # 仅当前页：只一页不铺开
    assert "eff_depth = max(eff_depth, 3)" in s     # 整站：加深
    assert "supported_here = False" in s            # 仅当前页绕开 gallery-dl


def test_grab_scope_field_wiring():
    """字段贯穿 模型/db/repo/web。"""
    assert "grab_scope: str = \"gallery\"" in _read("media_resource_manager/models.py")
    assert "\"grab_scope\": \"TEXT DEFAULT 'gallery'\"" in _read("media_resource_manager/db.py")
    repo = _read("media_resource_manager/repo.py")
    assert repo.count("grab_scope") >= 5
    web = _read("media_resource_manager/webui.py")
    assert '"grab_scope": "grab_scope"' in web
    assert '"grab_scope": getattr(t, "grab_scope", "gallery")' in web


def test_web_form_three_options():
    vue = _read("media_resource_manager/webapp/src/views/Tasks.vue")
    assert 'v-model="form.grab_scope"' in vue
    for opt in ("仅当前页", "当前图集", "整站抓取"):
        assert opt in vue, f"前端缺选项 {opt}"
    # 旧的数字深度框已从可见区移除（adv 里也不该留）
    assert 'v-model.number="form.max_depth"' not in vue


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 85), VERSION
    assert f"V{VERSION}" in _read("build/pyinstaller.spec")
