"""V0.0.86 护栏：修 V0.0.83 去壳后「退出卡死」的 bug。

现象：网页点退出 → /api/app/quit 返回 ok、Web 服务停了、CPU 归零，
但 SweetWeb.exe 进程卡住不消失，只得上 Stop-Process -Force。

根因：V0.0.83 重写 shell_main 时，退出从 R185 的 force_quit()（有界收尾
+ os._exit 硬退，3s 必消失）退化成裸 app.quit()（软退，交回解释器
finalize）——只要还有后台线程活着，finalize 就不保证何时结束。

修法：_quit() 改走 lifecycle.force_quit()，把 ctx 映射成它认识的属性名。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _shell() -> str:
    return (ROOT / "media_resource_manager/gui/web_shell.py").read_text(encoding="utf-8")


def test_quit_uses_force_quit_not_bare_app_quit():
    s = _shell().split("def shell_main(", 1)[1]
    a = s.index("def _quit():")
    seg = s[a:s.index("def _poll_quit", a)]
    assert "force_quit" in seg, "退出没走 force_quit（会再次卡死）"
    assert "from .lifecycle import force_quit" in seg, "没从 lifecycle 导入唯一退出出口"
    # 必须把 ctx 映射成 force_quit 认识的属性名，否则收尾啥也没停
    assert "_web_server=ctx.get(\"server\")" in seg, "没把 Web 服务交给 force_quit"
    assert "_queue=ctx.get(\"queue\")" in seg, "没把队列交给 force_quit"
    assert "db=ctx.get(\"db\")" in seg, "没把数据库交给 force_quit"
    # force_quit 必须是主路径：它出现在 app.quit 兜底之前
    code = seg.split('"""', 2)[-1] if '"""' in seg else seg
    fq = code.find("force_quit(target)")
    aq = code.find("app.quit()")
    assert fq >= 0 and (aq < 0 or fq < aq), \
        "force_quit 要先于软退兜底调用，否则软退又成主路径"


def test_quit_hook_still_wired():
    """退出触发链不能因重构断掉：quit_hook → 轮询 → _quit。"""
    s = _shell().split("def shell_main(", 1)[1]
    assert 'ctx["server"].quit_hook = quit_evt.set' in s
    assert "_quit_poll.start(300)" in s
    assert "if quit_evt.is_set():\n            _quit()" in s


def test_force_quit_still_hard_exits():
    """force_quit 的真硬退语义不能被改坏（护栏 r71 白名单文件）。"""
    lc = (ROOT / "media_resource_manager/gui/lifecycle.py").read_text(encoding="utf-8")
    assert "fn = exit_fn or os._exit" in lc, "force_quit 不再硬退"
    assert "fn(0)" in lc, "force_quit 退出码不对"


def test_version_bumped():
    from media_resource_manager import VERSION
    parts = tuple(int(x) for x in VERSION.split("."))
    assert parts >= (0, 0, 86), VERSION
    assert f"V{VERSION}" in (ROOT / "build/pyinstaller.spec").read_text(encoding="utf-8")
