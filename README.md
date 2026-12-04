# Sweet 采集 AI 版

本地运行的**网页图片采集 + 本地 AI 筛选 + 人工审核**工具。数据、模型、偏好全部留在本机；采集下来的图进自己的图库，筛掉的可恢复，不静默删除。

当前版本：**V0.0.95**

两条采集路径自动选择：

1. **gallery-dl（主路径）**——成熟开源下载器，内置大量站点的相册发现、原图挑选、重试、限速、代理、归档；本软件只做编排。
2. **自研采集器（降级路径）**——gallery-dl 没有提取器的站点，走内置 BFS/DFS 递归发现 + 自定义适配器（CSS / XPath / 正则）+ 并发断点续传。抓取范围可选「仅当前页 / 当前图集 / 整站抓取」。

两条路径汇入同一条流水线：**下载 → 排除词 → 去重(SHA256 + pHash) → 本地 AI 打分 → 入库 / 待审核 / 隔离区**。

内置基础检查：采集前看 `robots.txt`，遇到 401 / 403 会暂停让你确认；不绕过登录、付费墙、DRM、验证码、地理限制；不预置任何站点规则。AI 打分、去重、审核全部本机完成，不上传图片或文字。

> 这是作者自己用的工具，以开源形式发布。**软件本体开源，适配器规则不开源。** 界面文案与模型能力描述面向各类硬件（核显、入门独显、4090 / 5090 等），速度和可选精度档因人而异。

---

## 快速开始

### Windows 桌面版（双击即用）

下载发布包，解压后双击 **`SweetWeb.exe`**：

- 自动打开**系统默认浏览器**访问操作界面（V0.0.83 起去掉了内置浏览器窗口，启动更快、更省内存）。
- 后台常驻**系统托盘**：右键可全部开始 / 全部停止 / 暂停 / 创建或删除桌面快捷方式 / 退出；双击托盘图标随时唤出网页。
- 设置里勾「启动后最小化到托盘」（或用 `--tray` 启动）→ 开机只留托盘、不弹网页；再双击程序即弹网页。
- 彻底退出：网页「设置」页最底部的红色卡片，两步确认；关掉浏览器窗口只是收起界面，程序仍在托盘。
- 便携文件夹版，无安装包。整个目录拷到别的电脑就能用，任务 / 图 / 模型 / 偏好跟目录走。

源码版可在项目根目录双击 `run.bat` 启动。

完整图文说明见 [`docs/Sweet采集AI版_软件介绍.md`](docs/Sweet采集AI版_软件介绍.md) 与 [`docs/index.html`](docs/index.html)。

---

## 能做什么

### 任务与采集

- 一个任务 = 网址 + 适配器 + 保存目录 + 筛选词。网址可多个，输入时自动猜适配器。
- **抓取范围**三档下拉：仅当前页 / 当前图集（默认）/ 整站抓取。
- 调度：自动运行、定时（每天 `HH:MM` 或一次性 `YYYY-MM-DD HH:MM`）、允许时段（如 `22-6`）、优先级（1–9，小值先跑）、并发、每张延迟、下载限速、图片尺寸/体积过滤。
- 任务队列状态持久化：排队 / 运行 / 暂停 / 完成 / 失败（带原因）；失败任务一键重试；同时运行任务数可调。
- 磁盘不足、失败率过高会自动暂停，避免空跑。

### 本地 AI 筛选

每张图下载后用本地 **CLIP（ONNX，不需要 torch，完全离线）** 对目标词打分：

- 模型已**随包捆绑**（约 154 MB），首次启动即可用，无需手动下载。
- 达到阈值 → 入库；拿不准（阈值附近）→ 待审核；低分 → 隔离区；**没有模型时不误杀，直接放行**。
- 阈值默认 `0.35`，可按任务「自动校准」。
- 推理设备可选 CPU / GPU，线程数可调；显卡跑不动会自动回退 CPU，适配不同机器。
- 除内置 CLIP 外，还支持自定义本地模型目录和 OpenAI 兼容的在线视觉 API。

### AI 自己看图造词（V0.0.71 起持续增强）

- 「让 AI 认识我的图库」：重新看一遍你已有的图，按画面说出词，按频率列出，你逐条勾「要 / 不要」；也可扫描整站并用 BLIP 看图说话模型或外部视觉接口造词。
- 扫描成果**随时可停、边扫边存**，中断或重启软件都不丢。
- 说出的词按出现频率**自动填进白名单分级**：约每 25 词加一级，至少 2 级、最多 20 级，只有末级挂严格；手工填过的词不覆盖，重复扫描不堆词。
- 只作用于**勾了「让 AI 学习」的任务**，没勾的任务一个词都不碰。
- 界面显示词尽量给中文；中文词送进模型时自动并送英文候选。
- 白名单 / 黑名单都带「曾用词」，单击填入、右键删历史。

### 以图搜相册 / 认脸搜相册

- **以图搜相册**（V0.0.90）：选一张图 + 填一个网站网址，软件去该站翻相册，用画面哈希找出「包含这张图的相册」，给相册名和直达链接；没有相册的站点直接给命中图片的网页链接。
- **认脸搜相册**（V0.0.91）：切到「认脸」模式，选一张有人的图，找同一个人的专门相册；换衣服换姿势也能找到。人脸模型由用户自备（安装 insightface 即可，不打包进安装包），未安装时界面给中文指引。

### 图库 / 审核 / 隔离区

- 图库：网格与列表两种视图，按任务 / 方向 / 分辨率 / 标签 / 站点 / 分数搜索，支持 `tag:词`、`site:域名`、`score>0.6`、`w>1000`、`-词` 等语法；收藏、批量处理、双击用系统看图器打开。
- 审核：逐张「喜欢 / 不喜欢 / 跳过」，键盘单手操作、撤销（Ctrl+Z）、随机抽检、智能抽样；决策实时写进本地偏好模型，越用越准。
- 隔离区：误判的图可还原回图库；删除默认先进隔离区，回收站可捞回。
- 去重：SHA256 精确 + pHash 感知（汉明 ≤ 6）；重复时保留分辨率 / 体积最大的一张，小的进隔离区，不直接删。

### 代理、导入导出与界面

- **代理池**：http / https / socks5；按失败次数 → 延迟 → 优先级自动挑选，失败自动切换；健康检查，连续失败 3 次停用；密码一律打码。任务可绑定指定代理，或留空自动挑。
- **一键导出**（V0.0.87）：采集报告、图库索引、任务配置、偏好、日志、统计勾选后打包成一个 zip；训练素材集单独保留。
- **黑名单总览**（V0.0.88）：手工填的、看图判退学到的、图库统计出来的统一到一个视图并标清来源；运行中改动立即生效。
- **四套皮肤**：原始 / 紫罗兰 / 现代 / 深色，即时切换并持久化；不再有单独的深色开关。
- **桌面与网页同一套界面**：设置里开启 Web 功能后可跨设备访问，手机 / 平板自适应，支持添加到主屏幕（PWA）；必须设 Web 密码才开，默认只监听本机。
- 托盘完成通知、崩溃取证日志。

---

## Docker 部署（无头服务端）

提供 x86_64 与 arm64 双架构镜像：

```bash
mkdir -p ./data ./library ./cache
sudo chown -R 1000:1000 ./data ./library ./cache
docker build -t mrm:arm64 .        # 在 ARM 机器本机构建
docker compose up -d
curl -s http://127.0.0.1:8080/healthz   # {"ok": true}
```

- 数据目录必须显式给 `MRM_HOME=/data`；容器内 Web 监听地址必须 `MRM_WEB_BIND=0.0.0.0`。
- CPU / GPU / NPU 资源限制：软件内有 `MRM_PARALLEL`、`MRM_CONCURRENCY`、`MRM_AI_THREADS` 控制并发与线程；Docker 层还可用 `cpus` / `memory` / `cpuset` 硬限制，GPU / NPU 需按设备映射单独配置。
- **发版时镜像要跟着源码重建**：Dockerfile 是拷贝源码树构建，不重建会停在旧版。
- 完整参数、卷说明、反代与常见问题见 [`docker/README.md`](docker/README.md)。

---

## 数据都存在哪

便携版运行时数据落在软件目录下的 `data\`：

| 内容 | 路径 |
|---|---|
| 主数据库 | `data\mrm.db` |
| 配置 / Cookie | `data\config.json` / `cookies.json` |
| 站点规则 | `data\rules\`（内置规则已编译进 exe，缺哪个自动补种） |
| 图库图片 | 任务里配的保存目录，默认 `data\library\` |
| 待审核 / 隔离区 | `data\review\<任务ID>\` / `data\quarantine\` |
| 本地 AI 模型 | `data\models\`（CLIP 随包捆绑，永不清） |
| 日志 / 崩溃取证 | `data\logs\` |

覆盖 exe 不会丢任务、规则、偏好和图库。

---

## 命令行

带参数运行 `SweetWeb.exe` 等价于源码版 `python -m media_resource_manager`：

```bash
SweetWeb.exe init
SweetWeb.exe add-task --name mysite --adapter mysite --entry https://example.com/gallery --out D:/pics
SweetWeb.exe list
SweetWeb.exe run 1
SweetWeb.exe dl https://example.com/gallery --out D:/pics
SweetWeb.exe check https://example.com/gallery
SweetWeb.exe proxy add --name office --scheme socks5 --host 127.0.0.1 --port 10808
SweetWeb.exe proxy list           # 密码自动打码
SweetWeb.exe proxy check
SweetWeb.exe queue --concurrency 2
SweetWeb.exe serve --interval 3600
SweetWeb.exe autostart install | status | remove
SweetWeb.exe export report --out report.json
SweetWeb.exe rules list
```

支持 `http / https / socks5` 代理（httpx 不支持 socks4，会明确拒绝）。

---

## 技术栈

Python 3.11+；PySide6（仅托盘与单实例）+ Vue 3 / Vite 网页界面；httpx（异步）、BeautifulSoup4、lxml、PyYAML；CLIP ONNX + onnxruntime（本地推理，不需 torch）、可选 insightface；Pillow、imagehash；SQLite；PyInstaller（one-folder 便携版）。

---

## 测试

```bash
"$PY" -m pytest -q                 # 全量回归，含各版本护栏
"$PY" tools/selfcheck.py           # 界面 / 流程自检
"$PY" tools/smoke.py               # 发现 → 下载 → 去重 → 落库
"$PY" tools/test_queue.py          # 队列优先级 / 并发
"$PY" tools/test_ai.py            # AI 打分 / 阈值路由
"$PY" tools/diag_gallery_issues.py # 图库体检（只读）
```

`tools/validate_adapters.py` 等联网脚本需要可用代理才能跑。

---

## 已知边界

- 便携文件夹版，无安装包。
- 抓取受站点结构、登录、限速影响；站点改版后需更新适配器。以图/认脸搜相册依赖目标站有相册结构，认脸需自备模型。
- 同一任务主题词不要填进排除词；网址请用完整 `https://` 开头。
- 软件按作者自用需求演进，不做面向公开分发的合规工程化（域名策略引擎、审计证据链、授权依据必填等）；既有的 robots 检查与 401 / 403 暂停保留现状。

## 许可

软件本体开源（见 `LICENSE`）；适配器规则文件不随开源发布。
