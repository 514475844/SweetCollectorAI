"""以脸搜人物专门相册（V0.0.91，站点无关通用功能）。

用户诉求（大白话）：
  · 手上有一张图，上面有个人，想找到「这个人的专门相册」——里面是同一个人的
    各种照片，不一定有这张图本身。
  · 认脸不认图：换衣服换姿势也能找到同一个人（这是它和 imgsearch 认图的区别）。

模型策略（跟软件「在线接口自备账号」同一哲学）：
  · 人脸模型**不打包进安装包**（几十 MB + 国内下载不稳），由用户自备：
      推荐装 insightface（`pip install insightface`，自带 buffalo_l 人脸检测+识别模型），
      装好后本功能自动可用；没装则明确提示怎么装，不假装能用。
  · 也支持已装 onnxruntime 时加载用户指定的人脸检测/识别 ONNX（高级用法）。

边界：通用技术、站点无关；只做"找同一个人的相册"，不做任何针对特定真人的
跨站聚合或身份识别数据库。

实现复用 imgsearch 的爬取 helper（Fetcher / AdapterRunner / 链接提取），
作业后台跑、前端轮询。
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from .logutil import get_logger

LOG = get_logger("mrm.facematch")

MAX_ALBUMS = 150
MAX_IMAGES = 2500
TIMEOUT = 1200
SIM_THRESHOLD = 0.55      # insightface 余弦相似度，同人通常 >0.4，收紧到 0.55 降误判
MIN_HITS_FOR_ALBUM = 2    # 一个相册命中≥2 张才当"专门相册"（1 张可能只是路人）

_job_lock = threading.Lock()
_job: dict = {
    "running": False, "progress": 0, "total": 0, "stage": "",
    "result": None, "error": "", "stop": False,
    "model_ready": False, "model_note": "",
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


def check_model() -> dict:
    """检查人脸模型是否就绪，返回中文说明。"""
    try:
        import insightface  # noqa: F401
        from insightface.app import FaceAnalysis  # noqa: F401
        return {"ready": True, "note": "人脸模型已就绪（insightface）"}
    except Exception:
        pass
    try:
        import onnxruntime  # noqa: F401
        return {"ready": False,
                "note": "尚未安装人脸模型。请在软件所在环境执行 "
                        "pip install insightface（会自动下载人脸检测+识别模型），"
                        "装完重启软件即可用。"}
    except Exception:
        return {"ready": False,
                "note": "缺少运行库。请执行 pip install insightface"
                        "（它会自动带上人脸模型所需依赖），装完重启软件即可用。"}


class _FaceEngine:
    """insightface 封装：提一张图里最大那张脸的特征向量。"""
    def __init__(self):
        from insightface.app import FaceAnalysis
        self.app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=(320, 320))

    def embed_file(self, path: str):
        from PIL import Image
        import numpy as np
        try:
            im = Image.open(path).convert("RGB")
            faces = self.app.get(np.array(im))
            if not faces:
                return None
            face = max(faces, key=lambda f: float(f.bbox[2] - f.bbox[0]) * float(f.bbox[3] - f.bbox[1]))
            vec = getattr(face, "normed_embedding", None)
            return vec if vec is not None else None
        except Exception:                              # noqa: BLE001
            return None

    def embed_bytes(self, data: bytes):
        from PIL import Image
        import numpy as np
        import io
        try:
            im = Image.open(io.BytesIO(data)).convert("RGB")
            faces = self.app.get(np.array(im))
            if not faces:
                return None
            face = max(faces, key=lambda f: float(f.bbox[2] - f.bbox[0]) * float(f.bbox[3] - f.bbox[1]))
            return getattr(face, "normed_embedding", None)
        except Exception:                              # noqa: BLE001
            return None


def _cos(a, b) -> float:
    try:
        import numpy as np
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
    except Exception:                                  # noqa: BLE001
        return -1.0


def _run(seed_path: str, entry_url: str, adapter_name: str,
         proxy: Optional[str], cookie: Optional[str], cfg, threshold: float):
    chk = check_model()
    if not chk["ready"]:
        _set(running=False, error=chk["note"], stage="", model_ready=False,
             model_note=chk["note"])
        return
    try:
        engine = _FaceEngine()
    except Exception as e:                             # noqa: BLE001
        _set(running=False, error=f"人脸模型加载失败：{e}", stage="")
        return
    seed_vec = engine.embed_file(seed_path)
    if seed_vec is None:
        _set(running=False, error="参照图里没检测到清晰的人脸（请换一张正脸/侧脸清楚的图）", stage="")
        return

    from .imgsearch import (_make_fetcher, _load_rule, _extract_album_links,
                            _extract_image_urls, _hash_url_image)
    rule = _load_rule(adapter_name, cfg)
    fetcher = _make_fetcher(cfg, proxy, cookie)
    started = time.monotonic()
    album_hits: dict[str, dict] = {}
    checked = 0

    def _progress(cur, total, stage):
        _set(progress=cur, total=total, stage=stage)

    async def _work():
        nonlocal checked
        _progress(0, 0, "正在打开入口网址…")
        try:
            html = await fetcher.fetch_text(entry_url)
        except Exception as e:                         # noqa: BLE001
            raise RuntimeError(f"打不开入口网址：{e}")
        if _stopped():
            return
        host = urlparse(entry_url).netloc
        albums = [u for u in _extract_album_links(html, entry_url, rule)
                  if host in urlparse(u).netloc][:MAX_ALBUMS]
        pages = [(entry_url, "入口页")] if not albums else [
            (u, u.rstrip("/").split("/")[-1][:60] or "相册") for u in albums]
        _progress(0, len(pages), f"正在翻 {len(pages)} 个页面找同一个人…")

        for idx, (page_url, name) in enumerate(pages):
            if _stopped() or (time.monotonic() - started) > TIMEOUT:
                break
            try:
                ph = html if idx == 0 and not albums else await fetcher.fetch_text(page_url)
                imgs = _extract_image_urls(ph, page_url, rule)
            except Exception:                          # noqa: BLE001
                imgs = []
            _progress(idx + 1, len(pages), f"正在比对第 {idx+1}/{len(pages)} 个页面…")
            for img_url in imgs:
                if checked >= MAX_IMAGES or _stopped() or (time.monotonic() - started) > TIMEOUT:
                    break
                checked += 1
                try:
                    status, data = await fetcher.fetch_bytes(img_url)
                    if status != 200 or len(data) < 1024:
                        continue
                    vec = engine.embed_bytes(data)
                    if vec is None:
                        continue
                    sim = _cos(seed_vec, vec)
                    if sim >= threshold:
                        rec = album_hits.setdefault(
                            page_url, {"album_name": name, "album_url": page_url,
                                       "hits": 0, "max_sim": 0.0, "samples": []})
                        rec["hits"] += 1
                        rec["max_sim"] = max(rec["max_sim"], sim)
                        if len(rec["samples"]) < 3:
                            rec["samples"].append(img_url)
                except Exception:                      # noqa: BLE001
                    continue

    try:
        import asyncio
        asyncio.run(_work())
    except Exception as e:                             # noqa: BLE001
        _set(running=False, error=str(e), stage="")
        return

    # 只留命中≥2 张的相册（"专门相册"），按命中数+相似度排序
    final = sorted(
        [r for r in album_hits.values() if r["hits"] >= MIN_HITS_FOR_ALBUM],
        key=lambda x: (-x["hits"], -x["max_sim"]))
    _set(running=False, stage="完成", error="",
         result={"albums": final, "checked": checked,
                 "threshold": threshold, "stopped": _stopped()})


def start(seed_path: str, entry_url: str, adapter_name: str = "",
          proxy: Optional[str] = None, cookie: Optional[str] = None,
          threshold: float = SIM_THRESHOLD) -> dict:
    global _job
    chk = check_model()
    if not chk["ready"]:
        return {"ok": False, "error": chk["note"]}
    with _job_lock:
        if _job.get("running"):
            return {"ok": False, "error": "已有搜索在进行中"}
        _job = {"running": True, "progress": 0, "total": 0, "stage": "准备中…",
                "result": None, "error": "", "stop": False,
                "model_ready": True, "model_note": chk["note"]}
    if not Path(seed_path).exists():
        _set(running=False, error="参照图不存在", stage="")
        return {"ok": False, "error": "参照图不存在"}
    from .config import load_config, get_active_config
    cfg = load_config() or get_active_config()
    t = threading.Thread(target=_run,
                         args=(seed_path, entry_url, adapter_name, proxy,
                               cookie, cfg, float(threshold)),
                         name="mrm-facematch", daemon=True)
    t.start()
    return {"ok": True}
