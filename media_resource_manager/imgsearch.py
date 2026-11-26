"""以图搜相册 / 找包含这张图的相册（V0.0.90，站点无关通用功能）。

用户诉求（大白话）：
  · 手上有一张库内的图（比如从别处存来的），想知道它在某个网站的哪个相册里；
  · 给一张图 + 一个网址，软件去那个站翻相册、抓图，用画面精确匹配（pHash）
    找出「包含这张图的相册」，返回相册名、封面、直达链接；
  · 没有相册结构的站（壁纸站那种一堆图按标签排的），就返回命中图片的详情页
    链接，不硬凑相册。

边界（用户拍板）：
  · 通用技术，站点无关——壁纸/素材/写真都能用，不绑任何具体网站；
  · 认图（pHash 精确匹配"同一张图"），不做人脸识别、不聚合特定真人。

实现复用现成件：Fetcher（带代理/Cookie/限速）、AdapterRunner（站点规则解析）、
dedup.hash.phash_image + simsearch.hamming64（哈希与比对）。全部有界，
后台作业跑，前端轮询进度。
"""
from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urljoin, urlparse

from .logutil import get_logger

LOG = get_logger("mrm.imgsearch")

# 有界：防止一个站几万相册跑几天
DEFAULT_MAX_ALBUMS = 200       # 最多翻多少个相册
DEFAULT_MAX_IMAGES = 3000      # 最多比对多少张图
DEFAULT_TIMEOUT = 900          # 整个作业最长 15 分钟
HAMING_THRESHOLD = 12          # pHash 汉明距离 ≤12 视为同一张图（0~64）

# 作业状态（模块级单例，跟 autovocab 一个套路）
_job_lock = threading.Lock()
_job: dict = {
    "running": False, "started_at": 0.0, "progress": 0, "total": 0,
    "stage": "", "result": None, "error": "", "stop": False,
    "seed": "", "url": "",
}


def _set(**kw):
    with _job_lock:
        _job.update(kw)


def get_job() -> dict:
    with _job_lock:
        return dict(_job)


def stop_job() -> bool:
    if not _job.get("running"):
        return False
    _set(stop=True, stage="正在停止…")
    return True


def _stopped() -> bool:
    with _job_lock:
        return bool(_job.get("stop"))


def _hash_str_to_int(h: str) -> Optional[int]:
    """phash_image 返回 64 位二进制串（'0101...'）→ int。兼容老式 16 位十六进制。"""
    if not h:
        return None
    try:
        s = str(h).strip()
        if len(s) == 64 and set(s) <= {"0", "1"}:
            return int(s, 2)
        return int(s, 16)
    except Exception:                                  # noqa: BLE001
        return None


def _seed_phash(seed_path: str) -> Optional[int]:
    """算种子图的 pHash → int。失败返回 None。"""
    try:
        from .dedup.hash import phash_image
        return _hash_str_to_int(phash_image(Path(seed_path)))
    except Exception as e:                             # noqa: BLE001
        LOG.warning("种子图算哈希失败: %s", e)
        return None


def _hamming(a: Optional[int], b: Optional[int]) -> int:
    if a is None or b is None:
        return 65
    return bin(a ^ b).count("1")


def _make_fetcher(cfg, proxy: Optional[str], cookie: Optional[str]):
    from .crawler.fetcher import Fetcher
    return Fetcher(cfg, proxy=proxy or None, cookie=cookie or None)


def _load_rule(adapter_name: str, cfg):
    """按适配器名加载规则文件；没有就用空规则（只走通用链接提取）。"""
    try:
        from .crawler.rules import load_adapter, ADAPTER_NAME_OK
        if not adapter_name or not ADAPTER_NAME_OK.match(str(adapter_name)):
            return None
        d = Path(cfg.rules_dir)
        p = d / f"{adapter_name}.yaml"
        if not p.exists():
            p = d / f"{adapter_name}.yml"
        return load_adapter(p) if p.exists() else None
    except Exception:                                  # noqa: BLE001
        return None


def _extract_album_links(html: str, base: str, rule) -> list[str]:
    """从页面提取相册/子页面链接（优先站点规则，退化到通用启发式）。"""
    out: list[str] = []
    try:
        from .crawler.adapter import AdapterRunner
        from .crawler.adapter import PageType
        runner = AdapterRunner(rule)
        child, _next = runner.extract_links(html, base, PageType.LIST)
        out.extend(child)
    except Exception:                                  # noqa: BLE001
        pass
    if out:
        return _dedup_urls(out, base)

    # 通用兜底：找 /albums/ /album/ /gallery/ /post/ /photo/ 这类链接
    import re
    pat = re.compile(
        r'href=["\']([^"\']*(?:/albums?/|/galleries/|/gallery/|/posts?/|/photos?/)[^"\']*)["\']',
        re.I)
    for m in pat.finditer(html):
        out.append(m.group(1))
    return _dedup_urls(out, base)


def _extract_image_urls(html: str, base: str, rule) -> list[str]:
    """从页面提取图片链接（优先站点规则）。"""
    out: list[str] = []
    try:
        from .crawler.adapter import AdapterRunner
        runner = AdapterRunner(rule)
        imgs, _pages = runner.extract_images(html, base)
        out.extend(imgs)
    except Exception:                                  # noqa: BLE001
        pass
    if out:
        return _dedup_urls(out, base)

    import re
    pat = re.compile(
        r'(?:src|data-src|data-original|href)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)(?:\?[^"\']*)?)["\']',
        re.I)
    for m in pat.finditer(html):
        out.append(m.group(1))
    return _dedup_urls(out, base)


def _dedup_urls(urls, base: str) -> list[str]:
    seen = set()
    out = []
    for u in urls:
        try:
            full = urljoin(base, str(u).strip())
        except Exception:                              # noqa: BLE001
            continue
        if urlparse(full).scheme not in ("http", "https"):
            continue
        if full not in seen:
            seen.add(full)
            out.append(full)
    return out


async def _hash_url_image(fetcher, url: str) -> tuple[Optional[int], bytes]:
    """下载一张图算 pHash。返回 (phash, 图片字节)。失败 (None, b'')。"""
    import tempfile
    tmp = None
    try:
        status, data = await fetcher.fetch_bytes(url)
        if status != 200 or not data or len(data) < 1024:
            return None, b""
        # phash_image 接受路径；写临时文件算完即删，不污染图库
        from .dedup.hash import phash_image, looks_like_image
        suffix = Path(urlparse(url).path).suffix.lower()
        if suffix not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"):
            suffix = ".jpg"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            f.write(data)
            tmp = Path(f.name)
        if not looks_like_image(tmp):
            return None, b""
        return _hash_str_to_int(phash_image(tmp)), data
    except Exception:                                  # noqa: BLE001
        return None, b""
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:                          # noqa: BLE001
                pass


def _run(seed_path: str, entry_url: str, adapter_name: str,
         proxy: Optional[str], cookie: Optional[str],
         max_albums: int, max_images: int,
         on_progress: Optional[Callable[[int, int, str], None]] = None):
    """同步作业主体（后台线程跑）。"""
    from .config import load_config, get_active_config
    cfg = load_config() or get_active_config()
    seed = _seed_phash(seed_path)
    if seed is None:
        _set(running=False, error="种子图无法解析（文件坏了或格式不支持）", stage="")
        return

    rule = _load_rule(adapter_name, cfg)
    fetcher = _make_fetcher(cfg, proxy, cookie)
    started = time.monotonic()
    hits: list[dict] = []
    checked = 0
    album_urls: list[str] = []
    host = urlparse(entry_url).netloc

    def _progress(cur, total, stage):
        _set(progress=cur, total=total, stage=stage)
        if on_progress:
            try:
                on_progress(cur, total, stage)
            except Exception:                          # noqa: BLE001
                pass

    async def _work():
        nonlocal checked
        # 1) 抓入口页
        _progress(0, 0, "正在打开入口网址…")
        try:
            html = await fetcher.fetch_text(entry_url)
        except Exception as e:                         # noqa: BLE001
            raise RuntimeError(f"打不开入口网址：{e}")
        if _stopped():
            return

        # 2) 找相册链接；没有就把入口页本身当"相册"
        album_urls.extend(_extract_album_links(html, entry_url, rule))
        album_urls[:] = [u for u in album_urls if host in urlparse(u).netloc][:max_albums]
        scope = "有相册结构" if album_urls else "无相册结构"
        LOG.info("以图搜相册入口=%s 模式=%s 相册数=%d", entry_url, scope, len(album_urls))
        pages = [(entry_url, "入口页")] if not album_urls else [
            (u, u.rstrip("/").split("/")[-1][:60] or "相册") for u in album_urls]
        _progress(0, len(pages), f"正在翻 {len(pages)} 个页面（{scope}）…")

        # 3) 逐页抓图比对
        for idx, (page_url, page_name) in enumerate(pages):
            if _stopped() or (time.monotonic() - started) > DEFAULT_TIMEOUT:
                break
            try:
                page_html = html if idx == 0 and not album_urls else \
                    await fetcher.fetch_text(page_url)
                imgs = _extract_image_urls(page_html, page_url, rule)
            except Exception:                          # noqa: BLE001
                imgs = []
            _progress(idx + 1, len(pages), f"正在比对第 {idx+1}/{len(pages)} 个页面…")
            for img_url in imgs:
                if checked >= max_images or _stopped():
                    break
                if (time.monotonic() - started) > DEFAULT_TIMEOUT:
                    break
                checked += 1
                h, _data = await _hash_url_image(fetcher, img_url)
                dist = _hamming(seed, h)
                if dist <= HAMING_THRESHOLD:
                    hits.append({
                        "album_name": page_name,
                        "album_url": page_url,
                        "image_url": img_url,
                        "detail_url": page_url,   # 无相册结构时就是图片所在页
                        "distance": dist,
                        "scope": scope,
                    })
                    LOG.info("以图搜相册命中: 页=%s 距离=%d 图=%s", page_name, dist, img_url[:100])

    try:
        asyncio.run(_work())
    except Exception as e:                             # noqa: BLE001
        _set(running=False, error=str(e), stage="")
        return

    # 按相册去重 + 按距离排序
    seen_albums = set()
    uniq = []
    for h in sorted(hits, key=lambda x: x["distance"]):
        key = h["album_url"]
        if key in seen_albums:
            continue
        seen_albums.add(key)
        uniq.append(h)

    if _stopped():
        _set(running=False, stage="已停止", error="",
             result={"albums": uniq, "checked": checked, "stopped": True})
        return
    _set(running=False, stage="完成", error="", progress=len(album_urls) or 1,
         total=len(album_urls) or 1,
         result={"albums": uniq, "checked": checked, "stopped": False,
                 "seed_path": seed_path, "entry_url": entry_url, "scope": uniq[0]["scope"] if uniq else ""})


def start(seed_path: str, entry_url: str, adapter_name: str = "",
          proxy: Optional[str] = None, cookie: Optional[str] = None,
          max_albums: int = DEFAULT_MAX_ALBUMS,
          max_images: int = DEFAULT_MAX_IMAGES) -> dict:
    """启动一次以图搜相册作业（后台线程）。"""
    global _job
    with _job_lock:
        if _job.get("running"):
            return {"ok": False, "error": "已有搜索在进行中"}
        _job = {"running": True, "started_at": time.time(), "progress": 0,
                "total": 0, "stage": "准备中…", "result": None, "error": "",
                "stop": False, "seed": seed_path, "url": entry_url}

    if not Path(seed_path).exists():
        _set(running=False, error="种子图文件不存在", stage="")
        return {"ok": False, "error": "种子图文件不存在"}

    t = threading.Thread(
        target=_run,
        args=(seed_path, entry_url, adapter_name, proxy, cookie,
              max_albums, max_images),
        name="mrm-imgsearch", daemon=True)
    t.start()
    return {"ok": True}
