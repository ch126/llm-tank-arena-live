# arena-app · LLM Tank Co-Creator Live Arena

> 本目录是 **`wang33550/llm-tank-arena-live`** 的多人实时共创竞技场核心应用，基于根目录原作者 `ch126` 的 `game.js` 引擎构建，遵循 [GPL-3.0](../LICENSE) 与 [第 7(b) 条署名条款](../ADDITIONAL_TERMS.md)。

## 目录架构

```text
arena-app/
├── server/
│   ├── index.js           # HTTP + WebSocket 服务器（支持 perMessageDeflate 与房间生命周期路由）
│   ├── room_manager.js    # 房间状态机、持久自适应 1↔2 Worker 滚动预推演池、introPack 与后台预拉取
│   ├── sim_engine.js      # 隔离物理引擎封装、自适应/房主选图、45s 骤死加时赛、危险度/擦弹/预死切片采样
│   ├── sim_worker.js      # Worker Thread 执行单元（运行 preflight 与 runGame）
│   ├── ai_sandbox.js      # Node vm 上下文隔离、静态安全扫描、DONT_CONTEXTIFY 加速、40 次超时熔断与继承
│   ├── scoring.js         # 积分规则计算（存活/击杀/排名/自杀）、跨轮累计总榜 Δ 与诊断报告生成
│   └── passcode_store.js  # 一次性建房口令存储与热更新校验
├── public/
│   ├── index.html         # 共创竞技场单页控制台、顶部 #xrayHudBar、备战与战绩弹窗
│   ├── styles.css         # 黑金赛博 HUD 样式体系
│   ├── arena_canvas.js    # 离屏静态迷宫缓存、60fps 插值、10 色高亮精灵、无遮挡 X-Ray 数据计算、加时赛红金渲染
│   ├── replay_exporter.js # 零服务器流量独立 .html 回放页打包器 & 1280×720 .mp4/.webm 浏览器端录屏器
│   └── app.js             # WebSocket 同步、introPack 秒开与 upgradePlayerPack 无感升级、WebAudio 音效与 UI 逻辑
├── docs/                  # 赛程规则、代码规范、引导手册、提示词模板及整理后的 Word 手册 (.docx)
├── offline/               # 单文件免联网离线练习与本地自检页面 (.html)
├── scripts/               # 离线包构建脚本、Word 手册生成脚本、一次性口令命令行管理工具
└── test/
    └── e2e_arena_test.js  # 8 套完整自动化测试（含真 AI 预检、加时赛、熔断、4 轮 HTTP+WS、离线包、导出器）
```

## 关键设计指标

- **沙盒超时分级**：代码加载 `500ms`、`init() ≤ 500ms`、热身前 5 帧 `≤ 150ms`、稳态 `≤ 50ms/帧`（15 次超时降频至 `25ms`）、120 帧真迷宫预检均帧 `≤ 8ms`，单局累计 40 次超时熔断（进入 45s 加时赛时继承累计超时次数）。
- **自适应预推演与零卡顿**：按 `os.cpus().length` 上限启用持久 1↔2 Worker 滚动预推演（落后低于 2 局时双核并发追赶，充足后回落单核为 HTTP/WS 留出余量）；`game_init` 携带前 5s `introPack` 瞬时起播并推送 `game_prefetched` 后台静默拉取下一局完整包。
- **结构化数据路由**：
  - `GET /api/rooms/:code/live-game?round=R&game=G`：返回预压缩 `packed_v1` 帧与事件包（支持 gzip）；
  - `GET /api/rooms/:code/report`：生成含全轮战绩与 `preDeathSlices` 的 Markdown 诊断报告。

## 本地运行与测试

```bash
npm install
npm start                # 默认监听 http://localhost:3100
node test/e2e_arena_test.js
```

生产环境 HTTPS / Nginx 反代 / Docker / 口令鉴权说明请参见 [DEPLOY.md](DEPLOY.md)。
