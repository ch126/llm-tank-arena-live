# 公网部署指南（支持 Docker / 云服务器 / Google Cloud Run）

> 本平台是有状态的 **WebSocket + Node `worker_threads` 实时竞技服务**，不能部署到纯静态托管（如 GitHub Pages / Vercel Serverless），推荐部署在 **云主机 Docker（阿里云 / 腾讯云 / AWS / GCP Compute Engine）** 或 **Google Cloud Run**。

---

## 一、推荐部署方式

### 方式 A · Linux 云服务器 Docker 一键启动（最稳，推荐）

在安装有 Docker 与 Docker Compose 的服务器上拉取仓库，进入 `arena-app/` 目录启动：

```bash
cd arena-app
ARENA_PASSCODE=你的建房口令 docker compose up -d --build
```

- 在云厂商防火墙 / 安全组放行 **`3100/TCP`**（或配合 Nginx / Caddy 反代绑定至 `443` 开启 HTTPS/WSS）。
- 默认将 `./data` 挂载为持久化卷，用于保存完赛战绩归档。

### 方式 B · 直接使用 Node.js 运行（Node 20+）

```bash
cd arena-app
npm install --production
PORT=3100 ARENA_PASSCODE=你的建房口令 npm start
```

### 方式 C · Google Cloud Run（单实例有状态容器）

- 必须固定单实例并放宽超时 **`--max-instances 1 --min-instances 1 --timeout 3600`**，因为房间状态保存在内存中：

```bash
gcloud builds submit --config - . <<'EOF'
steps:
  - name: gcr.io/cloud-builders/docker
    args: ['build', '-f', 'arena-app/Dockerfile', '-t', 'gcr.io/$PROJECT_ID/tank-arena:latest', '.']
images: ['gcr.io/$PROJECT_ID/tank-arena:latest']
EOF

gcloud run deploy tank-arena \
  --image gcr.io/$PROJECT_ID/tank-arena:latest \
  --region asia-east1 \
  --allow-unauthenticated \
  --port 8080 \
  --cpu 2 --memory 2Gi \
  --min-instances 1 --max-instances 1 \
  --timeout 3600 \
  --set-env-vars "ARENA_PASSCODE=你的建房口令"
```

---

## 二、常用安全与运维环境变量

| 变量名 | 默认值 | 用途 |
|---|---|---|
| `PORT` | `3100`（Docker 内为 `8080`） | 服务监听端口 |
| `ARENA_PASSCODE_FILE` | 空 | **推荐**：一次性口令库 JSON 路径，一码一房用完即焚 |
| `ARENA_PASSCODE` | 空（不校验） | 备选内存一次性口令（支持逗号分隔多枚，用后自动销毁） |

- 健康检查端点：`GET /healthz`（返回 `200 {"ok":true,...}`）。
- WebSocket 已内置 `25 秒` 服务端 `ping/pong` 心跳保活，适配 Cloud Run / Nginx / Cloudflare 等公网反向代理。
