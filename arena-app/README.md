# arena-app · LLM Tank Co-Creator Live Arena

> 本目录是 **`wang33550/llm-tank-arena-live`** 的多人实时共创竞技场核心应用，基于根目录原作者 `ch126` 的 `game.js` 引擎构建，遵循 [GPL-3.0](../LICENSE) 与 [第 7(b) 条署名条款](../ADDITIONAL_TERMS.md)。

## 目录架构

```text
arena-app/
├── server/
│   ├── index.js           # HTTP + WS 服务器（/practice 强缓存路由、index.html no-store、房间与天梯全接口）
│   ├── room_manager.js    # 房间状态机、2–32 人校验与过期房 GC、持久 1↔2 Worker 滚动预推演池与 introPack
│   ├── ladder_manager.js  # 1v1 阶梯天梯管理器（Fable v2 守门、向上攻擂、7×7 5 组换边 10 局、仅存最近一次 15fps 回放）
│   ├── sim_engine.js      # 隔离物理引擎封装、自适应/房主选图、45s 骤死加时赛、危险度/擦弹/预死切片采样
│   ├── sim_worker.js      # Worker Thread 执行单元（运行 preflight 与 runGame）
│   ├── ai_sandbox.js      # Node vm 上下文隔离、静态安全扫描、DONT_CONTEXTIFY 加速、40 次超时熔断与继承
│   ├── scoring.js         # 积分规则计算（存活/击杀/排名/自杀）、跨轮累计总榜 Δ 与诊断报告生成
│   └── passcode_store.js  # 一次性建房（TANK-*）与天梯（RANK-*）分域口令存储及热更新校验
├── public/
│   ├── index.html         # 首页双入口（多人混战赛/天梯赛）、天梯榜单/挑战弹窗、三分栏大厅、加载舞台与页脚署名
│   ├── styles.css         # 黑金赛博 HUD 样式体系与 ≤768px / ≤520px 手机端自适应排版
│   ├── arena_canvas.js    # 离屏静态迷宫缓存、60fps 插值、10 色高亮精灵、无遮挡 X-Ray 数据计算、加时赛红金渲染
│   ├── replay_exporter.js # 零服务器流量独立 .html 回放页打包器 & 1280×720 .mp4/.webm 浏览器端录屏器
│   └── app.js             # WS 同步、introPack 秒开、IndexedDB 天梯回放缓存、加载舞台与全端兼容 JS
├── docs/                  # 赛程规则、代码规范、引导手册、提示词模板及整理后的 Word 手册 (.docx)
├── offline/               # 单文件免联网离线练习与本地自检页面 (.html)
├── scripts/               # 离线包构建脚本、Word 手册生成脚本、分域口令命令行工具（passcode_ctl.js）
└── test/
    ├── e2e_arena_test.js    # 多人混战 8 套完整自动化测试（预检、加时赛、熔断、4 轮 HTTP+WS、离线包、导出器）
    └── ladder_smoke_test.js # 天梯全链路测试（口令分域防窜用、守门员关卡、排名反超、第 1 名自我更新）
```

## 关键设计指标

- **沙盒超时分级**：代码加载 `500ms`、`init() ≤ 500ms`、热身前 5 帧 `≤ 150ms`、稳态 `≤ 50ms/帧`（15 次超时降频至 `25ms`）、120 帧真迷宫预检均帧 `≤ 8ms`，单局累计 40 次超时熔断（进入 45s 加时赛时继承累计超时次数）。
- **自适应预推演与零卡顿**：按 `os.cpus().length` 上限启用持久 1↔2 Worker 滚动预推演（落后低于 2 局时双核并发追赶，充足后回落单核为 HTTP/WS 留出余量）；`game_init` 携带前 5s `introPack` 瞬时起播并推送 `game_prefetched` 后台静默拉取下一局完整包。
- **结构化与练习路由**：
  - `GET /practice` & `GET /practice/download`：提供单文件离线练习场在线访问（gzip + `ETag` 强缓存）与下载；
  - `GET /api/rooms/:code/live-game?round=R&game=G`：返回预压缩 `packed_v1` 帧与事件包（支持 gzip）；
  - `GET /api/rooms/:code/report`：生成含全轮战绩与 `preDeathSlices` 的 Markdown 诊断报告；
  - 支持环境变量 `ARENA_PASSCODE_HINT` 与 `ARENA_CONTACT_ID` 动态下发领口令引导，源码不硬编码个人联系方式。

## 本地运行与测试

```bash
npm install
npm start                # 默认监听 http://localhost:3100
node test/e2e_arena_test.js
```

生产环境 HTTPS / Nginx 反代 / Docker / 口令鉴权说明请参见 [DEPLOY.md](DEPLOY.md)。
