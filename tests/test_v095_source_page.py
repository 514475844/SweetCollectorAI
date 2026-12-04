"""V0.0.95 护栏：右键「打开来源页」要打开相册/详情网页，不是 JPG 直链。

用户 2026-11-30 报坏：右键打开来源页打开的是 jpg 下载地址。根因是
source_url 存的就是图片直链。治本 = 另存 page_url（发现这张图的页面），
右键优先用它，老库没这列就回退 source_url。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "media_resource_manager"


def test_db_has_page_url_column_and_migration():
    db = (PKG / "db.py").read_text(encoding="utf-8")
    assert "page_url" in db
    # 建表 + 迁移两处都要有（只加一处老库升级后会缺列）
    assert '"page_url"' in db or "page_url      TEXT" in db
    assert '"page_url": "TEXT' in db, "迁移字典缺 page_url"


def test_model_repo_write_and_read_page_url():
    models = (PKG / "models.py").read_text(encoding="utf-8")
    assert "page_url: str = \"\"" in models, "ImageRecord 缺 page_url 字段"
    repo = (PKG / "repo.py").read_text(encoding="utf-8")
    assert "rec.page_url" in repo, "upsert 没写 page_url"
    assert 'r["page_url"]' in repo, "get_image 没读 page_url"


def test_engine_passes_discovery_page_to_records():
    src = (PKG / "engine.py").read_text(encoding="utf-8")
    assert src.count("page_url=page_url") >= 5, \
        "下载链路的 ImageRecord 构造没带来源页"


def test_web_api_returns_page_url():
    src = (PKG / "webui.py").read_text(encoding="utf-8")
    assert '"page_url"' in src, "_img_item 没输出 page_url"
    assert "source_url, page_url, width" in src, "图库列表 SQL 没查 page_url"


def test_frontend_prefers_page_url():
    vue = (PKG / "webapp" / "src" / "components" / "ImageGrid.vue").read_text(encoding="utf-8")
    assert "function sourcePageOf" in vue
    assert "it?.page_url || it?.source_url" in vue, "右键没优先来源页"
    assert ":href=\"sourcePageOf(lb)\"" in vue, "灯箱「来源页」没优先来源页"


def test_page_url_roundtrip(tmp_path):
    """真库读写：page_url 要能存进去、读回来，且不破坏 UNIQUE(task,source_url)。"""
    from media_resource_manager.db import Database
    from media_resource_manager.models import ImageRecord
    from media_resource_manager.repo import upsert_image, get_image

    home = tmp_path / "home"
    home.mkdir()
    db = Database(home / "mrm.db")
    rec = ImageRecord(id=None, source_url="https://img.example/a/1.jpg",
                      task_id=1, path="/tmp/a.jpg",
                      page_url="https://site.example/album/42")
    iid = upsert_image(db, rec)
    got = get_image(db, iid)
    assert got.page_url == "https://site.example/album/42"
    assert got.source_url == "https://img.example/a/1.jpg"
    # 空 page_url 的 upsert 不该抹掉已有的来源页
    upsert_image(db, ImageRecord(id=None, source_url=rec.source_url,
                                 task_id=1, path="/tmp/a.jpg"))
    assert get_image(db, iid).page_url == "https://site.example/album/42"
    db.close()
