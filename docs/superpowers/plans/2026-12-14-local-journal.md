# 拾光首个可用版本

沿用已批准的设计稿。一个进程配置一个共享空间，浏览器只连回环地址。App 只通过 Runtime 存取投稿和资产。以 SQLite 保存原始档案，用可重建的 memU 索引避免旧版 SQLite 兼容问题导致丢失。

1. 在 tests/test_runtime.py 写失败用例，验证同名文件、不同来源、幂等、断电重开、人工图注和原件下载。实现 couple/runtime.py 和 API。用 python -m pytest 验证。
2. 微信适配在 couple/weixin.py 中接 nanobot 渠道，先测拒绝陌生人、双人消息和失败回执。推理与 memU 放在可选适配器中。真实账号和模型测试与离线检查分开。
3. web/ 实现定稿中的三个入口、选片、修改、重排和预览。测试窄屏、图注切换和旧照补录。couple/album.py 用中文字体生成图文 PDF。检查页数、竖图和长文。
4. 一键本地运行，空数据目录启动。核对依赖锁定、资源和数据排除规则，检查样例与用户数据隔离。验收后记录限制。

契约：每条投稿含 id, date, author, note, caption, kind, event, version, url, original。GET /api 返回投稿数组；POST /api 使用 multipart file 可选，author, note, date, event, caption 均可选；PATCH /api/{id} 接受 version 和 caption 或 event；DELETE /api/{id}?version=N；POST /album 接受 title 与 ids 数组。非 GET 请求统一加 X-Ours: 1。
