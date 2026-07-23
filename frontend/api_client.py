"""
API Client - 封装前端与后端的全部 HTTP 交互 (Adv2 任务3)。

- 使用 requests.Session 自动保存/携带登录 Cookie，维持用户会话。
- 每个方法返回统一的 (ok, payload) 元组：
    ok=True  -> payload 为后端返回的 data 字段
    ok=False -> payload 为错误提示字符串
  上层 UI 代码无需关心 HTTP 状态码或 {code, msg, data} 包装格式。
"""

from typing import Any, Dict, Optional, Tuple
import requests

BASE_URL = "http://localhost:8000"
TIMEOUT = 10


class ApiClient:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

 
    #  内部统一请求方法
 

    def _req(self, method: str, path: str, **kwargs) -> Tuple[bool, Any]:
        """发送 HTTP 请求并解析后端统一响应格式 {code, msg, data}。"""
        try:
            resp = self.session.request(
                method, f"{self.base_url}{path}", timeout=TIMEOUT, **kwargs
            )
        except requests.exceptions.ConnectionError:
            return False, "无法连接到后端服务，请确认后端已启动 (uvicorn app.main:app)"
        except requests.exceptions.RequestException as exc:
            return False, f"网络请求失败：{exc}"

        try:
            body = resp.json()
        except ValueError:
            return False, f"后端返回非 JSON 内容 (HTTP {resp.status_code})"

        if resp.status_code == 200 and body.get("code") == 200:
            return True, body.get("data")
        if resp.status_code == 429:
            return False, "⏰ 操作过于频繁，请稍后再试（1 分钟内最多 3 次提交）"
        return False, body.get("msg", f"请求失败 (HTTP {resp.status_code})")

 
    #  用户与认证 (Step 4)
 

    def login(self, username: str, password: str):
        return self._req(
            "POST", "/api/auth/login",
            json={"username": username, "password": password},
        )

    def logout(self):
        return self._req("POST", "/api/auth/logout")

    def register(self, username: str, password: str):
        return self._req(
            "POST", "/api/users/",
            json={"username": username, "password": password},
        )

    def get_user(self, user_id: int):
        return self._req("GET", f"/api/users/{user_id}")

    def get_users(self, page: Optional[int] = None, page_size: Optional[int] = None):
        params = {
            k: v for k, v in {"page": page, "page_size": page_size}.items()
            if v is not None
        }
        return self._req("GET", "/api/users/", params=params)

    def create_admin(self, username: str, password: str):
        return self._req(
            "POST", "/api/users/admin",
            json={"username": username, "password": password},
        )

    def update_user_role(self, user_id: int, role: str):
        return self._req(
            "PUT", f"/api/users/{user_id}/role",
            json={"role": role},
        )

 
    #  题目管理 (Step 1)
 

    def get_problems(self):
        return self._req("GET", "/api/problems/")

    def get_problem(self, problem_id: str):
        return self._req("GET", f"/api/problems/{problem_id}")

    def create_problem(self, problem: Dict):
        return self._req("POST", "/api/problems/", json=problem)

    def delete_problem(self, problem_id: str):
        return self._req("DELETE", f"/api/problems/{problem_id}")

    def update_log_visibility(self, problem_id: str, public_cases: bool):
        return self._req(
            "PUT", f"/api/problems/{problem_id}/log_visibility",
            json={"public_cases": public_cases},
        )

 
    #  提交与评测 (Step 2 & 3)
 

    def submit_solution(self, problem_id: str, language: str, code: str):
        return self._req(
            "POST", "/api/submissions/",
            json={"problem_id": problem_id, "language": language, "code": code},
        )

    def get_submission(self, submission_id: int):
        """获取单个提交的得分信息（返回 score, counts）。"""
        return self._req("GET", f"/api/submissions/{submission_id}")

    def get_submissions(
        self,
        user_id: Optional[int] = None,
        problem_id: Optional[str] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ):
        """获取提交列表，至少需要 user_id 或 problem_id 之一。"""
        params = {
            k: v for k, v in {
                "user_id": user_id,
                "problem_id": problem_id,
                "page": page,
                "page_size": page_size,
            }.items() if v is not None
        }
        return self._req("GET", "/api/submissions/", params=params)

    def get_submission_log(self, submission_id: int):
        """获取提交的详细评测日志（含每个测试点结果）。"""
        return self._req("GET", f"/api/submissions/{submission_id}/log")

    def rejudge_submission(self, submission_id: int):
        """管理员重新评测某个提交。"""
        return self._req("PUT", f"/api/submissions/{submission_id}/rejudge")

 
    #  语言管理 (Step 2)
 

    def get_languages(self):
        return self._req("GET", "/api/languages/")

    def create_language(self, name: str, file_ext: str, run_cmd: str,
                        compile_cmd: Optional[str] = None,
                        time_limit: Optional[float] = None,
                        memory_limit: Optional[float] = None):
        body = {
            "name": name,
            "file_ext": file_ext,
            "run_cmd": run_cmd,
        }
        if compile_cmd is not None:
            body["compile_cmd"] = compile_cmd
        if time_limit is not None:
            body["time_limit"] = time_limit
        if memory_limit is not None:
            body["memory_limit"] = memory_limit
        return self._req("POST", "/api/languages/", json=body)

 
    #  访问日志 (Step 5)
 

    def get_access_logs(
        self,
        user_id: Optional[int] = None,
        problem_id: Optional[str] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ):
        params = {
            k: v for k, v in {
                "user_id": user_id,
                "problem_id": problem_id,
                "page": page,
                "page_size": page_size,
            }.items() if v is not None
        }
        return self._req("GET", "/api/logs/access/", params=params)

 
    #  系统管理 (Step 6)
 

    def reset_system(self):
        return self._req("POST", "/api/reset/")

    def export_system(self):
        return self._req("GET", "/api/export/")

    def import_system(self, data: Dict):
        """通过 JSON body 导入系统数据。"""
        return self._req("POST", "/api/import/", json=data)

    def import_system_file(self, file_bytes: bytes, filename: str = "import.json"):
        """通过文件上传导入系统数据。"""
        files = {"file": (filename, file_bytes, "application/json")}
        return self._req("POST", "/api/import/", files=files)