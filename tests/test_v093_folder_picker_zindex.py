# -*- coding: utf-8 -*-
"""V0.0.93 护栏：目录选择器必须盖在「新建/编辑任务」对话框之上。

用户报「新建任务时保存目录点浏览没反应」。实测：弹窗确实开了（DOM 里有
盘符按钮），但被任务对话框压在下面 —— FolderPicker 遮罩 z-index:60，
Tasks 对话框遮罩 z-index:70。视觉上就像按钮点了没反应。

这条护栏把层级关系钉死，防止以后调样式又改回去。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "media_resource_manager" / "webapp" / "src"


def _zindex(rel: str, selector: str) -> int:
    # 只取 CSS 属性行，不能让注释里写的「z-index:70」字样抢先命中
    lines = [
        l for l in (SRC / rel).read_text(encoding="utf-8").splitlines()
        if re.search(r"z-index:\s*\d+", l) and not l.strip().startswith(("*", "//", "/*"))
    ]
    assert lines, f"{rel}: 找不到 z-index 声明"
    # 取第一个（该文件只有一个 `.mask`/`.fp-mask` 遮罩层声明）
    m = re.search(r"z-index:\s*(\d+)", lines[0])
    return int(m.group(1))


def test_folder_picker_above_task_dialog():
    fp = _zindex("components/FolderPicker.vue", "fp-mask")
    task = _zindex("views/Tasks.vue", "mask")
    assert fp > task, (
        f"目录选择器 z-index={fp} 必须高于任务对话框 z-index={task}；"
        "否则点「浏览」弹窗被压在下面，用户以为坏了"
    )


def test_folder_picker_above_common_dialogs():
    """所有会触发目录选择的入口，其对话框层级都不能盖过选择器。"""
    fp = _zindex("components/FolderPicker.vue", "fp-mask")
    for rel, sel in [
        ("components/Onboarding.vue", "mask"),
        ("components/ShortcutsDialog.vue", "mask"),
    ]:
        z = _zindex(rel, sel)
        assert fp > z, f"{rel} z-index={z} 会盖住目录选择器 z-index={fp}"
