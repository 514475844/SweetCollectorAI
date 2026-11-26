"""V0.0.90 护栏：以图搜相册（认图 pHash 精确匹配，站点无关通用）。

用户拍板：
  · 给一张库内图 + 一个网址，找出包含这张图的相册；
  · 有相册结构的站返回相册+链接，没相册的站返回图片网页链接；
  · 通用功能（壁纸/素材都能用），不做人脸识别、不聚合特定真人。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_imgsearch_module_exists_and_reuses_parts():
    m = _read("media_resource_manager/imgsearch.py")
    assert "def start(" in m and "def stop_job" in m and "def get_job" in m
    # 复用现成件，不重写
    assert "from .dedup.hash import phash_image" in m, "pHash 没复用现成实现"
    assert "from .crawler.fetcher import Fetcher" in m, "抓取没复用现成 Fetcher"
    assert "AdapterRunner" in m, "没用站点适配器规则"
    # 有界（防跑飞）
    assert "DEFAULT_MAX_ALBUMS" in m and "DEFAULT_TIMEOUT" in m
    # 不做人脸识别
    assert "face_recognition" not in m and "insightface" not in m


def test_imgsearch_endpoints_routed():
    w = _read("media_resource_manager/webui.py")
    for ep in ("/api/imgsearch/start", "/api/imgsearch/job", "/api/imgsearch/stop"):
        assert f'path == "{ep}"' in w, f"端点 {ep} 没接路由"
    assert "def _api_imgsearch_start" in w and "def _api_imgsearch_job" in w


def test_seed_from_library_id():
    """种子图走库内 id 查路径，防止前端乱传任意路径（SSRF 面）。"""
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_imgsearch_start")
    seg = w[a:a + 1800]
    assert "seed_id" in seg and "get_image" in seg, "没按图片 id 查库内路径"


def test_frontend_component_and_entry():
    c = _read("media_resource_manager/webapp/src/components/ImgSearch.vue")
    # V0.0.91 起用 apiBase() 动态拼端点（双模式共用组件）
    assert "apiBase" in c and "/api/imgsearch" in c and "/api/facematch" in c
    assert "以图搜相册" in c
    assert "打开" in c and "图片页" in c and "相册" in c, "没有相册/图片页两种结果入口"
    g = _read("media_resource_manager/webapp/src/views/Gallery.vue")
    assert "ImgSearch" in g, "图库页没挂以图搜相册入口"


def test_hash_conversion_helpers():
    """哈希串转换：64 位二进制与 16 位十六进制都要对。"""
    import sys
    sys.path.insert(0, str(ROOT))
    from media_resource_manager import imgsearch
    assert imgsearch._hash_str_to_int("0" * 63 + "1") == 1
    assert imgsearch._hash_str_to_int("f" * 16) == (1 << 64) - 1
    assert imgsearch._hamming(0b1010, 0b1000) == 1
    assert imgsearch._hamming(None, 1) == 65


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 90), VERSION
