# -*- coding: utf-8 -*-
"""V0.0.80 护栏：UI 出词尽量中文、中文进 AI 走双语展开。

用户口径（2026-11-21 明确）：
  ① 所有软件 UI 上显示的词都尽量翻译成中文；
  ② 用户填写的中文传到 AI 里面都得是英文。

①的实现 = 显示层三层兜底：TAG_CN → 复合拆词 → EN2ZH 词典；
   BLIP 造词冒出的 256 个英文词全部补进了 EN2ZH（真库回归验证）。
②的实现 = expand_labels 双语展开（中文词自动并送英文候选给 CLIP），
   **不是**在 clip_promptize 里翻译——那会让中文原词与英文候选拼成
   同一句 prompt，按原词聚合时命中翻倍（词库扫描实测虚高）。
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_label_text_falls_back_to_en2zh():
    """显示层兜底：TAG_CN 没有的英文视觉词，查 EN2ZH 出中文。"""
    from media_resource_manager.i18n import label_text
    assert label_text("blonde") == "金发"
    assert label_text("couch") == "沙发"
    assert label_text("pantyhose") in ("连裤袜", "丝袜")
    # 查不到的仍原样（不瞎猜、不丢信息）
    assert label_text("zzz_not_a_word") == "zzz_not_a_word"


def test_all_preference_words_have_zh_display():
    """真库回归：口味库里每个英文词都必须有中文显示名。

    这张真库是 BLIP 造词 + 词库扫描 + 历史导入的真实词集，
    任何新造词进了库而显示词典没跟上，界面就会漏英文。
    """
    # 动态拼桌面路径，避免把开发机账号写死进开源树
    real = (Path.home() / "Desktop" / "Sweet采集AI版" / "data" / "mrm.db")
    if not real.exists():          # 测试机/CI 没有真库时跳过
        import pytest
        pytest.skip("无真库")
    from media_resource_manager.i18n import label_text
    db = sqlite3.connect(str(real))
    try:
        rows = [r[0] for r in db.execute("SELECT label FROM preferences")]
    finally:
        db.close()
    en = [w for w in rows if not any("\u4e00" <= c <= "\u9fff" for c in w)]
    bad = [w for w in en if label_text(w) == w]
    assert not bad, f"口味词无中文显示名: {bad[:10]}"


def test_clip_promptize_keeps_cjk_verbatim():
    """中文进 promptize 必须原样送。

    翻译发生在 expand_labels（中文 → 并送英文候选）。若这里再译一次，
    "白丝" 与 "white stockings" 会 promptize 成同一句 "a photo of
    white stockings"，scan_vocab 按原词聚合时同一概念命中翻倍。
    """
    from media_resource_manager.classify.clip_model import clip_promptize
    assert clip_promptize("白丝") == "白丝"
    assert clip_promptize("女人") == "女人"
    # 英文裸词照常套模板
    assert clip_promptize("blonde") == "a photo of blonde"


def test_expand_labels_sends_english_to_ai():
    """用户中文词展开后必须带英文候选（这就是"进 AI 是英文"）。"""
    from media_resource_manager.classify.labels_zh import expand_labels
    got = expand_labels(["白丝"])
    assert "white stockings" in got or "white pantyhose" in got, got
    # 英文词反向补中文（排除词/主题词两种语言都认）
    got2 = expand_labels(["blonde"])
    assert any("\u4e00" <= c <= "\u9fff" for c in "".join(got2)), got2


def test_endpoints_carry_display_names():
    """后端出词端点带中文显示名字段（原词仍是操作 key）。"""
    src = (ROOT / "media_resource_manager" / "webui.py").read_text(
        encoding="utf-8")
    assert '"want_zh"' in src and '"avoid_zh"' in src, "find_terms 缺显示名"
    assert '"text": self._zh_names' in src, "autovocab 候选词缺显示名"
    assert "novel_words_zh" in src, "对比看板全新词缺显示名"
    assert '"text": label_text(str(k))' in src, "learning items 缺显示名"


def test_frontend_uses_display_names():
    """前端模板优先渲染中文显示名。"""
    lv = (ROOT / "media_resource_manager" / "webapp" / "src" /
          "views" / "Learning.vue").read_text(encoding="utf-8")
    assert "terms.want_zh || terms.want" in lv, "目标词没走显示名"
    assert "x.text || x.word" in lv, "回避词表没走显示名"
    av = (ROOT / "media_resource_manager" / "webapp" / "src" /
          "components" / "AutoVocab.vue").read_text(encoding="utf-8")
    assert "w.text || w.word" in av, "候选词没走显示名"
