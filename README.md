# flasktool — Flask 工具箱

8 个常用小工具，左侧输入、右侧输出，JSON 带树形查看器（仿 sojson）。

- JSON 格式化：树形展开/折叠，带 `N keys` / `N items` 计数、高亮、显示数据类型、显示数组角标
- 时间戳：时间戳 ↔ 日期（秒/毫秒）
- Base64：编码 / 解码
- Hash：MD5 / SHA1 / SHA256
- UUID：一次生成 1–50 个
- 密码生成：长度 4–64，可含符号
- URL 编解码
- 文本工具：字数统计、转大写、转小写、反转

## 两种用法

### 1. Flask 版（`app.py`）

```bash
pip install -r requirements.txt
python app.py
```

打开 http://127.0.0.1:8000 ，端口优先读 `PORT` / `SERVER_PORT`。

首次只加载默认的 JSON 工具（约 15KB），其余 7 个工具点到才按需加载，首屏空闲时批量预取 `/tool/all`，切换本地化。服务端用 waitress（支持 keep-alive），带 gzip 和缓存头。

### 2. 纯静态版（`index.html`）

单文件 25KB，8 个工具全部在浏览器本地算，不需要服务器。直接用浏览器打开，或放到 GitHub Pages / Cloudflare Pages 等静态托管上。

限制：SHA1 / SHA256 走 Web Crypto，需要 https 或 localhost 打开；`file://` 在 Chrome 下可用，个别浏览器不支持时只显示 MD5 并提示。

## 部署

曾部署在免费 Python 容器（Nodaroo，Pterodactyl 面板）：把 `app.py` + `requirements.txt` 传到 `/home/container/` 根目录，`PY_FILE=app.py`，`REQUIREMENTS_FILE=requirements.txt`，启动即可。免费容器可能被回收，长期使用建议用静态版或自己的服务器。
