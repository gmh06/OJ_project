"""
Docker 沙箱模块 (Adv3：安全机制)

所有评测任务在 Docker 容器中运行，实现：
  1. 沙箱隔离：通过 Docker 容器隔离系统调用、文件访问、网络
  2. 资源限制：通过 Docker --memory / --cpus 参数限制内存和 CPU
  3. 命令过滤：黑名单机制，防止危险命令注入

使用方式：
    from app.sandbox import run_in_docker
    result = run_in_docker(code, language_config, input_data, time_limit, memory_limit)
"""

import os
import tempfile
import subprocess
import time
import re
import shutil
from typing import Dict, Optional


# 危险命令黑名单
DANGEROUS_PATTERNS = [
    r"rm\s+-rf\s+/",          # 递归删除根目录
    r"mkfs",                  # 格式化文件系统
    r"dd\s+if=/dev/",         # dd 读取设备
    r":\(\)\{.*\|.*&\s*\};:", # fork bomb
    r">\s*/dev/sda",          # 写入设备
    r"chmod\s+777\s+/",       # 修改根目录权限
    r"shutdown",              # 关机
    r"reboot",                # 重启
    r"init\s+0",              # 关机
    r"kill\s+-9\s+1",         # 杀 init 进程
]

# 编译正则
_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in DANGEROUS_PATTERNS]


def validate_code_safety(code: str) -> Optional[str]:
    """
    校验用户提交的代码是否包含危险命令。

    Args:
        code (str): 用户提交的源代码

    Returns:
        Optional[str]: 如果检测到危险命令，返回错误信息；否则返回 None
    """
    for pattern in _COMPILED_PATTERNS:
        if pattern.search(code):
            return "检测到危险命令，已拒绝执行"
    return None



SANDBOX_IMAGE = "oj-sandbox:latest"

_docker_available: Optional[bool] = None


def is_docker_available() -> bool:
    """
    检测 Docker 是否可用（缓存结果）。
    不仅检查 docker 命令是否存在，还检查 Docker daemon 是否可访问。

    Returns:
        bool: True 如果 Docker 可用且 daemon 可访问
    """
    global _docker_available
    if _docker_available is not None:
        return _docker_available
    try:
        # docker info 需要访问 daemon，比 docker --version 更严格
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True, timeout=5
        )
        _docker_available = result.returncode == 0
    except Exception:
        _docker_available = False
    return _docker_available


def ensure_sandbox_image() -> bool:
    """
    确保沙箱镜像存在，不存在则尝试构建。

    Returns:
        bool: True 如果镜像可用
    """
    if not is_docker_available():
        return False

    # 检查镜像是否已存在
    try:
        result = subprocess.run(
            ["docker", "image", "inspect", SANDBOX_IMAGE],
            capture_output=True, timeout=10
        )
        if result.returncode == 0:
            return True
    except Exception:
        pass

    # 尝试构建镜像
    dockerfile_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docker"
    )
    dockerfile_path = os.path.join(dockerfile_dir, "Dockerfile.sandbox")

    if not os.path.exists(dockerfile_path):
        return False

    try:
        subprocess.run(
            ["docker", "build", "-t", SANDBOX_IMAGE, "-f", dockerfile_path, dockerfile_dir],
            capture_output=True, timeout=120
        )
        # 再次检查
        result = subprocess.run(
            ["docker", "image", "inspect", SANDBOX_IMAGE],
            capture_output=True, timeout=10
        )
        return result.returncode == 0
    except Exception:
        return False


def run_in_docker(
    code: str,
    lang_config: Dict,
    input_data: str,
    expected_output: str,
    time_limit: float,
    memory_limit: int,
) -> Dict:
    """
    在 Docker 容器中执行用户代码。

    Args:
        code (str): 用户提交的源代码
        lang_config (Dict): 语言配置（含 file_ext, compile_cmd, run_cmd）
        input_data (str): 测试点输入
        expected_output (str): 预期输出
        time_limit (float): 时间限制（秒）
        memory_limit (int): 内存限制（MB）

    Returns:
        Dict: 评测结果 {"status", "time", "memory"}
    """
    result = {"status": "AC", "time": 0, "memory": 0}

    # 命令安全
    danger = validate_code_safety(code)
    if danger:
        result["status"] = "RE"
        result["error"] = danger
        return result

    # 检查 Docker 是否可用
    if not is_docker_available():
        result["status"] = "UNK"
        result["error"] = "Docker 不可用，无法执行沙箱评测"
        return result

    # 确保沙箱镜像存在
    if not ensure_sandbox_image():
        result["status"] = "UNK"
        result["error"] = "沙箱镜像不可用，请先构建 oj-sandbox 镜像"
        return result

    file_ext = lang_config.get("file_ext", ".py")
    compile_cmd = lang_config.get("compile_cmd")
    run_cmd = lang_config.get("run_cmd")

    if not run_cmd:
        result["status"] = "CE"
        return result

    # 临时目录放源代码
    work_dir = tempfile.mkdtemp(prefix="oj_sandbox_")
    src_filename = f"main{file_ext}"
    src_path = os.path.join(work_dir, src_filename)

    try:
        with open(src_path, "w") as f:
            f.write(code)
            f.flush()
    except Exception:
        result["status"] = "CE"
        return result

    # 编译
    exe_filename = None
    if compile_cmd:
        exe_filename = "main_exe"
        # 替换占位符
        container_src = f"/sandbox/{src_filename}"
        container_exe = f"/sandbox/{exe_filename}"
        actual_compile_cmd = compile_cmd.replace("{src}", container_src).replace("{exe}", container_exe)

        try:
            compile_result = subprocess.run(
                [
                    "docker", "run", "--rm",
                    "-v", f"{work_dir}:/sandbox",
                    "--network=none",
                    "--read-only",
                    "--tmpfs", "/tmp:rw,size=64m",
                    SANDBOX_IMAGE,
                    "bash", "-c", actual_compile_cmd
                ],
                capture_output=True,
                timeout=30,  # 编译超时 30s
            )
            if compile_result.returncode != 0:
                result["status"] = "CE"
                return result
        except subprocess.TimeoutExpired:
            result["status"] = "CE"
            return result
        except Exception:
            result["status"] = "CE"
            return result

    # 6. 构造运行命令
    if exe_filename:
        actual_run_cmd = run_cmd.replace("{exe}", f"/sandbox/{exe_filename}")
    else:
        actual_run_cmd = run_cmd.replace("{src}", f"/sandbox/{src_filename}")

    # 容器内用 timeout 限制时间，Docker --memory 限制内存
    cpus = "1.0"
    memory_bytes = f"{memory_limit}m"

    docker_cmd = [
        "docker", "run", "--rm",
        "-v", f"{work_dir}:/sandbox",
        "--network=none",           # 网络隔离
        "--read-only",              # 文件系统只读
        "--tmpfs", "/tmp:rw,size=64m",  # /tmp 可写
        f"--memory={memory_bytes}", # 内存限制
        f"--memory-swap={memory_bytes}",  # 禁止 swap
        f"--cpus={cpus}",           # CPU 限制
        "--pids-limit", "50",      # 进程数限制
        SANDBOX_IMAGE,
        "bash", "-c",
        f"timeout -s KILL {time_limit} {actual_run_cmd}"
    ]

    # 执行（外层 timeout 需留出 Docker 容器启动开销）
    try:
        start_time = time.time()
        proc = subprocess.run(
            docker_cmd,
            input=input_data.encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=time_limit + 10,
        )
        result["time"] = round(time.time() - start_time, 2)

        output = proc.stdout.decode("utf-8", errors="replace")

        if proc.returncode == 0:
            if output.strip() == expected_output.strip():
                result["status"] = "AC"
            else:
                result["status"] = "WA"
        elif proc.returncode == 137:
            # 被 SIGKILL：可能是 timeout 或 OOM
            if result["time"] >= time_limit:
                result["status"] = "TLE"
            else:
                result["status"] = "MLE"
        elif proc.returncode == 124:
            # timeout 命令正常终止
            result["status"] = "TLE"
        else:
            result["status"] = "RE"
            result["error"] = proc.stderr.decode("utf-8", errors="replace")[:500]

    except subprocess.TimeoutExpired:
        result["status"] = "TLE"
    except Exception as e:
        result["status"] = "UNK"
        result["error"] = str(e)
    finally:
        # 清理临时目录
        try:
            shutil.rmtree(work_dir, ignore_errors=True)
        except Exception:
            pass

    return result