import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import tempfile
import subprocess
import time

from app.responses import error_response
import app.users as users
import app.problems as problems
import app.languages as languages

# Docker 沙箱为可选功能，通过环境变量 OJ_USE_DOCKER=1 启用
# 未启用时使用本地执行（适用于测试环境及无 Docker 的部署环境）
try:
    from app.sandbox import run_in_docker, is_docker_available
    _SANDBOX_IMPORTED = True
except ImportError:
    _SANDBOX_IMPORTED = False

_SANDBOX_ENABLED = (
    _SANDBOX_IMPORTED
    and os.environ.get("OJ_USE_DOCKER", "").lower() in ("1", "true", "yes")
)


submission_database = {}
"""
k = submission_id

v = {
    "submission_id": int,
    "problem_id": str,
    "language": str,
    "code": str,
    "user_id": int,
    "status": str,        # pending, accepted, wrong_answer, runtime_error, time_limit, compile_error, system_error
    "score": int,
    "counts": int,
    "created_time": str,  # "YYYY-MM-DD HH:MM:SS"
    "judge_time": str,    # "YYYY-MM-DD HH:MM:SS"
    "details": List[Dict],   # 每个测试用例的日志
}
"""
_submission_counter = 0

REQUIRED_FIELDS: List[str] = [
    "problem_id",
    "language",
    "code",
]


def _next_submission_id() -> int:
    global _submission_counter
    _submission_counter += 1
    return _submission_counter


def validate_submission_fields(submission: Dict):
    if not isinstance(submission, dict):
        error_response(400, "invalid submission payload")

    for field in REQUIRED_FIELDS:
        if field not in submission or submission[field] in (None, ""):
            error_response(400, f"missing field: {field}")
    
    if not isinstance(submission.get("problem_id"), str):
        error_response(400, "problem_id must be a string")
    if not isinstance(submission.get("language"), str):
        error_response(400, "language must be a string")
    if not isinstance(submission.get("code"), str):
        error_response(400, "code must be a string")


def create_submission(problem_id: str, language: str, code: str, user_id: int) -> Dict:
    """
    Create a new submission for a problem.

    Args:
        problem_id (str): The problem ID.
        language (str): The programming language used.
        code (str): The source code submitted.
        user_id (int): The user ID.

    Returns:
        Dict: The created submission record.
    """
    problem = problems.get_problem(problem_id)
    if problem is None:
        error_response(404, "problem not found")
        
    if not languages.is_in(language):
        error_response(404, "unsupported language")
    
    submission_id = _next_submission_id()
    submission = {
        "submission_id": submission_id,
        "problem_id": problem_id,
        "language": language,
        "code": code,
        "user_id": user_id,
        "status": "pending",
        "score": 0,
        "counts": 10 * len(problem.get("testcases", [])),
        "created_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "judge_time": None,
        "details": [],
    }
    
    users.increment_submit_count(user_id)
    submission_database[submission_id] = submission
        
    return {
        "submission_id": submission_id,
        "status": submission["status"],
    }


def get_submission(submission_id: int) -> Optional[Dict]:
    return submission_database.get(submission_id)


def judge_submission(submission_id: int) -> None:
    """
    Judge a submission for a problem.

    Args:
        submission_id (int): The submission ID.
    """
    submission = submission_database.get(submission_id)
    if submission is None:
        return
    
    problem = problems.get_problem(submission["problem_id"])
    if problem is None:
        submission["status"] = "error"
        submission["judge_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return
    
    testcases = problem.get("testcases", [])
    if not testcases:
        submission["status"] = "error"
        submission["score"] = 0
        submission["judge_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return
    
    total_score = len(testcases) * 10
    submission["counts"] = total_score
    submission["score"] = 0
    submission["details"] = []
    submission["status"] = "success"
    
    for i, testcase in enumerate(testcases):
        input_data = testcase.get("input", "")
        expected_output = testcase.get("output", "")

        result = run_code(submission["language"], submission["code"], input_data, expected_output, problem)
        
        log_entry = {
            "id": i + 1,
            "result": result["status"],
            "time": result.get("time", 0),
            "memory": result.get("memory", 0),
        }
        
        if log_entry["result"] == "AC":
            submission["score"] += 10
        else:
            if log_entry["result"] != "WA":
                submission["status"] = "error"
        
        submission["details"].append(log_entry)
    
    submission["judge_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    if submission["score"] == total_score:
        users.increment_resolve_count(submission["user_id"])


def run_code(language_name: str, code: str, input_data: str, expected_output: str, problem: Dict) -> Dict:
    """
    Run the submission code.

    Adv3: 优先使用 Docker 沙箱执行，Docker 不可用时回退到本地执行。

    Args:
        language_name (str): The programming language used.
        code (str): The source code submitted.
        input_data (str): The input data.
        expected_output (str): The expected output.
        problem (Dict): The problem record.

    Returns:
        Dict: The execution result.
    """
    lang_config = languages.get_language(language_name)
    if not lang_config:
        return {"status": "CE", "time": 0, "memory": 0}

    time_limit = problem.get("time_limit", lang_config.get("time_limit", 1.0))
    memory_limit = problem.get("memory_limit", lang_config.get("memory_limit", 128))

    # Adv3 Docker sandbox first, fallback to local on failure
    if _SANDBOX_ENABLED and is_docker_available():
        docker_result = run_in_docker(
            code=code,
            lang_config=lang_config,
            input_data=input_data,
            expected_output=expected_output,
            time_limit=time_limit,
            memory_limit=memory_limit,
        )
        # Only use Docker result if it actually ran (not UNK from infra issues)
        if docker_result["status"] != "UNK":
            return docker_result
        # Docker failed (permission/image issue), fall through to local

    # local fallback
    return _run_code_local(code, lang_config, input_data, expected_output, time_limit, memory_limit)


def _run_code_local(code: str, lang_config: Dict, input_data: str, expected_output: str,
                   time_limit: float, memory_limit: int) -> Dict:
    """
    本地执行用户代码。

    Args:
        code (str): The source code submitted.
        lang_config (Dict): Language configuration.
        input_data (str): The input data.
        expected_output (str): The expected output.
        time_limit (float): Time limit in seconds.
        memory_limit (int): Memory limit in MB.

    Returns:
        Dict: The execution result.
    """
    result = {"status": "AC", "time": 0, "memory": 0}

    temp_file = None
    exe_file = None

    file_ext = lang_config.get("file_ext", ".py")
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix=file_ext, delete=False) as f:
            f.write(code)
            f.flush()
            temp_file = f.name
    except Exception:
        result["status"] = "CE"
        return result

    compile_cmd = lang_config.get("compile_cmd")
    if compile_cmd:
        exe_file = temp_file.replace(file_ext, "")
        compile_cmd = compile_cmd.replace("{src}", temp_file)
        compile_cmd = compile_cmd.replace("{exe}", exe_file)

        try:
            compile_result = subprocess.run(
                compile_cmd, shell=True, capture_output=True, timeout=20
            )
            if compile_result.returncode != 0:
                result["status"] = "CE"
                return result
        except Exception:
            result["status"] = "CE"
            return result

    run_cmd = lang_config.get("run_cmd")
    if not run_cmd:
        result["status"] = "CE"
        return result

    if exe_file:
        run_cmd = run_cmd.replace("{exe}", exe_file)
    else:
        run_cmd = run_cmd.replace("{src}", temp_file)

    memory_limit_kb = int(memory_limit * 1024)
    run_cmd = f"ulimit -v {memory_limit_kb}; timeout -s KILL --kill-after=0.1 {time_limit} {run_cmd}"

    try:
        start_time = time.time()
        proc = subprocess.run(
            run_cmd,
            input=input_data.encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=True,
            timeout=time_limit + 0.3,
        )
        result["time"] = round(time.time() - start_time, 2)
        output = proc.stdout.decode('utf-8')

        if proc.returncode == 0:
            if output.strip() == expected_output.strip():
                result["status"] = "AC"
            else:
                result["status"] = "WA"
        elif proc.returncode == 137:
            if result["time"] >= time_limit:
                result["status"] = "TLE"
            else:
                result["status"] = "MLE"
        else:
            result["status"] = "RE"
            result["error"] = proc.stderr.decode('utf-8')

    except subprocess.TimeoutExpired:
        result["status"] = "TLE"
    except Exception:
        result["status"] = "UNK"
    finally:
        if temp_file and os.path.exists(temp_file):
            os.unlink(temp_file)
        if exe_file and os.path.exists(exe_file):
            os.unlink(exe_file)

    return result


def get_submissions_by_filter(user_id: Optional[int] = None, problem_id: Optional[str] = None) -> Tuple[int, List[Dict]]:
    """
    Filter the submissions by specific condition.

    Args:
        user_id (Optional[int], optional): The user ID to filter by. Defaults to None.
        problem_id (Optional[str], optional): The problem ID to filter by. Defaults to None.

    Returns:
        Tuple[int, List[Dict]]: A tuple containing the count of filtered submissions and the list of filtered submissions.
    """
    all_submissions = list(submission_database.values())
    
    filtered = []
    for sub in all_submissions:
        if user_id is not None and sub["user_id"] != user_id:
            continue
        if problem_id is not None and sub["problem_id"] != problem_id:
            continue
        if sub["status"] == "success":
            filtered.append({
                "submission_id": sub["submission_id"],
                "status": sub["status"],
                "score": sub["score"],
                "counts": sub["counts"],
            })
        else:
            filtered.append({
                "submission_id": sub["submission_id"],
                "status": sub["status"],
            })
    
    filtered.sort(key=lambda x: x["submission_id"], reverse=True)
    
    return len(filtered), filtered


def rejudge_submission(submission_id: int) -> bool:
    """
    Rejudge a submission.

    Args:
        submission_id (int): The ID of the submission to rejudge.

    Returns:
        bool: True if the submission was rejudged successfully, False if the submission does not exist.
    """
    submission = submission_database.get(submission_id)
    if not submission:
        return False
    
    submission["status"] = "pending"
    submission["score"] = 0
    submission["details"] = []
    submission["judge_time"] = None
    
    judge_submission(submission_id)
    return True

def reset() -> None:
    """
    Clear all submissions from the database. Used by the system reset API.
    """
    global _submission_counter
    _submission_counter = 0
    submission_database.clear()


def import_submissions(submission_list: List[Dict]) -> int:
    """
    Import submissions from a list of submission dictionaries.
    
    Args:
        submission_list (List[Dict]): List of submission data to import.
        
    Returns:
        int: Number of submissions imported.
        
    Raises:
        HTTPException: If submission data is invalid.
    """
    global _submission_counter
    
    required_fields = ["submission_id", "problem_id", "language", "code", "user_id"]
    
    for submission in submission_list:
        # Validate required fields
        if not isinstance(submission, dict):
            error_response(400, "invalid submission data format")
        
        for field in required_fields:
            if field not in submission:
                error_response(400, f"missing field in submission data: {field}")
        
        submission_id = submission["submission_id"]
        if not isinstance(submission_id, int) or submission_id <= 0:
            error_response(400, "invalid submission_id")
        
        # Update counter if needed
        if submission_id > _submission_counter:
            _submission_counter = submission_id

        submission_database[submission_id] = submission