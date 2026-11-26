"""V0.0.91 护栏：以脸搜人物专门相册（认脸，站点无关通用功能）。

用户拍板：给一张图找"这个人的专门相册"（里面是同一人的各种照片，不一定有这张图）。
与 V0.0.90 认图的区别：认脸不认图，换衣服换姿势也能找到同一个人。

模型策略：不打包人脸模型（体积/网络），由用户自备 insightface，
跟软件「在线接口自备账号」同一哲学。没装则给中文指引，不假装能用。

边界：通用技术、站点无关；不做身份识别数据库、不针对特定真人聚合。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_facematch_module():
    m = _read("media_resource_manager/facematch.py")
    assert "def start(" in m and "def stop_job" in m and "def get_job" in m
    assert "def check_model" in m, "没有模型就绪检查"
    # 复用 imgsearch 爬取件
    for fn in ("_make_fetcher", "_load_rule", "_extract_album_links", "_extract_image_urls"):
        assert fn in m, f"没复用爬取件 {fn}"
    # 人脸特征用 insightface（模型自备）
    assert "insightface" in m and "FaceAnalysis" in m
    assert "normed_embedding" in m, "没用人脸特征向量"
    # 专门相册判定：命中≥2 张
    assert "MIN_HITS_FOR_ALBUM" in m and "hits" in m
    # 有界
    assert "MAX_ALBUMS" in m and "TIMEOUT" in m
    # 边界：不做身份库
    for bad in ("identity_db", "face_database", "identify_person"):
        assert bad not in m


def test_check_model_graceful_when_missing():
    import sys
    sys.path.insert(0, str(ROOT))
    from media_resource_manager import facematch
    r = facematch.check_model()
    assert "ready" in r and "note" in r, "模型检查返回结构不对"
    assert isinstance(r["ready"], bool)
    assert r["note"], "无论模型在不在都要给中文说明"
    if not r["ready"]:
        assert "insightface" in r["note"], "没给安装指引"


def test_facematch_endpoints():
    w = _read("media_resource_manager/webui.py")
    for ep in ("/api/facematch/model", "/api/facematch/job",
               "/api/facematch/start", "/api/facematch/stop"):
        assert f'path == "{ep}"' in w, f"端点 {ep} 没接路由"
    assert "def _api_facematch_start" in w


def test_seed_by_library_id():
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_facematch_start")
    seg = w[a:a + 1600]
    assert "seed_id" in seg and "get_image" in seg


def test_frontend_face_mode():
    c = _read("media_resource_manager/webapp/src/components/ImgSearch.vue")
    assert "mode === 'face'" in c and "apiBase" in c, "没做认脸模式切换"
    assert "/api/facematch" in c, "没调认脸端点"
    assert "modelState" in c and "model-note" in c, "没显示模型状态指引"
    assert "同一人命中" in c, "认脸结果没显示命中张数"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 91), VERSION
