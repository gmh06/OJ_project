# Python PA2 - Online Judge System 

## 项目概述

这是 Python 课程 PA2 作业的仓库。

### 作业要求

详见文档 <https://keg-course.github.io/python-docs/oj/>

## 仓库结构

```
.
├── app/                    # 后端应用代码（FastAPI）
│   ├── __init__.py
│   ├── main.py            # FastAPI 应用入口与路由定义
│   ├── auth.py            # 密码加盐哈希（SHA-256 + Salt）
│   ├── users.py           # 用户管理（注册/登录/权限）
│   ├── problems.py        # 题目管理（增删查/校验）
│   ├── submissions.py     # 提交与评测（Docker 沙箱执行）
│   ├── languages.py       # 语言配置（动态注册）
│   ├── logs.py            # 访问日志（审计记录）
│   ├── sandbox.py         # Docker 沙箱模块（Adv3）
│   └── responses.py       # 统一响应格式 {code, msg, data}
├── frontend/              # 前端应用代码（Streamlit）
│   ├── __init__.py
│   ├── api_client.py     # API 调用封装（24 个方法）
│   └── streamlit_app.py  # Streamlit 主界面（7 个页面）
├── docker/                # Docker 沙箱配置（Adv3）
│   └── Dockerfile.sandbox # 沙箱镜像定义
├── tests/                 # 测试用例
│   ├── conftest.py        # pytest 配置
│   ├── test_helpers.py    # 测试辅助函数
│   └── test_api_*.py      # 各模块 API 测试
├── .gitlab-ci.yml         # CI/CD 配置
├── requirements.txt       # Python 依赖
└── README.md             # 本文件
```

## 如何运行测试

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 运行测试
```bash
# 运行全部测试
python -m pytest tests/ -v

# 运行指定模块测试
python -m pytest tests/test_api_problems.py -v

# 运行单个测试
python -m pytest tests/test_api_problems.py::test_add_problem -v
```

### 3. 测试结果
- **PASSED** - 测试通过
- **FAILED** - 测试失败，需要实现相应功能

## 如何启动应用

### 0. 构建沙箱镜像（仅需一次，需要 Docker）

```bash
# 构建 Docker 沙箱镜像（包含 Python 3 和 C++ 编译环境）
docker build -t oj-sandbox:latest -f docker/Dockerfile.sandbox docker/
```

> **说明**：沙箱镜像用于在 Docker 容器中安全执行用户提交的代码。
> Docker 沙箱为可选功能，默认使用本地执行模式。
> 启用沙箱需设置环境变量 `OJ_USE_DOCKER=1`。

### 1. 启动后端（FastAPI）

```bash
# 本地执行模式（默认，适用于开发/测试环境）
uvicorn app.main:app --reload

# Docker 沙箱模式（需先构建沙箱镜像）
OJ_USE_DOCKER=1 uvicorn app.main:app --reload

# 访问应用
# http://localhost:8000 - 主页面
# http://localhost:8000/docs - API 文档（Swagger UI）
```

### 2. 启动前端（Streamlit）

**注意：必须先启动后端！**

```bash
# 启动 Streamlit 前端（需另开一个终端窗口）
streamlit run frontend/streamlit_app.py

# 会自动打开浏览器
# 访问 http://localhost:8501
```

### 3. 默认测试账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin | admintestpassword | 管理员 |

## 语言运行命令配置

系统支持动态注册编程语言，使用 `{src}` 和 `{exe}` 占位符：

### 默认语言（系统启动自动注册）

**Python**：
```json
{
    "name": "python",
    "file_ext": ".py",
    "run_cmd": "python3 {src}",
    "time_limit": 1.0,
    "memory_limit": 128
}
```

### 动态注册 C++ 语言

在前端"语言管理"页面或通过 API 注册：
```json
{
    "name": "cpp",
    "file_ext": ".cpp",
    "compile_cmd": "g++ {src} -o {exe}",
    "run_cmd": "{exe}",
    "time_limit": 1.0,
    "memory_limit": 128
}
```

### 运行命令工作方式

**Docker 沙箱模式**（Linux + Docker 可用时）：
- `{src}` → `/sandbox/main.py`（容器内路径）
- `{exe}` → `/sandbox/main_exe`（容器内路径）
- 宿主机临时目录挂载到容器 `/sandbox`，通过 Docker 参数限制资源

**本地回退模式**（无 Docker 时）：
- `{src}` → 宿主机临时文件路径
- `{exe}` → 宿主机临时文件路径
- 通过 `ulimit -v` 和 `timeout` 命令限制资源（仅 Linux 可用）

## Docker 沙箱安全机制（Adv3）

所有用户代码在 Docker 容器中执行，实现多重安全隔离：

| 安全特性 | 实现方式 |
|---------|---------|
| 网络隔离 | `--network=none` |
| 文件系统只读 | `--read-only` + `--tmpfs /tmp` |
| 内存限制 | `--memory` + `--memory-swap` |
| CPU 限制 | `--cpus=1.0` |
| 进程数限制 | `--pids-limit 50` |
| 时间限制 | 容器内 `timeout -s KILL` |
| 命令过滤 | 10 个危险模式黑名单正则匹配 |

## CI/CD 说明

### 什么是 CI？
CI (Continuous Integration) 持续集成，每次提交代码时系统会自动：

1. 拉取代码
2. 安装依赖 (`pip install -r requirements.txt`)
3. 运行测试 (`pytest tests/ -v`)
4. 显示结果

### CI 的作用
- 自动检测错误 - 提交后立即知道代码状态
- 保证代码质量 - 所有功能都有测试覆盖
- 便于团队协作 - 避免提交有问题的代码
- 快速反馈 - 无需本地测试，推送后即可查看结果

### 查看 CI 结果
1. 进入 GitLab 项目页面，点击 "CI/CD" → "Pipelines"
2. 绿色表示测试通过，红色表示失败
3. 点击失败的任务可以查看详细错误信息

## 开发建议

### 开发流程
1. **看测试** - 先查看 `tests/` 目录了解需要实现的功能
2. **写代码** - 在 `app/` 目录实现功能
3. **跑测试** - 运行 `pytest tests/ -v` 检查
4. **提交** - `git add . && git commit -m "实现XX功能"`
5. **推送** - `git push` 并查看 CI 结果

### 测试驱动开发
- 先看失败的测试，了解要实现什么
- 写最简单的代码让测试通过
- 逐步完善功能

## 参考资料

- [FastAPI 官方文档](https://fastapi.tiangolo.com/)
- [pytest 测试框架](https://docs.pytest.org/)
- [GitLab CI/CD 文档](https://docs.gitlab.com/ee/ci/)

## 常见问题

**Q: 测试失败怎么办？**
A: 看测试输出的错误信息，按照提示实现对应功能。

**Q: CI 一直失败？**
A: 目前CI还没配置好，暂时不用管这个事情

**Q: 如何调试测试？**
A: 用 `python -m pytest tests/test_xxx.py::test_function -v -s` 运行单个测试查看详细输出。