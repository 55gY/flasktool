# Flask 工具箱

8 个常用小工具的单页 Web 应用：JSON 格式化（sojson 式可折叠树形查看器）、时间戳转换、Base64、Hash（MD5/SHA1/SHA256）、UUID、密码生成、URL 编解码、文本工具。

在线演示：https://b1x6hs6q-python-uppcoder.apps-4.websson.cloud/app/（Uppcoder Spark，公开访问；push 到 `main` 后自动部署）

## 特性

- 按需加载：首次只加载默认工具（JSON），其余 7 个点到才拉取并缓存；另有 `/tool/all` 批量预取
- 切换丝滑：waitress 服务（keep-alive + 多线程）+ gzip + 缓存头
- 全页无滚动条：内容只在框内滚动；无 `alert()`，全部用自隐藏 Toast
- 状态页 `/status`：版本、运行时长、工具列表（不含敏感信息）
- GitHub 自动部署 `/deploy`：push 到 `main` 后自动 `git pull`，有更新就重启

## 运行

```bash
pip install -r requirements.txt
python app.py
```

端口优先读 `PORT` / `SERVER_PORT`，否则 8000。

## 自动部署（GitHub webhook）

1. 设环境变量 `GITHUB_WEBHOOK_SECRET`（与 GitHub webhook 的 Secret 一致）
2. 仓库 Settings → Webhooks → Add webhook：
   - Payload URL：`https://<你的域名>/app/deploy`（Uppcoder 经 nginx `/app/` 反代；直连则为 `http://<host>:8000/deploy`）
   - Content type：`application/json`
   - Secret：与上面环境变量相同的值
   - Events：Just the push event
3. push 到 `main` 后，应用后台 `git pull --ff-only`，有更新就重启（重启命令默认 `supervisorctl restart framework`，可用 `DEPLOY_RESTART_CMD` 环境变量改）
4. 更新记录写在应用目录下的 `deploy.log`

注意：GitHub 必须能直接访问到 webhook 地址。Uppcoder 环境默认私有会被登录页拦截，须在 portal 里切成 Public 才收得到。

## 部署

- **Uppcoder**：空白 Python 栈，仓库指到本仓库，不绑数据库；容器内 pip 装依赖，`~/.config/supervisor.d/framework.conf` 加 `[program:framework]` 自启动，nginx `/app/` 反代 127.0.0.1:8000
- **Nodaroo**：把 `app.py` + `requirements.txt` 传到 `/home/container/`，`PY_FILE=app.py`，启动即可
- **纯静态版**：`index.html`，8 个工具全在浏览器本地算，不用服务器；SHA1/SHA256 走 Web Crypto，需要 https 或 localhost

## 版本

- v5.2：状态页 `/status` + GitHub webhook 自动部署 `/deploy`
- v5.1：按需加载 + 批量预取 + waitress + gzip + 缓存头
- v5：按需加载
- v3：JSON 树形查看器
- v2：AJAX 单页版
