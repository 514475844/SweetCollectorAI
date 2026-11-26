"""V0.0.87 护栏：统一导出——多选框选内容，一次打包成 zip。

用户拍板：除「相册/训练素材集导出」外，所有导出（采集报告/图库索引/
任务配置/偏好/日志/统计）并成一个入口、一个按钮，用多选框选要导什么。
相册素材集需要选目录+预览勾选，单独保留。

实现：后端 POST /api/export/bundle {kinds:[...]} 复用现有生成函数打 zip；
前端 Export.vue 加「一键导出」卡片（多选框 + 单按钮）。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_bundle_endpoint_routed():
    w = _read("media_resource_manager/webui.py")
    assert 'path == "/api/export/bundle"' in w, "统一导出端点没接路由"
    assert "def _api_export_bundle" in w, "统一导出端点没实现"


def test_bundle_reuses_existing_generators():
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_export_bundle")
    seg = w[a:a + 6000]
    # 必须复用现成生成函数，不重写导出逻辑
    assert "report_bytes" in seg, "采集报告没复用生成函数"
    assert "gallery_index_bytes" in seg, "图库索引没复用生成函数"
    assert "build_export_data" in seg, "任务配置没复用生成函数"
    assert "prefs_payload" in seg, "偏好没复用生成函数"
    assert "audit_log_csv" in seg, "日志没复用生成函数"
    assert "zipfile.ZipFile" in seg, "没打包成 zip"


def test_bundle_whitelists_kinds():
    w = _read("media_resource_manager/webui.py")
    a = w.index("def _api_export_bundle")
    seg = w[a:a + 1500]
    assert 'allowed = {' in seg and '"report"' in seg, "导出类型没白名单（有注入风险）"


def test_frontend_unified_export_card():
    v = _read("media_resource_manager/webapp/src/views/Export.vue")
    assert "BUNDLE_ITEMS" in v, "前端没有导出项清单"
    assert "bundleChecked" in v and "toggleBundle" in v, "没有多选框逻辑"
    assert "downloadBundle" in v, "没有统一导出按钮的动作"
    assert "/api/export/bundle" in v, "前端没调统一导出端点"
    # 文案按项目硬性约定「界面用专业书面语」（test_r240 禁「一键」「点一下」），
    # 故标题用「合并导出」、说明用「打包为压缩文件下载」，语义不变。
    assert "合并导出" in v and "打包为压缩文件下载" in v, "界面文案缺失"
    # 六种导出类型都在
    for k in ("report", "index", "tasks", "prefs", "logs", "stats"):
        assert f"k: '{k}'" in v, f"导出项 {k} 缺失"


def test_album_export_kept_separate():
    """相册素材集导出单独保留，没被并进统一入口。"""
    v = _read("media_resource_manager/webapp/src/views/Export.vue")
    assert "exportTrainingKit" in v, "训练素材集导出被误删"
    assert "预览并导出训练素材集" in v, "训练素材集独立入口文案没了"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 87), VERSION
