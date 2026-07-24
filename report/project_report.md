# 程序设计训练（Python）—— Online Judge 系统

*葛沐昊 2025010563*

---

## 概述

**Github仓库:** https://git.tsinghua.edu.cn/python-course-2026/pa2-oj-2025010563

本项目基于 **FastAPI 异步框架** 构建 Online Judge（在线评测系统），实现题目管理、代码评测、用户管理、评测日志、数据持久化等核心功能，并使用 **Streamlit** 构建前端交互界面，通过 **Docker 容器** 实现安全沙箱隔离。系统后端采用 FastAPI 的 `async def` 异步接口，通过 `subprocess` 在 Docker 容器中执行用户代码并比对输出，支持 Python / C++ 多语言评测与动态注册新语言。

```
pa2-oj-2025010563/
├── app/ # 后端
│   ├── __init__.py
│   ├── main.py
│   ├── auth.py
│   ├── users.py
│   ├── problems.py
│   ├── submissions.py
│   ├── languages.py
│   ├── logs.py
│   ├── sandbox.py
│   └── responses.py
├── frontend/ # 前端
│   ├── __init__.py
│   ├── api_client.py
│   └── streamlit_app.py
├── docker/
│   └── Dockerfile.sandbox
├── tests/
│   ├── conftest.py
│   ├── test_helpers.py
│   └── test_api_*.py
├── .gitlab-ci.yml
├── requirements.txt
└── README.md
```
![](img/1.png)
![](img/2.png)

---

## 系统功能与设计

### 设计

本系统基于 **FastAPI** 异步 Web 框架构建，采用 **模块化分层架构**，后端按业务领域拆分为 6 个核心模块，前端使用 Streamlit 构建纯 Python 交互界面，评测任务通过 Docker 容器实现安全隔离。系统整体设计思路如下：

1. **异步接口层**：所有 API 均使用 `async def` 异步定义，评测任务通过 `asyncio.create_task(asyncio.to_thread(...))` 在后台线程池中执行，不阻塞主事件循环，实现异步评测
2. **业务逻辑层**：按领域拆分为 `problems`（题目）、`users`（用户）、`submissions`（评测）、`languages`（语言）、`logs`（日志）五个模块，各模块维护独立的数据字典
3. **安全沙箱层**：`sandbox.py` 模块实现 Docker 容器隔离，所有用户代码在容器内编译运行，通过 Docker 参数限制内存、CPU、网络、文件系统访问
4. **认证层**：基于 `SessionMiddleware` 的 Session 机制，服务器端使用 `session_store` 字典存储会话数据，密码采用 SHA-256 加盐哈希存储
5. **前端层**：Streamlit 前端通过 `requests.Session` 自动携带 Cookie，封装 `ApiClient` 类统一管理所有 API 调用

**主要技术**：

| 技术/组件 | 用途 |
|-----------|------|
| FastAPI | 异步 Web 框架，提供路由、依赖注入、中间件 |
| Starlette SessionMiddleware | Session 管理，基于 Cookie 的会话保持 |
| asyncio.create_task / to_thread | 异步评测，后台线程执行阻塞型 subprocess |
| Docker | 安全沙箱，容器隔离用户代码执行环境 |
| subprocess | 用户代码执行，在 Docker 容器内编译与运行 |
| SHA-256 + Salt | 密码安全存储，防止彩虹表攻击 |
| Streamlit | 前端界面，纯 Python 构建 Web UI |
| requests.Session | HTTP 客户端，自动管理 Cookie |
| pytest | 测试框架，覆盖全部 API 接口 |

### 数据结构设计

系统使用内存字典作为数据存储，各模块独立维护，定义在对应的模块文件中：

**用户表（users_database）**

| 字段 | 类型 | 说明 |
|------|------|------|
| user_id | int | 用户 ID（自增），主键 |
| username | str | 用户名（3-40 字符） |
| password | str | 密码哈希值（SHA-256） |
| salt | str | 密码盐（随机 16 字节 hex） |
| role | str | 角色：user / admin / banned |
| join_time | str | 注册时间（YYYY-MM-DD） |
| submit_count | int | 提交总数 |
| resolve_count | int | 通过题目数 |

**题目表（problem_database）**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | str | 题目唯一标识（如 "P1001"），主键 |
| title | str | 题目标题 |
| description | str | 题目描述 |
| input_description | str | 输入格式说明 |
| output_description | str | 输出格式说明 |
| samples | list[dict] | 样例输入输出 |
| testcases | list[dict] | 测试点数据 |
| time_limit | float | 时间限制（秒） |
| memory_limit | int | 内存限制（MB） |
| public_cases | bool | 测例日志是否公开 |

**提交表（submission_database）**

| 字段 | 类型 | 说明 |
|------|------|------|
| submission_id | int | 提交 ID（自增），主键 |
| problem_id | str | 关联题目 ID |
| language | str | 编程语言 |
| code | str | 用户提交的源代码 |
| user_id | int | 关联用户 ID |
| status | str | 评测状态：pending / success / error |
| score | int | 得分（每测试点 10 分） |
| counts | int | 总分（测试点数 × 10） |
| details | list[dict] | 各测试点详细结果 |

**语言表（language_database）**

| 字段 | 类型 | 说明 |
|------|------|------|
| name | str | 语言名称（如 "python"），主键 |
| file_ext | str | 文件扩展名（如 ".py"） |
| compile_cmd | str | 编译命令（可选，含 {src} {exe} 占位符） |
| run_cmd | str | 运行命令（含 {src} 或 {exe} 占位符） |
| time_limit | float | 默认时间限制（秒） |
| memory_limit | int | 默认内存限制（MB） |

---

### Step 1：题目管理

**功能说明**：实现题目配置的加载、动态增删与查询，支持基础的 OJ 题目管理闭环。

**要点**：

1. **字段校验**（`problems.py - validate_problem_fields`）：校验 8 个必填字段（id、title、description、input_description、output_description、samples、constraints、testcases）是否存在且非空，校验 id 为字符串、samples 和 testcases 为列表
2. **默认值填充**（`fill_default_fields`）：8 个可选字段（hint、source、tags、time_limit、memory_limit、author、difficulty、public_cases）在缺失时自动填充默认值，str 类型默认 `""`，list 类型默认 `[]`，public_cases 默认 `False`

---

### Step 2：题目评测

**功能说明**：实现 OJ 题目的自动化评测，接收用户提交的代码，自动运行并比对输出，返回结构化的评测结果。支持 Python / C++ 多语言评测，支持动态注册新语言。

**设计要点**：

1. **异步评测机制**（`submissions.py - judge_submission`）：提交后通过 `asyncio.create_task(asyncio.to_thread(submissions.judge_submission, submission_id))` 在后台线程中执行评测，主线程立即返回 `pending` 状态，不阻塞其他请求
2. **代码执行流程**（`run_code` 函数）：优先使用 Docker 沙箱执行（Adv3），Docker 不可用时回退到本地执行。将用户代码写入临时文件，如有编译命令先编译，再执行运行命令捕获 stdout，根据返回码和输出比对结果判定 AC / WA / TLE / MLE / RE / CE / UNK
3. **资源限制**：Docker 模式下通过 `--memory` / `--cpus` 参数限制；本地模式下通过 `ulimit -v` 限制内存，`timeout -s KILL` 限制执行时间。超时返回码 137 判定为 TLE 或 MLE
4. **多语言支持**：语言配置支持 `{src}` 和 `{exe}` 占位符，运行时自动替换为实际文件路径。编译型语言（如 C++）先编译再运行，解释型语言（如 Python）直接运行
5. **动态注册语言**：已登录用户可通过 API 动态注册新语言，指定名称、扩展名、编译/运行命令及默认资源限制

---

### Step 3：评测列表

**功能说明**：实现评测任务的列表查询、单个评测详情、重新评测等功能，支持分页与筛选。

**设计要点**：

1. **列表查询**（`get_submissions_by_filter`）：支持按 `user_id` 和 `problem_id` 一级条件筛选，两者不可同时为空。返回的每条记录中，若状态为 `success` 则包含 score 和 counts，若为 `pending` 或 `error` 则仅返回 submission_id 和 status
2. **权限控制**：普通用户仅能查看自己的提交记录，管理员可查看所有用户的记录
3. **重新评测**（`rejudge_submission`）：管理员可对任意提交发起重新评测，重置状态为 pending 后重新执行评测流程，结果覆盖原 submission_id 对应内容

---

### Step 4：用户管理

**功能说明**：实现用户的注册、登录登出、信息查询、权限管理、用户列表等功能。

**设计要点**：

1. **密码安全**（`auth.py`）：使用 SHA-256 加盐哈希存储密码。注册时生成随机 16 字节 salt，将 `password + salt` 进行 SHA-256 哈希，存储 salt 和哈希值。登录时使用存储的 salt 重新计算哈希进行验证，杜绝明文存储密码
2. **Session 机制**（`users.py - get_current_user`）：登录成功后生成 `uuid4().hex` 作为 session_id，存入服务器端 `session_store` 字典，同时通过 `SessionMiddleware` 写入 Cookie。后续请求通过 Cookie 中的 session_id 查找用户信息
3. **权限分层**：三种角色 `user`（普通用户）、`admin`（管理员）、`banned`（已封禁）。banned 用户登录时返回 403，所有接口通过 `Depends(users.get_current_user)` 或 `Depends(users.require_admin)` 进行权限校验

---

### Step 5：评测日志与权限

**功能说明**：实现评测日志的记录与查询，细粒度权限控制，支持管理员审计。

**设计要点**：

1. **评测日志**（`GET /api/submissions/{submission_id}/log`）：返回每个测试点的详细结果（id、result、time、memory），以及总分（score / counts）。日志与提交记录关联，通过 submission_id 查询
2. **日志权限**：普通用户仅能查看自己的评测日志；管理员可查看所有日志。题目可配置 `public_cases` 属性，设为 True 后所有登录用户均可查看该题目的测例详情
3. **访问审计**（`logs.py`）：每次用户查看评测日志时记录访问日志（user_id、problem_id、访问时间、HTTP 状态码），管理员可查询访问审计日志，支持按用户和题目过滤

---

### Step 6：持久化存储

**功能说明**：实现系统数据的持久化存储和管理，包括系统重置、数据导出、数据导入。

**设计要点**：

1. **系统重置**（`POST /api/reset/`）：清空所有用户、题目、提交、语言、日志数据，退出当前登录状态，重新创建初始管理员账户。此接口为 CI 测例所依赖，正确实现至关重要
2. **数据导出**（`GET /api/export/`）：导出包含 users、problems、submissions 的完整 JSON 数据，用户密码以哈希形式导出（含 salt），不允许明文存储
3. **数据导入**（`POST /api/import/`）：支持通过文件上传（`UploadFile`）或 JSON body 导入数据，验证数据格式（三个字段必须为列表），处理冲突时以新导入的为准

---

### Adv2：前端交互

**功能说明**：使用 Streamlit 实现极简前端界面，与后端 API 交互，支持用户登录、题目展示、代码提交、结果查询等功能。

**设计要点**：

1. **API 客户端封装**（`api_client.py`）：`ApiClient` 类封装全部 24 个 API 方法，使用 `requests.Session` 自动管理 Cookie 维持登录会话。统一的 `_req` 方法解析后端 `{code, msg, data}` 响应格式，返回 `(ok, payload)` 元组，UI 层无需关心 HTTP 状态码
2. **页面结构**：7 个功能页面，普通用户可见"题目列表"和"我的提交"，管理员额外可见"题目管理"、"用户管理"、"语言管理"、"访问日志"、"系统管理"。通过 `session_state` 管理登录状态
3. **代码提交与评测**：题目详情页内嵌代码提交表单，支持语言选择、代码输入。提交后展示评测结果，支持手动刷新、自动轮询（1.5 秒间隔，最多 10 次）、查看详细日志（表格形式展示各测试点结果）

---

### Adv3：安全机制

**功能说明**：所有评测任务在 Docker 容器中运行，实现系统调用、资源、网络等的隔离和限制，防止恶意代码危害系统。

**设计要点**：

1. **沙箱隔离**（`sandbox.py - run_in_docker`）：所有用户代码在 Docker 容器中编译与运行，通过 Docker 参数实现多重隔离：
   - `--network=none`：网络隔离，禁止容器内任何网络访问
   - `--read-only`：文件系统只读，防止恶意代码修改系统文件
   - `--tmpfs /tmp:rw,size=64m`：仅 /tmp 目录可写，用于临时文件
   - `--pids-limit 50`：限制容器内进程数，防止 fork bomb 耗尽系统资源
2. **内存/时间限制**：通过 Docker 参数实现严格的资源限制：
   - `--memory={memory_limit}m`：限制容器最大内存使用量
   - `--memory-swap={memory_limit}m`：禁止使用 swap 交换空间
   - `--cpus=1.0`：限制 CPU 核心数为 1
   - 容器内 `timeout -s KILL {time_limit}` 限制执行时间，超时自动终止进程
3. **命令过滤与校验**（`validate_code_safety`）：黑名单机制，使用正则表达式检测 10 类危险命令模式（`rm -rf /`、`mkfs`、`dd if=/dev/`、fork bomb、`shutdown`、`reboot` 等），检测到危险命令时返回 RE 状态并拒绝执行
4. **沙箱镜像**（`docker/Dockerfile.sandbox`）：基于 `python:3.10-slim` 构建，安装 gcc/g++ 支持 C++ 编译，构建命令 `docker build -t oj-sandbox:latest -f docker/Dockerfile.sandbox docker/`
5. **自动检测与回退**：系统启动时自动检测 Docker 可用性（`is_docker_available()`），Docker 可用时使用沙箱执行，不可用时回退到本地执行模式（仅用于开发环境）

![](img/7.png)
![](img/8.png)

---

## 关键实现与难点

### 1. 异步评测的实现

**难点**：FastAPI 的异步接口中，`subprocess.run` 是阻塞型调用，直接在 `async def` 中使用会阻塞整个事件循环，导致其他请求无法处理。

**解决方案**：使用 `asyncio.create_task(asyncio.to_thread(submissions.judge_submission, submission_id))` 将评测任务提交到线程池中执行。`asyncio.to_thread` 会在线程池中运行阻塞函数，不阻塞主事件循环。提交后立即返回 `pending` 状态，用户可通过轮询查询评测结果。

### 2. Docker 沙箱安全隔离

**难点**：用户提交的代码可能包含恶意操作（如删除文件、网络攻击、fork bomb 等），需要在隔离的沙箱环境中执行，同时准确限制内存和时间资源。

**解决方案**：构建 `sandbox.py` 模块，所有评测任务在 Docker 容器中执行。通过 Docker 运行参数实现多重安全隔离：网络隔离（`--network=none`）、文件系统只读（`--read-only`）、内存限制（`--memory`）、CPU 限制（`--cpus`）、进程数限制（`--pids-limit`）。同时实现命令黑名单过滤，在代码执行前通过正则表达式检测危险命令模式。

### 3. 统一响应格式与异常处理

**难点**：FastAPI 默认的 Pydantic 校验失败返回 422 状态码，而项目要求所有错误返回 400。同时，所有 API 响应必须包含 `{code, msg, data}` 结构，且 code 字段必须与 HTTP 状态码一致。

**解决方案**：

1. **全局异常处理器**：注册 `@app.exception_handler(HTTPException)`，将所有 HTTPException 转换为统一的 `{code, msg, data}` JSON 格式
2. **手动解析请求体**：不使用 Pydantic 模型作为参数，而是通过 `await request.json()` 手动解析请求体并校验，避免 422 错误
3. **`error_response` 函数**：业务逻辑中调用 `error_response(code, msg)` 抛出 HTTPException，由全局处理器统一格式化

```python
# main.py - 全局异常处理器
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={
        "code": exc.status_code, "msg": str(exc.detail), "data": None
    })

# responses.py - 错误响应
def error_response(code: int, msg: str, data=None):
    raise HTTPException(status_code=code, detail=msg)
```

### 4. 多语言评测的动态配置

**难点**：需要支持 Python、C++ 等多种语言的评测，且允许用户动态注册新语言。不同语言的编译/运行命令不同，需要灵活的配置机制。

**解决方案**：语言配置使用 `{src}` 和 `{exe}` 占位符，运行时替换为实际文件路径。编译型语言配置 `compile_cmd`（如 `g++ {src} -o {exe}`），解释型语言仅配置 `run_cmd`（如 `python3 {src}`）。系统初始化时默认注册 Python 语言，用户可动态注册 C++、Go 等其他语言：

```python
# 语言配置示例
{"name": "cpp", "file_ext": ".cpp", "compile_cmd": "g++ {src} -o {exe}",
 "run_cmd": "{exe}", "time_limit": 1.0, "memory_limit": 128}
{"name": "python", "file_ext": ".py", "run_cmd": "python3 {src}",
 "time_limit": 1.0, "memory_limit": 128}
```

---

## 成果展示

### 系统启动

```bash
# 0. 构建沙箱镜像（仅需一次）
docker build -t oj-sandbox:latest -f docker/Dockerfile.sandbox docker/

# 终端1：启动后端
uvicorn app.main:app --reload
# → Uvicorn running on http://127.0.0.1:8000

# 终端2：启动前端
streamlit run frontend/streamlit_app.py
# → Local URL: http://localhost:8501
```

### 登录界面

系统启动后默认创建管理员账户 `admin` / `admintestpassword`。前端登录页面支持登录与注册两个标签页，注册时校验用户名长度（3-40）和密码长度（≥6）。

![](img/3.png)

### 题目浏览与代码提交

登录后进入题目列表页面，选择题目后展示题目详情（描述、输入输出说明、样例、数据范围、时间/内存限制）。页面下方提供代码提交表单，支持语言选择与代码输入，提交后展示评测结果（得分、进度条、状态徽章），支持自动轮询与查看详细日志。

![](img/5.png)
![](img/6.png)
![](img/9.png)

### 管理员后台

管理员登录后侧边栏额外显示 5 个管理页面：
- **题目管理**：新增题目（动态测试点增删）、查看现有题目列表
- **用户管理**：查看所有用户、修改用户角色（user/admin/banned）、创建管理员
- **语言管理**：查看已注册语言、动态注册新语言（配置编译/运行命令与资源限制）
- **访问日志**：查看用户查看评测日志的审计记录，支持按用户/题目过滤
- **系统管理**：导出系统数据（JSON 下载）、导入系统数据（文件上传）、系统重置（二次确认）

![](img/4.png)
![](img/10.png)
![](img/11.png)
![](img/12.png)
![](img/13.png)

### 安全机制验证

- **命令过滤**：提交包含 `rm -rf \` 的代码，系统检测到危险命令并返回 RE 状态
- **Docker 隔离**：用户代码在容器内执行，无法访问网络、无法修改宿主文件系统
- **资源限制**：超时返回 TLE，内存超限返回 MLE，进程数超限自动终止

---
