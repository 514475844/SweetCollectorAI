# Sweet 采集 AI 版 —— Linux 无头服务端 + Docker 部署

适用平台：**x86_64 与 arm64 双架构**（飞牛 FnOS / Debian / Ubuntu / ARM 盒子等）。

- **arm64**：已在飞牛 156 真机本地构建、启动、导入测试通过，可用。
- **x86_64**：镜像已备好，但本机无 Docker、无可用真机，尚未实测；有 x86 Linux 机器时按本文验证即可。

> 发版时镜像必须跟着源码重建：Dockerfile 是拷贝源码树构建，不重建会停在旧版本。

---

## 一、装 Docker

Debian / Ubuntu：

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-plugin
sudo systemctl enable --now docker
```

飞牛 FnOS 见下一节。

## 二、飞牛 FnOS 注意事项

- compose 子命令可能是 `docker compose`（v2）而不是 `docker-compose`（v1），两条命令本文都给出，用能跑通的那条。
- **存储路径**：FnOS 挂载点不一定是 `./data` 这种相对路径 ⇒ 把 compose 里的 `./data:/data` 改成自己存储池下的绝对路径（如 `/vol1/docker/mrm/data:/data`）。
- **权限**：容器以 UID 1000 运行。共享文件夹属主不是 1000 时会起不来，日志出现「数据目录不可写：/data」⇒ `sudo chown -R 1000:1000 ./data ./library ./cache`。
- GPU 段默认注释（不开）。

## 三、构建与启动

```bash
# 1) 准备目录并授权（漏了这步最容易卡住）
mkdir -p ./data ./library ./cache
sudo chown -R 1000:1000 ./data ./library ./cache

# 2) 构建（本机什么架构就出什么镜像）
docker build -t mrm:arm64 .       # ARM 机器（飞牛 / RK3399）本机直接构建
docker build -t mrm:x86_64 .      # x86_64 机器
# 跨架构（x86 出 arm64 镜像）需 buildx + QEMU：
#   docker buildx build --platform linux/arm64 -t mrm:arm64 --load .
# USE_GPU=1 仅 x86_64 有意义（CUDA）；arm64 保持 0，靠 CPU 打标。

# 3) 启动
docker compose up -d
# 或
docker compose up -d

# 4) 探活
curl -s http://127.0.0.1:8080/healthz    # {"ok": true}
```

compose 镜像 tag 跟随 `MRM_ARCH` 变量：x86 不设，ARM 上 `export MRM_ARCH=arm64`。

**关于 `/api/session`**：它在鉴权之后。compose 默认 `MRM_WEB_PASSWORD` 留空 = 私网免密（宿主机经网桥 172.17.x.x 访问，无凭证返回 200）；显式设了密码后，不带凭证的 `curl /api/session` 会返回 **401，这是预期行为**。带凭证验证：

```bash
curl -u admin:你的密码 http://127.0.0.1:8080/api/session
```

Basic Auth 用户名固定 `admin`，只有密码管事。Dockerfile 的 HEALTHCHECK 探 `/healthz` 而不是 `/api/session`。

不用 compose 直接 run：

```bash
docker run -d --name mrm --restart unless-stopped \
  -p 8080:8080 \
  -v $PWD/data:/data -v $PWD/library:/data/library -v $PWD/cache:/data/cache \
  -e MRM_HOME=/data -e MRM_WEB_BIND=0.0.0.0 -e MRM_WEB_PORT=8080 \
  -e MRM_WEB_USER=admin -e MRM_WEB_PASSWORD=你的密码 \
  -e MRM_WEB_LAN_OPEN=0 -e MRM_TRUST_PROXY=0 \
  mrm:x86_64
```

## 四、卷说明

| 卷 | 内容 |
|---|---|
| `./data:/data` | 数据库、config.json、任务、日志、模型、回收站 |
| `./library:/data/library` | 图库（采集下来的图） |
| `./cache:/data/cache` | 缓存（缩略图等，可清空，不影响数据） |

- 数据目录**必须**显式给 `MRM_HOME=/data`。不给的话程序写到 `/app/data`（容器可写层），删容器就没了。
- 缓存必须落 `/data/cache`：代码里缓存目录 = `MRM_HOME/cache`；旧写法 `./cache:/cache` 挂的是没人用的死路径。

### 从 NAS 已有目录导入图片

网页上的「从文件夹学习 / 导入」浏览的是**容器内部**目录，NAS 上的其他目录要先挂进容器：

```yaml
    volumes:
      - ./data:/data
      - ./library:/data/library
      - ./cache:/data/cache
      # 只读挂载要导入的目录（:ro 防止误删 NAS 原图）
      - /vol1/1000/photos:/mnt/photos:ro
```

重启容器后网页里点「浏览」就能看到 `/mnt/photos`。

**路径归属**：网页上所有路径（图库目录、任务保存目录、导入来源、磁盘剩余空间）指的都是**运行软件那台机器**——Docker 部署时就是容器 / NAS，不是浏览器所在电脑。目录选择器顶部会显示机器名并提示「并非当前浏览器所在电脑」，看到陌生机器名是正常的。

## 五、端口、网络与环境变量

- 默认端口 8080；宿主端口改 compose 里 `"8080:8080"` 的左边。
- 容器内监听地址默认 127.0.0.1 ⇒ **必须**设 `MRM_WEB_BIND=0.0.0.0`，否则宿主连不进来。
- 反向代理后面：默认**不信任** `X-Forwarded-For`（`MRM_TRUST_PROXY=0`）。只有确认代理会**覆盖**（不是追加）这两个头时才设 1，否则伪造头就能绕过免密判定。
- 局域网免密默认关（`MRM_WEB_LAN_OPEN=0`）；要手机免密直连再打开，并确认只在内网。

| 环境变量 | 作用 | 默认 / 备注 |
|---|---|---|
| `MRM_HOME` | 数据目录 | **必须显式给**（如 `/data`） |
| `MRM_WEB_BIND` | Web 监听地址 | 容器里必须 `0.0.0.0` |
| `MRM_WEB_PORT` | Web 端口 | `8080` |
| `MRM_WEB_USER` | （兼容）用户名 | 不参与鉴权，Basic Auth 用户名固定 `admin` |
| `MRM_WEB_PASSWORD` | 登录密码 | 留空 = 私网免密（公网仍拦）；公网 / 反代暴露务必显式设置 |
| `MRM_WEB_LAN_OPEN` | 局域网免密 | 默认 `0` |
| `MRM_WEB_IP_WHITELIST` | 额外放行 IP/CIDR | 逗号分隔 |
| `MRM_TRUST_PROXY` | 信任代理头 | 默认 `0` |
| `MRM_PARALLEL` | 同时运行任务数 | `3` |
| `MRM_AI_THREADS` | AI 打标线程数 | `0`=自动（封顶 4 且不超过核心一半）；小机器设 2 |
| `MRM_CONCURRENCY` | 抓取并发 | `4`；小机器设 2 |
| `MRM_WEB_ENABLED` | Web 服务总开关 | `1/0`；只改内存不落盘 |
| `MRM_AI` | 全局 AI 开关 | `1/0`；关了不加载模型、不打标 |
| `MRM_COMPLIANCE_LEVEL` | 检查基线 | `off/loose/standard/strict`（默认 `standard`）；非法值启动即报错 |
| `MRM_LOG_LEVEL` | 日志级别 | 默认 `INFO`；只对本进程有效 |
| `MRM_INTERVAL` | 巡检间隔（秒） | `3600`；只对本进程有效 |
| `MRM_DB_PASSWORD` | 数据库主密码 | 加密开启时必填，缺失则拒绝启动（退出码 2）；只走 env，不落盘 |

凭据位置：

- Web 密码：env `MRM_WEB_PASSWORD` 优先、不落盘；GUI 设过的值落在 `./data/config.json` 的 `web_password`。
- 数据库主密码：只在 env `MRM_DB_PASSWORD`，任何文件都不落盘。
- 加密导出文件（`.mrmx`）：口令导出时自设，文件里只有 salt + 密文，不含口令，丢了解不开、无后门。

「允许时段」是任务级字段，环境变量覆盖不了。

### CPU / GPU / NPU 资源限制

软件内可用 `MRM_PARALLEL`、`MRM_CONCURRENCY`、`MRM_AI_THREADS` 控制任务数、并发和 AI 线程。Docker 层可以进一步硬限制：

```yaml
    deploy:
      resources:
        limits:
          cpus: "2.0"
          memory: 4G
        reservations:
          devices:
            - driver: nvidia   # GPU 场景需宿主装 NVIDIA Container Toolkit
              count: 1
              capabilities: [gpu]
```

- 2GB 显存的卡不建议开 GPU（`USE_GPU=1`）；arm64 保持 `USE_GPU=0`，靠 CPU 打标。
- NPU 走对应设备映射（如 `/dev/dri` 或厂商设备节点），按宿主实际情况配置；软件侧把 `MRM_AI_THREADS` 调低即可。

## 六、备份与升级

- 备份：停容器 → 打包 `./data` 与 `./library`（图库通常最大）→ 启容器。
- 「每天首次启动自动备份数据库、默认保留 7 份」是桌面 GUI 专属机制，容器 / 无头入口没有，请按上面手动备份。
- 升级：`docker compose build && docker compose up -d`（卷不变 ⇒ 数据不动）。升级前先备份 `./data`；跨版本回退需要旧镜像。
- 发版后务必重建镜像，否则镜像里的源码会停在旧版。

## 七、常见问题

- **端口被占用**：改宿主端口，或 `lsof -i:8080` 找出占用者。
- **卷权限**：日志出现「数据目录不可写」⇒ `sudo chown -R 1000:1000 ./data ./library ./cache`。
- **忘了 Web 密码**：改 compose 里的 `MRM_WEB_PASSWORD` 重启即可（env 优先级高于 config.json，且不落盘）。留空重启 = 私网免密直进，进去后在设置里改回来。
- **容器反复重启**：这是设计行为——Web 起不来时无头入口以退出码 3 退出，`restart: unless-stopped` 随即重启。`docker logs mrm` 里有中文原因（常见：端口被占、数据目录不可写、前端资产缺失）。
- **确认 gallery-dl 版本**：`docker exec mrm gallery-dl --version`。
- **日志在哪**：`docker logs mrm`（stdout/stderr）；文件日志在 `./data/logs/mrm.log`。
- **Web 打不开 / 404**：多半前端资产没进镜像 ⇒ `docker exec mrm ls /app/media_resource_manager/web/index.html`（Dockerfile 有构建期断言，正常不会出现）。
- **反代之后界面不自动刷新**：网页实时推送走 `/api/events`（SSE 长连接），反向代理默认会缓冲响应，现象是「界面要手动刷新才动，但接口都正常」。nginx 需要：

  ```
  proxy_http_version 1.1;
  proxy_buffering off;          # 关键：不关它 SSE 一帧都收不到
  proxy_cache off;
  proxy_read_timeout 3600s;
  chunked_transfer_encoding on;
  ```

  服务端已带 `X-Accel-Buffering: no`（nginx 认），Apache / Caddy / Traefik 要按各自写法显式关缓冲。同时挂着的事件流上限 8 条，超了服务端回 503，前端自动退回定时轮询（不是故障）。
