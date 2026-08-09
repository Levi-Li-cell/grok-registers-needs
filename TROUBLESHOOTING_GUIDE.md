# Grok 注册机面板 · 踩坑实录与避雷指南

> 本文是我在 Windows 上从零部署 Grok 注册机面板、一路踩坑到最终跑通完整注册流程的真实记录。
> 前后一共遇到了 12 个坑，每一个都让人抓狂过。写出来分享给大家，希望后来人能少走点弯路。
>
> 如果你也在用 `grok-register-panel` + `cloudflare_temp_email` 这套组合，这篇文章应该能帮到你。

---

## 目录

1. [先交代下环境](#1-先交代下环境)
2. [踩坑总览（先看这张表）](#2-踩坑总览先看这张表)
3. [逐个填坑](#3-逐个填坑)
   - [坑 1：刚点启动就弹出一堆红字，程序直接闪退](#坑-1刚点启动就弹出一堆红字程序直接闪退)
   - [坑 2：浏览器打开监控面板，一直转圈打不开](#坑-2浏览器打开监控面板一直转圈打不开)
   - [坑 3：面板能看，但点启动/停止按钮没反应](#坑-3面板能看但点启动停止按钮没反应)
   - [坑 4：注册跑到"创建邮箱"这步就一直卡着，日志里出现 "Just a moment"](#坑-4注册跑到创建邮箱这步就一直卡着日志里出现-just-a-moment)
   - [坑 5：邮箱创建失败，日志显示 403 鉴权失败](#坑-5邮箱创建失败日志显示-403-鉴权失败)
   - [坑 6：邮箱创建失败，弹窗写着一串英文 "Failed to create address"](#坑-6邮箱创建失败弹窗写着一串英文-failed-to-create-address)
   - [坑 7：邮箱创建成功了，但等了三分钟日志说"未收到验证码"](#坑-7邮箱创建成功了但等了三分钟日志说未收到验证码)
   - [坑 8：邮箱创建成功了，但日志满屏红色报错写着一串 SSL 什么的](#坑-8邮箱创建成功了但日志满屏红色报错写着一串-ssl-什么的)
   - [坑 9：注册失败了想查日志，但日志里干干净净啥细节都没有](#坑-9注册失败了想查日志但日志里干干净净啥细节都没有)
   - [坑 10：注册跑着跑着突然黑框一闪，程序自己关了](#坑-10注册跑着跑着突然黑框一闪程序自己关了)
   - [坑 11：注册明明成功了，但最后弹出一行红字，CPA 没入库](#坑-11注册明明成功了但最后弹出一行红字cpa-没入库)
   - [坑 12：明明改了代码，重启了，但问题一模一样还在](#坑-12明明改了代码重启了但问题一模一样还在)
4. [最终配置长啥样](#4-最终配置长啥样)
5. [一键启动命令](#5-一键启动命令)

---

## 1. 先交代下环境

| 项目 | 说明 |
|------|------|
| 操作系统 | Windows（不需要 WSL，原生就能跑） |
| Python | 3.x，用 `.venv` 虚拟环境 |
| 浏览器引擎 | Camoufox（基于 Playwright 的隐身浏览器） |
| 邮箱服务 | Cloudflare Workers + D1 数据库（自建临时邮箱） |
| 注册目标 | x.ai（就是 Grok） |
| 代理 | 本地代理，比如 `http://127.0.0.1:8800` |

涉及两个项目：
- **注册机面板**：`grok-register-panel`（Python 写的，带 GUI 和 Web 监控）
- **邮箱服务**：`cloudflare_temp_email`（跑在 Cloudflare Workers 上，用 D1 存数据）

---

## 2. 踩坑总览（先看这张表）

遇到问题别慌，先对号入座：

| # | 你在屏幕上看到的现象 | 真正的原因 | 后果 | 要改哪里 |
|---|---------------------|-----------|------|---------|
| 1 | 黑框弹出一堆红字，程序闪退 | Windows 没有 `os.fchmod` | 程序直接崩 | secure_files.py 等 4 个文件 |
| 2 | 浏览器打开监控面板一直转圈 | monitor.py 不跟主程序一起启动 | 看不了 Web 面板 | 手动启动 |
| 3 | 面板能看但点按钮没反应，显示 401 | 没设 `MONITOR_TOKEN` | 没法远程控制 | 设环境变量 |
| 4 | 卡在创建邮箱，日志出现 "Just a moment" | Cloudflare 自己的 WAF 把请求拦了 | 建不了邮箱 | config.json 换地址 |
| 5 | 邮箱创建失败，日志写 403 鉴权失败 | `auth_mode` 配错了 | 建不了邮箱 | config.json 改回 none |
| 6 | 邮箱创建失败，弹窗英文 "Failed to create address" | D1 数据库一张表都没有 | 建不了邮箱 | 跑一次 schema.sql |
| 7 | 邮箱创建成功但三分钟后说"未收到验证码" | Email Routing 没配 Catch-all | 注册超时失败 | Cloudflare 后台配置 |
| 8 | 邮箱创建成功，但日志满屏红色写 SSL 报错 | 代理在中间搞了 SSL 拦截 | 查不了邮件 | 代码里关掉 SSL 验证 |
| 9 | 日志只有结论没有过程，啥细节都看不到 | info 级别把调试信息全过滤了 | 排查没头绪 | config.json 开 debug |
| 10 | 注册跑着跑着黑框一闪程序自己关了 | email 变量没提前初始化 | 注册中途崩 | 加一行初始化 |
| 11 | 注册成功了但最后弹出红字，CPA 没入库 | Windows 控制台不认 Emoji | CPA 入库失败 | cli_log 加异常捕获 |
| 12 | 改了代码重启了，问题一模一样还在 | 旧进程没杀干净 | 白改了 | 彻底杀进程再重启 |

---

## 3. 逐个填坑

### 坑 1：刚点启动就弹出一堆红字，程序直接闪退

**你在屏幕上看到的：**

双击启动程序，黑色命令行窗口一闪，里面全是红色的英文报错。窗口停留不到一秒就消失了，你连看都来不及看清写的什么。好不容易截到截图，看到里面有 `AttributeError` 和 `os.fchmod` 这几个词。

**怎么回事：**

`os.fchmod` 这个函数是 Unix/Linux 独有的，Windows 上压根不存在。但代码里好几处都用了它来设置文件权限，而且 `except` 只捕获了 `OSError`——Windows 上抛的是 `AttributeError`，接不住，直接崩。

这个坑藏在 **4 个文件、共 8 处**，漏一个都不行：
- `secure_files.py`（4 处）
- `webui/monitor.py`（2 处）
- `webui/recovery_ops.py`（1 处）
- `run_until_100.py`（1 处）

**怎么修：**

把所有 `except OSError:` 改成 `except (OSError, AttributeError):`：

```python
# 改之前
try:
    os.fchmod(fd, 0o600)
except OSError:
    pass

# 改之后
try:
    os.fchmod(fd, 0o600)
except (OSError, AttributeError):
    pass
```

**怎么找：**

```powershell
Get-ChildItem -Path . -Recurse -Filter *.py | Select-String -Pattern "os\.fchmod"
```

---

### 坑 2：浏览器打开监控面板，一直转圈打不开

**你在屏幕上看到的：**

主程序已经启动了，命令行窗口里在跑。你打开浏览器访问 `http://127.0.0.1:8787`，结果页面一直转圈，等了半天最后显示"无法访问此网站"或者"连接被拒绝"。

**怎么回事：**

Web 监控面板是 `webui/monitor.py` 提供的，它是一个独立的服务，**不会跟着主程序一起启动**。你得手动把它拉起来。

**怎么修：**

```powershell
cd e:\codingAI\grok-register\grok-register-panel
.venv\Scripts\python.exe webui\monitor.py
```

跑起来后就会监听 `127.0.0.1:8787`，浏览器就能访问了。

---

### 坑 3：面板能看，但点启动/停止按钮没反应

**你在屏幕上看到的：**

监控面板终于打开了，能看到注册数量、代理状态这些数据。但当你点击"启动"、"停止"这些操作按钮时，页面弹出一个提示框，上面写着 `401 Unauthorized` 或者直接没反应。数据看得到，就是操作不了。

**怎么回事：**

面板有读写权限控制。不设 `MONITOR_TOKEN` 的话，只读可以，但写操作（启停、控制）一律拒绝。

**怎么修：**

启动 monitor.py **之前**，先设好环境变量：

```powershell
$env:MONITOR_TOKEN="你想设的密码"
.venv\Scripts\python.exe webui\monitor.py
```

或者一行搞定（推荐，方便写成脚本）：

```powershell
$env:MONITOR_TOKEN="你的密码"; Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "webui\monitor.py" -WindowStyle Hidden
```

---

### 坑 4：注册跑到"创建邮箱"这步就一直卡着，日志里出现 "Just a moment"

**你在屏幕上看到的：**

点下"开始注册"后，命令行窗口开始滚动日志。跑到"正在创建临时邮箱"这步时突然不动了，卡了好一会儿。最后日志里冒出一行红色错误，里面写着 `403` 和 `Just a moment...`。邮箱没建出来，注册流程直接断了。

**怎么回事：**

这其实是个乌龙。`cloudflare_api_base` 配的是自定义域名（比如 `https://mail.adpap.cyou`），这个域名绑了 Cloudflare CDN/WAF。你的代理 IP 信誉不够好，WAF 直接把请求拦了，根本没到 Worker 那一层。返回的不是一个正常的 API 响应，而是 Cloudflare 那种"等几秒钟做个人机验证"的页面。

关键区别在这里：
- 自定义域名 `mail.adpap.cyou` → 过 CDN/WAF → 可能被拦
- Worker 原始地址 `xxx.workers.dev` → 直达 Worker → 不经过 WAF

**怎么修：**

把 `config.json` 里的 `cloudflare_api_base` 换成 Worker 的直连地址：

```json
"cloudflare_api_base": "https://cloudflare_temp_email.liwei12138123.workers.dev"
```

**怎么找 Worker 地址：**
- Cloudflare Dashboard → Workers & Pages → 你的 Worker → 看 `*.workers.dev` 地址
- 或者在 `wrangler.toml` 里看 `name` 字段

---

### 坑 5：邮箱创建失败，日志显示 403 鉴权失败

**你在屏幕上看到的：**

跟坑 4 一样卡在创建邮箱，但日志里写的不是 "Just a moment"，而是 `403` 和"鉴权失败"。换了好几个邮箱名字还是一样。你已经确认 Worker 地址是对的，但就是过不了。

**怎么回事：**

这里有个认知误区。`wrangler.toml` 里的 `JWT_SECRET` 是 JWT 的**签名密钥**，不是你可以直接拿来当 Bearer Token 用的。但很多人（包括我）一开始会以为这就是 API Key，然后配 `auth_mode=bearer`，结果 Worker 的 JWT 中间件验证不通过，返回 403。

实际上 Worker 的认证逻辑是这样的：
- `/api/new_address`：在 `ENABLE_USER_CREATE_EMAIL=true` 时，**允许匿名访问**，不需要任何认证
- 其他 `/api/*` 端点：用 `jwt({ secret: JWT_SECRET })` 中间件验证

**怎么修：**

对于创建邮箱这个场景，`auth_mode` 应该设为 `"none"`：

```json
"cloudflare_auth_mode": "none",
"cloudflare_api_key": "你的JWT_SECRET值"
```

> 小提示：`cloudflare_api_key` 填的是 `JWT_SECRET` 的值，但在 `auth_mode=none` 时不会发 Authorization 头。这把密钥是 Worker 端签名用的，不是你客户端的通行证。

---

### 坑 6：邮箱创建失败，弹窗写着一串英文 "Failed to create address"

**你在屏幕上看到的：**

注册跑起来后，命令行窗口里到了"创建邮箱"这步，突然弹出一段红色的英文错误，大意是 `Failed to create address: Failed to create address`。邮箱没建出来，注册卡住不动了。Worker 地址是对的，鉴权也过了，但就是建不了。

**怎么回事：**

Worker 代码没问题，但 D1 数据库是空的——一张表都没有。Worker 想往 `address` 表里插数据，表不存在，自然就失败了。

**怎么诊断：**

用 wrangler 看看数据库里有没有表：

```powershell
cd e:\codingAI\cloudflare_temp_email-main
npx wrangler d1 execute temp-email-db --command="SELECT name FROM sqlite_master WHERE type='table';" --remote
```

如果返回空结果，或者没有 `address` 表，那就是没初始化。

**怎么修：**

跑一次 `schema.sql`，一把搞定：

```powershell
cd e:\codingAI\cloudflare_temp_email-main
npx wrangler d1 execute temp-email-db --file=db/schema.sql --remote
```

跑完会建好 10 张表：`raw_mails`、`address`、`settings`、`users`、`user_roles` 等等。

---

### 坑 7：邮箱创建成功了，但等了三分钟日志说"未收到验证码"

**你在屏幕上看到的：**

命令行日志里显示邮箱创建成功了，地址类似 `tmpxxxxxx@adpap.cyou`。然后日志开始等待验证码邮件。你盯着屏幕等了整整三分钟，最后一行红色提示：`180 秒内未收到验证码邮件`。注册流程超时中断了。你很确定 xAI 应该发了验证码邮件，但程序就是说没收到。

**怎么回事：**

Cloudflare Email Routing 虽然开了，但没有配 Catch-all 规则。邮件到了 Cloudflare 的邮件服务器，但没人告诉它"把邮件交给 Worker 处理"，邮件就丢了。

**怎么诊断：**

1. 用自己的邮箱发一封测试邮件到 `test@你的域名`
2. 然后查数据库看有没有收到：

```powershell
npx wrangler d1 execute temp-email-db --command="SELECT * FROM raw_mails ORDER BY created_at DESC LIMIT 5;" --remote
```

3. 如果数据库里没有记录，那就是 Email Routing 没配好。

**怎么修：**

1. Cloudflare Dashboard → Email Service → Email Routing → 你的域名
2. 确认状态是 **Enabled**
3. 找到 **Catch-all address**，点编辑：
   - Action 选 **Send to a Worker**
   - Worker 选 `cloudflare_temp_email`
4. 保存

**验证：** 配好之后再发一封测试邮件，等 1-2 分钟查数据库，有记录就说明通了。

---

### 坑 8：邮箱创建成功了，但日志满屏红色报错写着一串 SSL 什么的

**你在屏幕上看到的：**

邮箱创建成功了，xAI 注册页面也填好了邮箱提交了。程序开始轮询查邮件，结果命令行窗口刷了一大屏红色报错，反复出现同一行：`SSL: CERTIFICATE_VERIFY_FAILED` 和 `Hostname mismatch`。日志一直在刷这个错误，三分钟后超时退出，验证码没查到。

**怎么回事：**

你的 Python 代码是走代理的（比如 `http://127.0.0.1:8800`），代理在做 SSL 中间人（MITM），把原始证书换成了自己的。Python 的 `requests` 库一看证书对不上，直接拒绝连接。

这个坑很隐蔽，因为你用浏览器访问同一个地址可能是正常的（浏览器可能跳过了代理，或者你手动信任了代理证书）。

**怎么修：**

在 HTTP 请求里关掉 SSL 验证。改 `grok_register_ttk.py` 三个地方：

**1. `_build_request_kwargs` 函数加一行：**

```python
def _build_request_kwargs(**kwargs):
    request_kwargs = dict(kwargs)
    proxies = request_kwargs.pop("proxies", None)
    if proxies is None:
        proxies = get_proxies()
    if proxies:
        request_kwargs["proxies"] = proxies
    request_kwargs.setdefault("timeout", 15)
    request_kwargs.setdefault("verify", False)  # ← 加这行
    return request_kwargs
```

**2. `http_get` 和 `http_post` 的直接请求路径也加上：**

所有调 `_std_requests.get` / `_std_requests.post` 的地方，前面加一行：

```python
rk.setdefault("verify", False)
```

**3. 文件开头加两行，关掉烦人的警告刷屏：**

```python
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
```

---

### 坑 9：注册失败了想查日志，但日志里干干净净啥细节都没有

**你在屏幕上看到的：**

注册失败后你打开日志文件想找原因，结果发现里面只有一行结论性的话，比如"180 秒内未收到验证码邮件"。中间过程到底查了几次邮件、查到几封、匹配了没有——这些细节一个字都没有。你想排查都不知道从哪下手。

**怎么回事：**

代码里有个日志过滤函数 `should_emit_log`，在 `info` 级别下会把所有 `[Debug]` 开头的消息吃掉。而邮箱查询的关键调试信息（比如"本轮邮件数量: X"、"拉取邮件列表失败: XXX"）恰好都是 `[Debug]` 开头的。

```python
def should_emit_log(message: str) -> bool:
    if get_log_level() == "debug":
        return True  # debug 全放行
    # info 级别下，[Debug] 开头的全过滤
    if text.lstrip().startswith("[Debug]") or " [Debug] " in text:
        return False
    return True
```

**怎么修：**

`config.json` 里把日志级别开到 `debug`：

```json
"log_level": "debug"
```

排查问题时用 `debug`，稳定运行后可以切回 `info` 减少日志量。

---

### 坑 10：注册跑着跑着突然黑框一闪，程序自己关了

**你在屏幕上看到的：**

注册流程跑得好好的，到了某一步时命令行窗口突然一闪就消失了——程序自己崩了。你赶紧翻日志，看到最后一行写着 `UnboundLocalError: cannot access local variable 'email'`。每次崩溃的点还不一定一样，有时候碰运气能跑过。

**怎么回事：**

在 `fill_email_and_submit()` 函数里，`email` 变量是在 `while` 循环里赋值的。但如果循环还没执行到赋值那行就抛异常了，`except` 块里想用 `email or ""` 就会触发未定义变量错误。

**怎么修：**

在 `while` 循环前先把 `email` 初始化为 `None`：

```python
email = None  # 先占个位，防止异常时变量不存在
while i < n and not controller.should_stop() and not worker_stop:
    ...
```

---

### 坑 11：注册明明成功了，但最后弹出一行红字，CPA 没入库

**你在屏幕上看到的：**

日志显示邮箱创建成功、验证码收到了、验证码填了、Turnstile 过了、SSO 获取到了、注册成功了。你正准备庆祝，结果最后一行冒出一段红色报错，里面写着 `gbk` 和 `can't encode character`。看不懂，但 CPA 文件没有写入，入库失败了。

**怎么回事：**

`\u2705` 就是 ✅ 这个 emoji。Windows 控制台默认用 GBK 编码，编不了 emoji 字符，`print()` 直接抛异常。

**影响：** 注册本身是成功的（SSO 已保存），但 CPA 入库失败了，需要手动处理 SSO 文件。

**怎么修：**

在 `cli_log` 函数里捕获 `UnicodeEncodeError`，打不出来就降级成 ASCII：

```python
def cli_log(message):
    if not should_emit_log(message):
        return
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    line = f"[{timestamp}] {message}"
    append_session_log(line)
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        safe = line.encode("ascii", errors="replace").decode()
        print(safe, flush=True)
```

---

### 坑 12：明明改了代码，重启了，但问题一模一样还在

**你在屏幕上看到的：**

你改好了代码，关掉命令行窗口，重新双击启动程序。结果跑起来一看，报的错跟没改之前一模一样。你反复确认了好几遍文件路径没错、代码也保存了，但就是没效果。一度怀疑自己是不是改错文件了。

**怎么回事：**

在 Windows 上，关终端窗口或者按 Ctrl+C 不一定能把 Python 子进程杀干净。旧进程还在后台跑着旧代码，你新启动的进程反而被端口冲突挡住了。

**怎么修：**

改完代码后，**先彻底杀掉所有相关进程**，再重启：

```powershell
# 杀掉所有 grok-register 相关的 Python 进程
Get-Process python* | Where-Object {$_.Path -like "*grok-register*"} | ForEach-Object { Stop-Process -Id $_.Id -Force }
```

等 2 秒让系统回收资源，再启动：

```powershell
Start-Sleep -Seconds 2
$env:MONITOR_TOKEN="你的密码"
Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "grok_register_ttk.py" -WindowStyle Normal
```

**血泪教训：** 每次改完代码，一定要走这个流程，不然你会在"改了没用"的幻觉里浪费大量时间。

---

## 4. 最终配置长啥样

### config.json 关键字段

```json
{
  "email_provider": "cloudflare",
  "cloudflare_api_base": "https://cloudflare_temp_email.你的用户名.workers.dev",
  "cloudflare_api_key": "你的JWT_SECRET",
  "cloudflare_auth_mode": "none",
  "cloudflare_custom_auth": "",
  "cloudflare_path_domains": "/api/domains",
  "cloudflare_path_accounts": "/api/new_address",
  "cloudflare_path_token": "/api/token",
  "cloudflare_path_messages": "/api/mails",
  "defaultDomains": "adpap.cyou",
  "proxy": "http://127.0.0.1:8800",
  "log_level": "debug",
  "register_count": 1,
  "register_workers": 1,
  "cpa_token_mode": "device_protocol"
}
```

### Cloudflare Worker wrangler.toml 关键字段

```toml
[vars]
PREFIX = "tmp"
DEFAULT_DOMAINS = ["adpap.cyou"]
DOMAINS = ["adpap.cyou"]
JWT_SECRET = "你的密钥"
ENABLE_USER_CREATE_EMAIL = true

[[d1_databases]]
binding = "DB"
database_name = "temp-email-db"
database_id = "你的数据库ID"
```

### Cloudflare 后台配置

| 配置项 | 该怎么设 |
|--------|---------|
| Email Routing | Enabled |
| Catch-all Action | Send to a Worker |
| Catch-all Worker | cloudflare_temp_email |
| D1 数据库 | 跑过 schema.sql，表都建好了 |

---

## 5. 一键启动命令

### 首次部署（从零开始）

```powershell
# 第一步：初始化 D1 数据库
cd e:\codingAI\cloudflare_temp_email-main
npx wrangler d1 execute temp-email-db --file=db/schema.sql --remote

# 第二步：去 Cloudflare 后台配 Email Routing Catch-all → Send to Worker

# 第三步：改 config.json（API Base 换 workers.dev、auth_mode 设 none、log_level 设 debug）
```

### 日常启动（每次重启都走这个流程）

```powershell
# 1. 先杀干净旧进程
Get-Process python* | Where-Object {$_.Path -like "*grok-register*"} | ForEach-Object { Stop-Process -Id $_.Id -Force }

# 2. 等 2 秒
Start-Sleep -Seconds 2

# 3. 启动主程序
cd e:\codingAI\grok-register\grok-register-panel
$env:MONITOR_TOKEN="你的密码"
Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "grok_register_ttk.py" -WindowStyle Normal

# 4. 等 3 秒后启动 Web 监控面板
Start-Sleep -Seconds 3
Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "webui\monitor.py" -WindowStyle Hidden
```

### 快速验证

```powershell
# 看 Web 面板起来了没
netstat -ano | findstr "LISTENING" | findstr ":8787"

# 测试邮箱 API 通不通
Invoke-RestMethod -Uri "https://cloudflare_temp_email.你的用户名.workers.dev/api/new_address" -Method POST -ContentType "application/json" -Body '{"name":"test","domain":"adpap.cyou"}'
```

---

## 排坑路线图

```
启动程序
  │
  ├─ 黑框一闪就崩了 ─────────→ 坑1: except 加上 AttributeError
  │
  ├─ 浏览器面板打不开 ───────→ 坑2: 手动拉起 monitor.py
  │
  ├─ 面板点按钮没反应 ───────→ 坑3: 设 MONITOR_TOKEN
  │
  ├─ 创建邮箱卡住 + "Just a moment" → 坑4: 换 workers.dev 直连
  │
  ├─ 创建邮箱 403 鉴权失败 ──→ 坑5: auth_mode 设回 none
  │
  ├─ 创建邮箱 400 英文报错 ──→ 坑6: 跑 schema.sql 建表
  │
  ├─ 等了三分钟说没收到验证码 → 坑7: 配 Email Routing Catch-all
  │
  ├─ 满屏红色 SSL 报错 ──────→ 坑8: verify=False 关掉验证
  │
  ├─ 日志啥细节都看不到 ─────→ 坑9: log_level 开 debug
  │
  ├─ 跑着跑着程序自己关了 ──→ 坑10: 加 email = None
  │
  ├─ 成功了但最后弹红字 ─────→ 坑11: cli_log 捕获编码异常
  │
  ├─ 改了代码没生效 ────────→ 坑12: 彻底杀进程再重启
  │
  └─ 注册成功 恭喜，你跑通了！
```

---

> **文档版本**：1.0
> **最后更新**：2026-08-07
> **测试环境**：Windows 25H2 + Python 3.x + Cloudflare Workers + D1
> **遇到新问题？** 先把 `log_level` 开到 `debug`，90% 的问题都能从日志里看出来
