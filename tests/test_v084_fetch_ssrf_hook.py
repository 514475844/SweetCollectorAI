"""V0.0.84 护栏：修「全库任务集体 0 张图」的真凶。

根因：httpx 的 _send_handling_redirects 里是 `await hook(request)`，要求
event_hooks 里的函数必须 async；fetcher._build_client 里的 _ssrf_hook 是同步 def，
返回 None 被 await ⇒ TypeError: object NoneType can't be used in 'await'
expression。所有走 Fetcher 的页面抓取全崩 → 每个任务"图片=0"→ 集体失败。

另外：gallery-dl 快路径 0 张图时（CF 拦截等），回退到专用适配器规则重试。
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_ssrf_hook_is_async():
    """event_hooks 里的 hook 必须是 async def，否则 httpx await None 崩溃。"""
    src = _read("media_resource_manager/crawler/fetcher.py")
    tree = ast.parse(src)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.name == "_ssrf_hook":
            found.append(isinstance(node, ast.AsyncFunctionDef))
    assert found, "找不到 _ssrf_hook"
    assert all(found), "_ssrf_hook 必须是 async def（httpx 会 await 它）"


def test_ssrf_hook_wired_to_event_hooks():
    src = _read("media_resource_manager/crawler/fetcher.py")
    assert 'event_hooks={"request": [_ssrf_hook]}' in src, \
        "async 后的 hook 没接回 event_hooks"


def test_gallery_dl_zero_fallback_to_adapter():
    """快路径 0 张图时回退专用适配器，别让 CF 403 直接判任务失败。"""
    src = _read("media_resource_manager/engine.py")
    seg = src.split("if supported_here:", 1)[1].split("# R252", 1)[0]
    assert "gd_rep.downloaded == 0" in seg, "快路径 0 张图没触发回退"
    assert "rep.errors.clear()" in seg, "回退前没清掉 403 误导信息"
    assert "return gd_rep" in seg, "有图时要正常返回，不该误回退"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 84), VERSION
    assert f"V{VERSION}" in _read("build/pyinstaller.spec")
