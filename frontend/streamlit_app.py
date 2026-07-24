"""
Streamlit 前端 - Online Judge

功能覆盖：
  - 用户登录/注册/登出 (Step4)
  - 题目浏览与详情 (Step1)
  - 代码提交与评测结果 (Step2)
  - 提交记录查询 (Step3)
  - 评测日志查看 (Step5)
  - 语言管理 (Step2)
  - 用户管理/权限变更 (Step4)
  - 题目增删/日志可见性 (Step1/Step5)
  - 系统导出/导入/重置 (Step6)

运行方式：
    1. uvicorn app.main:app --reload      # 先启动后端
    2. streamlit run frontend/streamlit_app.py
"""

import json
import time
import streamlit as st
from api_client import ApiClient

st.set_page_config(page_title="Online Judge", page_icon="🧑‍💻", layout="wide")


#  视觉样式

CUSTOM_CSS = """
<style>
    .stApp { background: linear-gradient(135deg, #f5f7fa 0%, #e9eef5 100%); }

    /* 卡片容器 */
    .oj-card {
        background: #ffffff;
        border-radius: 12px;
        padding: 1.5rem 1.75rem;
        margin: 0.5rem 0 1.2rem 0;
        box-shadow: 0 2px 10px rgba(0,0,0,0.06);
        border: 1px solid #e6e9f0;
    }
    .oj-card h3 { margin-top: 0; color: #2c3e50; }

    /* 状态徽章 */
    .oj-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 10px;
        font-size: 0.8rem;
        font-weight: 600;
        color: #fff;
    }
    .oj-badge-ac  { background: #27ae60; }
    .oj-badge-wa  { background: #e67e22; }
    .oj-badge-tle { background: #8e44ad; }
    .oj-badge-mle { background: #16a085; }
    .oj-badge-re  { background: #c0392b; }
    .oj-badge-ce  { background: #7f8c8d; }
    .oj-badge-pending { background: #2980b9; }
    .oj-badge-error   { background: #c0392b; }
    .oj-badge-unk  { background: #7f8c8d; }

    /* 题目标题 */
    .oj-problem-title {
        font-size: 1.6rem;
        font-weight: 700;
        color: #2c3e50;
        margin: 0.2rem 0;
    }

    /* 元信息 */
    .oj-meta { color: #7f8c8d; font-size: 0.9rem; }

    /* 侧边栏用户卡片 */
    .oj-user-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: #fff;
        border-radius: 10px;
        padding: 1rem;
        margin-bottom: 1rem;
    }
    .oj-user-card .oj-username { font-size: 1.1rem; font-weight: 700; }
    .oj-user-card .oj-role { font-size: 0.85rem; opacity: 0.9; }

    /* 分隔标题 */
    .oj-section-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #2c3e50;
        border-left: 4px solid #667eea;
        padding-left: 0.6rem;
        margin: 1.2rem 0 0.8rem 0;
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def card(body: str):
    """渲染一个白色卡片容器。"""
    st.markdown(f'<div class="oj-card">{body}</div>', unsafe_allow_html=True)


#  基础工具

def client() -> ApiClient:
    """获取或创建全局 ApiClient 单例。"""
    if "client" not in st.session_state:
        st.session_state.client = ApiClient()
    return st.session_state.client


def user():
    """获取当前登录用户信息。"""
    return st.session_state.get("user")


def is_admin() -> bool:
    """判断当前用户是否为管理员。"""
    u = user()
    return bool(u) and u["role"] == "admin"


def show(ok, payload, ok_msg=None) -> bool:
    """统一展示请求结果：成功可选提示，失败直接报错。"""
    if ok:
        if ok_msg:
            st.success(ok_msg)
    else:
        st.error(payload)
    return ok


# 评测状态 -> (中文, 徽章类)
STATUS_MAP = {
    "accepted":      ("SUCCESS", "oj-badge-ac"),
    "success":       ("SUCCESS", "oj-badge-ac"),
    "AC":            ("AC", "oj-badge-ac"),
    "wrong_answer":  ("ERROR", "oj-badge-wa"),
    "WA":            ("WA", "oj-badge-wa"),
    "time_limit":    ("TLE", "oj-badge-tle"),
    "TLE":           ("TLE", "oj-badge-tle"),
    "runtime_error": ("RE", "oj-badge-re"),
    "RE":            ("RE", "oj-badge-re"),
    "compile_error": ("CE", "oj-badge-ce"),
    "CE":            ("CE", "oj-badge-ce"),
    "system_error":  ("system_error", "oj-badge-error"),
    "error":         ("error", "oj-badge-error"),
    "UNK":           ("UNK", "oj-badge-unk"),
    "MLE":           ("MLE", "oj-badge-mle"),
    "pending":       ("PENDING", "oj-badge-pending"),
}


def status_badge(status: str) -> str:
    """返回状态徽章 HTML。"""
    label, cls = STATUS_MAP.get(status, (status, "oj-badge-pending"))
    return f'<span class="oj-badge {cls}">{label}</span>'


def status_text(status: str) -> str:
    """返回状态的中文文本。"""
    return STATUS_MAP.get(status, (status, ""))[0]


def infer_status(data: dict) -> str:
    """从评测日志数据推断状态。"""
    details = data.get("details", [])
    score = data.get("score", 0)
    counts = data.get("counts", 0)
    if not details:
        return "pending"
    if score == counts and counts > 0:
        return "accepted"
    has_error = any(d.get("result") not in ("AC",) for d in details)
    return "wrong_answer" if has_error else "accepted"


#  登录 / 注册

def page_login():
    """登录/注册页面。"""
    st.markdown(
        '<h1 style="text-align:center;color:#2c3e50;">🧑‍💻 Online Judge</h1>'
        '<p style="text-align:center;color:#7f8c8d;">在线评测系统 · 提交代码，即时评测</p>',
        unsafe_allow_html=True,
    )
    tab_login, tab_register = st.tabs(["🔐 登录", "✨ 注册"])

    with tab_login:
        with st.form("login", clear_on_submit=False):
            u = st.text_input("用户名", placeholder="请输入用户名")
            p = st.text_input("密码", type="password", placeholder="请输入密码")
            if st.form_submit_button("登录", use_container_width=True, type="primary"):
                if not u or not p:
                    st.warning("请填写用户名和密码")
                else:
                    ok, data = client().login(u, p)
                    if show(ok, data):
                        st.session_state.user = data
                        st.rerun()

    with tab_register:
        with st.form("register", clear_on_submit=False):
            u = st.text_input("用户名", placeholder="3-40 个字符")
            p = st.text_input("密码", type="password", placeholder="至少 6 位")
            if st.form_submit_button("注册", use_container_width=True):
                if not u or not p:
                    st.warning("请填写用户名和密码")
                elif len(u) < 3 or len(u) > 40:
                    st.warning("用户名长度需在 3-40 之间")
                elif len(p) < 6:
                    st.warning("密码至少 6 位")
                else:
                    ok, data = client().register(u, p)
                    show(ok, data, "🎉 注册成功，请切换到登录页")


#  侧边栏导航

def sidebar() -> str:
    """渲染侧边栏并返回当前选中的页面。"""
    u = user()
    with st.sidebar:
        role_label = {"admin": "管理员", "user": "普通用户", "banned": "已封禁"}.get(
            u["role"], u["role"]
        )
        st.markdown(
            f'<div class="oj-user-card">'
            f'<div class="oj-username">👤 {u["username"]}</div>'
            f'<div class="oj-role">身份：{role_label}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        pages = ["📚 题目列表", "📝 我的提交"]
        if is_admin():
            pages += [
                "🛠️ 题目管理",
                "👥 用户管理",
                "🔧 语言管理",
                "📋 访问日志",
                "⚙️ 系统管理",
            ]
        page = st.radio("导航", pages, label_visibility="collapsed")
        st.divider()
        if st.button("🚪 退出登录", use_container_width=True):
            client().logout()
            st.session_state.user = None
            st.rerun()
    return page


#  题目列表 & 详情

def page_problems():
    """题目列表与详情页面。"""
    ok, problems = client().get_problems()
    if not show(ok, problems):
        return
    if not problems:
        st.info("📭 暂无题目")
        return

    st.markdown('<div class="oj-section-title">选择题目</div>', unsafe_allow_html=True)
    options = {p["id"]: f"{p['id']} - {p['title']}" for p in problems}
    pid = st.selectbox(
        "题目", options, format_func=lambda x: options[x], label_visibility="collapsed"
    )

    ok, problem = client().get_problem(pid)
    if not show(ok, problem):
        return

    # 题目详情卡片
    meta_parts = []
    if problem.get("time_limit"):
        meta_parts.append(f"⏱ {problem['time_limit']}s")
    if problem.get("memory_limit"):
        meta_parts.append(f"💾 {problem['memory_limit']}MB")
    if problem.get("difficulty"):
        meta_parts.append(f"📊 {problem['difficulty']}")
    if problem.get("tags"):
        meta_parts.append("🏷 " + " / ".join(problem["tags"]))
    meta_html = " · ".join(meta_parts)

    body = (
        f'<div class="oj-problem-title">{problem["title"]}</div>'
        f'<div class="oj-meta">ID: {problem["id"]}'
        + (f" · {meta_html}" if meta_html else "")
        + "</div>"
    )
    card(body)

    st.markdown(problem["description"])

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**📥 输入说明**")
        st.caption(problem["input_description"])
    with c2:
        st.markdown("**📤 输出说明**")
        st.caption(problem["output_description"])
    if problem.get("constraints"):
        st.markdown(f"**📏 数据范围**：{problem['constraints']}")

    for i, s in enumerate(problem.get("samples", []), 1):
        st.markdown(f"**样例 {i}**")
        c1, c2 = st.columns(2)
        c1.text_area(f"样例输入 {i}", s["input"], height=80, key=f"si{pid}{i}")
        c2.text_area(f"样例输出 {i}", s["output"], height=80, key=f"so{pid}{i}")

    st.divider()
    submit_box(pid)

    if is_admin():
        st.divider()
        admin_problem_box(pid, problem)


def submit_box(pid: str):
    """代码提交表单与评测结果展示。"""
    st.markdown('<div class="oj-section-title">✍️ 提交代码</div>', unsafe_allow_html=True)
    ok, langs = client().get_languages()
    lang_list = langs["name"] if (ok and langs and "name" in langs) else ["python"]
    if not lang_list:
        lang_list = ["python"]

    with st.form(f"submit_{pid}"):
        lang = st.selectbox("语言", lang_list)
        code = st.text_area("代码", height=240, placeholder="在此粘贴你的代码…")
        c1, c2 = st.columns([1, 5])
        submitted = c1.form_submit_button("🚀 提交", type="primary")
        if submitted:
            if not code.strip():
                c2.warning("代码不能为空")
            else:
                ok, data = client().submit_solution(pid, lang, code)
                if show(ok, data):
                    sid = data["submission_id"]
                    st.session_state["last_sub"] = sid
                    st.session_state["last_sub_problem"] = pid
                    st.success(f"✅ 提交成功，submission_id = {sid}")
                    st.rerun()

    sub_id = st.session_state.get("last_sub")
    if sub_id:
        result_box(sub_id)


def result_box(sub_id: int):
    """评测结果展示与轮询。"""
    st.markdown('<div class="oj-section-title">📊 评测结果</div>', unsafe_allow_html=True)
    st.caption(f"submission_id = {sub_id}")

    c1, c2, c3 = st.columns(3)
    refresh = c1.button("🔄 刷新结果", key=f"r{sub_id}", use_container_width=True)
    auto = c2.button("⏳ 自动轮询", key=f"p{sub_id}", use_container_width=True)
    view_log = c3.button("📜 查看详细日志", key=f"l{sub_id}", use_container_width=True)

    if refresh or auto:
        if auto:
            placeholder = st.empty()
            for _ in range(10):
                ok, data = client().get_submission_log(sub_id)
                if ok:
                    status = infer_status(data)
                    score = data.get("score", 0)
                    counts = data.get("counts", 0)
                    placeholder.markdown(
                        f'{status_badge(status)} &nbsp; 得分 **{score} / {counts}**',
                        unsafe_allow_html=True,
                    )
                    if status != "pending":
                        break
                time.sleep(1.5)
        else:
            ok, data = client().get_submission_log(sub_id)
            if show(ok, data):
                status = infer_status(data)
                score = data.get("score", 0)
                counts = data.get("counts", 0)
                st.markdown(
                    f'{status_badge(status)} &nbsp; 得分 **{score} / {counts}**',
                    unsafe_allow_html=True,
                )
                if counts:
                    st.progress(min(score / counts, 1.0) if counts else 0)

    if view_log:
        ok, data = client().get_submission_log(sub_id)
        if show(ok, data):
            render_log_details(data)


def render_log_details(data: dict):
    """以表格形式展示评测详细日志。"""
    details = data.get("details", [])
    score = data.get("score", 0)
    counts = data.get("counts", 0)
    st.markdown(f"**总分**：{score} / {counts}")
    if not details:
        st.info("暂无详细日志（可能仍在评测中）")
        return
    rows = []
    for d in details:
        rows.append({
            "测试点": d.get("id"),
            "结果": status_text(d.get("result", "")),
            "耗时(s)": d.get("time", 0),
            "内存(KB)": d.get("memory", 0),
        })
    st.table(rows)


def admin_problem_box(pid: str, problem: dict):
    """管理员题目操作区。"""
    st.markdown('<div class="oj-section-title">🛠️ 管理员操作</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🗑️ 删除该题目", use_container_width=True):
            ok, data = client().delete_problem(pid)
            if show(ok, data, "删除成功"):
                st.rerun()
    with c2:
        cur = problem.get("public_cases", False)
        visible = st.checkbox("公开测试点日志", value=cur)
        if visible != cur:
            client().update_log_visibility(pid, visible)
            st.success("已更新日志可见性")



#  我的提交

def page_my_submissions():
    """我的提交记录页面。"""
    st.markdown('<div class="oj-section-title">📝 我的提交记录</div>', unsafe_allow_html=True)
    pid_filter = st.text_input("按题目 ID 过滤（可选）", placeholder="留空查看全部")
    ok, data = client().get_submissions(
        user_id=user()["user_id"], problem_id=pid_filter or None
    )
    if not show(ok, data):
        return

    subs = data["submissions"]
    if not subs:
        st.info("📭 暂无提交记录")
        return

    st.caption(f"共 {data['total']} 条记录")
    for s in subs:
        sid = s["submission_id"]
        status = s.get("status", "pending")
        score = s.get("score")
        counts = s.get("counts")
        score_str = f" · {score}/{counts}" if score is not None else ""
        header = f"#{sid} {status_badge(status)}{score_str}"
        with st.expander(header):
            if score is not None:
                st.markdown(f"**得分**：{score} / {counts}")
                if counts:
                    st.progress(min(score / counts, 1.0))
            c1, c2 = st.columns(2)
            with c1:
                if st.button("📜 查看详细日志", key=f"mylog{sid}"):
                    ok, log = client().get_submission_log(sid)
                    if show(ok, log):
                        render_log_details(log)
            with c2:
                if is_admin() and st.button("🔄 重新评测", key=f"rejudge{sid}"):
                    ok2, msg = client().rejudge_submission(sid)
                    show(ok2, msg, "已触发重新评测")



#  管理员：题目管理

def page_problem_admin():
    """管理员题目管理页面。"""
    st.markdown('<div class="oj-section-title">➕ 新增题目</div>', unsafe_allow_html=True)

    # 动态测试点数量（session_state 持久化）
    if "tc_count" not in st.session_state:
        st.session_state.tc_count = 1

    c1, c2 = st.columns(2)
    pid = c1.text_input("题目 ID *")
    title = c2.text_input("标题 *")
    desc = st.text_area("描述 *", height=120)
    c1, c2 = st.columns(2)
    in_desc = c1.text_input("输入说明 *")
    out_desc = c2.text_input("输出说明 *")
    constraints = st.text_input("数据范围 *")

    st.markdown("**样例**（至少一组）")
    c1, c2 = st.columns(2)
    sample_in = c1.text_area("样例输入", height=70)
    sample_out = c2.text_area("样例输出", height=70)

    # 动态测试点列表：每组独立输入/输出框，可增删
    st.markdown("**测试点**（每组包含输入与预期输出）")
    for i in range(st.session_state.tc_count):
        st.markdown(f"**测试点 {i + 1}**")
        c1, c2, c3 = st.columns([5, 5, 1])
        c1.text_area("输入", height=80, key=f"tc_in_{i}", label_visibility="collapsed",
                     placeholder="输入数据…")
        c2.text_area("输出", height=80, key=f"tc_out_{i}", label_visibility="collapsed",
                     placeholder="预期输出…")
        if c3.button("🗑️", key=f"tc_del_{i}", help="删除此测试点", use_container_width=True):
            if st.session_state.tc_count > 1:
                # 将后续测试点数据前移一位
                for j in range(i, st.session_state.tc_count - 1):
                    st.session_state[f"tc_in_{j}"] = st.session_state.get(f"tc_in_{j + 1}", "")
                    st.session_state[f"tc_out_{j}"] = st.session_state.get(f"tc_out_{j + 1}", "")
                # 删除最后一个多余 key
                del st.session_state[f"tc_in_{st.session_state.tc_count - 1}"]
                del st.session_state[f"tc_out_{st.session_state.tc_count - 1}"]
                st.session_state.tc_count -= 1
                st.rerun()

    if st.button("➕ 添加测试点", use_container_width=True):
        st.session_state.tc_count += 1
        st.rerun()

    c1, c2, c3, c4 = st.columns(4)
    tl = c1.number_input("时间限制(s)", value=1.0, min_value=0.1, step=0.1)
    ml = c2.number_input("内存限制(MB)", value=128, min_value=16, step=16)
    difficulty = c3.text_input("难度（可选）")
    tags = c4.text_input("标签（逗号分隔，可选）")

    if st.button("创建", use_container_width=True, type="primary"):
        if not (pid and title and desc and in_desc and out_desc and constraints):
            st.error("请填写所有必填项（*）")
        else:
            # 从 session_state 收集测试点数据
            testcases = []
            for i in range(st.session_state.tc_count):
                ti = st.session_state.get(f"tc_in_{i}", "")
                to = st.session_state.get(f"tc_out_{i}", "")
                if ti.strip() or to.strip():
                    testcases.append({"input": ti, "output": to})
            if not testcases:
                testcases = [{"input": "", "output": ""}]

            problem = {
                "id": pid,
                "title": title,
                "description": desc,
                "input_description": in_desc,
                "output_description": out_desc,
                "samples": [{"input": sample_in, "output": sample_out}],
                "testcases": testcases,
                "constraints": constraints,
                "time_limit": tl,
                "memory_limit": ml,
                "difficulty": difficulty,
                "tags": [t.strip() for t in tags.split(",") if t.strip()] if tags else [],
            }
            ok, data = client().create_problem(problem)
            if show(ok, data, "🎉 创建成功"):
                st.session_state.tc_count = 1
                st.rerun()

    st.divider()
    st.markdown('<div class="oj-section-title">📋 现有题目</div>', unsafe_allow_html=True)
    ok, problems = client().get_problems()
    if show(ok, problems):
        if problems:
            st.table(problems)
        else:
            st.info("暂无题目")


#  管理员：用户管理

def page_user_admin():
    """管理员用户管理页面。"""
    st.markdown('<div class="oj-section-title">👥 用户列表</div>', unsafe_allow_html=True)
    ok, data = client().get_users()
    if show(ok, data):
        st.caption(f"共 {data['total']} 名用户")
        for u in data["users"]:
            role_badge = {
                "admin": "🛡️ 管理员", "user": "👤 用户", "banned": "🚫 已封禁"
            }.get(u["role"], u["role"])
            header = f"{u['username']} (ID={u['user_id']}) · {role_badge}"
            with st.expander(header):
                c1, c2, c3 = st.columns(3)
                c1.metric("提交数", u.get("submit_count", 0))
                c2.metric("通过数", u.get("resolve_count", 0))
                c3.metric("加入时间", u.get("join_time", "-"))
                roles = ["user", "admin", "banned"]
                new_role = st.selectbox(
                    "角色", roles,
                    index=roles.index(u["role"]),
                    key=f"role{u['user_id']}",
                )
                if st.button("更新角色", key=f"upd{u['user_id']}"):
                    ok2, data2 = client().update_user_role(u["user_id"], new_role)
                    if show(ok2, data2, "更新成功"):
                        st.rerun()

    st.divider()
    st.markdown('<div class="oj-section-title">➕ 创建管理员账户</div>', unsafe_allow_html=True)
    with st.form("new_admin"):
        c1, c2 = st.columns(2)
        u = c1.text_input("用户名")
        p = c2.text_input("密码", type="password")
        if st.form_submit_button("创建管理员", use_container_width=True, type="primary"):
            if not u or not p:
                st.warning("请填写用户名和密码")
            elif len(u) < 3 or len(u) > 40:
                st.warning("用户名长度需在 3-40 之间")
            elif len(p) < 6:
                st.warning("密码至少 6 位")
            else:
                ok, data = client().create_admin(u, p)
                if show(ok, data, "🎉 创建成功"):
                    st.rerun()


#  管理员：语言管理

def page_language_admin():
    """管理员语言管理页面。"""
    st.markdown('<div class="oj-section-title">🔧 支持的语言</div>', unsafe_allow_html=True)
    ok, data = client().get_languages()
    if show(ok, data):
        lang_list = data.get("name", []) if data else []
        if lang_list:
            st.table([{"语言名称": name} for name in lang_list])
        else:
            st.info("暂无注册语言")

    st.divider()
    st.markdown('<div class="oj-section-title">➕ 注册新语言</div>', unsafe_allow_html=True)
    with st.form("new_language"):
        c1, c2 = st.columns(2)
        name = c1.text_input("语言名称 *", placeholder="如 python, c, cpp")
        file_ext = c2.text_input("文件扩展名 *", placeholder="如 .py, .c, .cpp")
        run_cmd = st.text_input("运行命令 *", placeholder="如 python3 {src}")
        compile_cmd = st.text_input("编译命令（可选）", placeholder="如 gcc {src} -o {exe}")
        c1, c2 = st.columns(2)
        tl = c1.number_input("时间限制(s)", value=1.0, min_value=0.1, step=0.1)
        ml = c2.number_input("内存限制(MB)", value=128, min_value=16, step=16)

        if st.form_submit_button("注册", use_container_width=True, type="primary"):
            if not (name and file_ext and run_cmd):
                st.error("请填写所有必填项（*）")
            else:
                ok, data = client().create_language(
                    name=name,
                    file_ext=file_ext,
                    run_cmd=run_cmd,
                    compile_cmd=compile_cmd or None,
                    time_limit=tl,
                    memory_limit=ml,
                )
                if show(ok, data, "🎉 注册成功"):
                    st.rerun()


#  管理员：访问日志

def page_logs_admin():
    """管理员访问日志页面。"""
    st.markdown('<div class="oj-section-title">📋 访问日志</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    uid_str = c1.text_input("按用户 ID 过滤（可选）")
    pid = c2.text_input("按题目 ID 过滤（可选）")
    uid = int(uid_str) if uid_str.strip().isdigit() else None

    ok, data = client().get_access_logs(user_id=uid, problem_id=pid or None)
    if show(ok, data):
        st.caption(f"共 {data['total']} 条记录")
        if data["logs"]:
            st.table(data["logs"])
        else:
            st.info("📭 暂无日志")


#  管理员：系统管理

def page_system_admin():
    """管理员系统管理页面。"""
    # 导出
    st.markdown('<div class="oj-section-title">📤 导出系统数据</div>', unsafe_allow_html=True)
    st.caption("导出包含用户、题目、提交记录的 JSON 数据，可用于备份。")
    if st.button("导出系统数据", use_container_width=True, type="primary"):
        ok, data = client().export_system()
        if show(ok, data):
            st.download_button(
                label="💾 下载 JSON 文件",
                data=json.dumps(data, ensure_ascii=False, indent=2),
                file_name="oj_export.json",
                mime="application/json",
                use_container_width=True,
            )

    # 导入
    st.divider()
    st.markdown('<div class="oj-section-title">📥 导入系统数据</div>', unsafe_allow_html=True)
    st.caption("从 JSON 文件导入用户、题目、提交记录。")
    uploaded = st.file_uploader("选择 JSON 文件", type=["json"])
    if uploaded is not None:
        if st.button("导入数据", use_container_width=True, type="primary"):
            file_bytes = uploaded.read()
            ok, msg = client().import_system_file(file_bytes, uploaded.name)
            if show(ok, msg, "🎉 导入成功"):
                st.rerun()

    # 重置
    st.divider()
    st.markdown('<div class="oj-section-title">⚠️ 危险操作</div>', unsafe_allow_html=True)
    st.warning("重置将清空题目/用户/提交记录（保留默认管理员），不可恢复！")
    confirm = st.text_input("输入 '确认重置' 以继续", placeholder="确认重置")
    if st.button("⚠️ 重置系统", type="primary", use_container_width=True):
        if confirm != "确认重置":
            st.error("请输入正确的确认文本")
        else:
            ok, data = client().reset_system()
            if show(ok, data, "系统已重置"):
                st.session_state.user = None
                st.rerun()


#  主入口

PAGES = {
    "📚 题目列表": page_problems,
    "📝 我的提交": page_my_submissions,
    "🛠️ 题目管理": page_problem_admin,
    "👥 用户管理": page_user_admin,
    "🔧 语言管理": page_language_admin,
    "📋 访问日志": page_logs_admin,
    "⚙️ 系统管理": page_system_admin,
}


def main():
    if not user():
        page_login()
        return

    page = sidebar()
    st.header(page)
    PAGES[page]()


if __name__ == "__main__":
    main()