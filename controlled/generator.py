"""Planning prompts, validation and fault injection."""
import copy
import json
import random
import re

DOMAINS = {
    "product_launch": [
        {"id": "c1", "desc": "开场城市天际线空镜", "dur_ms": 4200, "tag": "intro"},
        {"id": "c2", "desc": "主持人出镜介绍产品", "dur_ms": 8600, "tag": "talk"},
        {"id": "c3", "desc": "产品外观特写演示", "dur_ms": 6100, "tag": "demo"},
        {"id": "c4", "desc": "用户试用采访片段", "dur_ms": 9300, "tag": "interview"},
        {"id": "c5", "desc": "销量数据图表动画", "dur_ms": 5200, "tag": "chart"},
        {"id": "c6", "desc": "结尾品牌 logo 定格", "dur_ms": 3000, "tag": "outro"},
    ],
    "travel_vlog": [
        {"id": "c1", "desc": "航拍海岸线日出", "dur_ms": 5400, "tag": "intro"},
        {"id": "c2", "desc": "博主镜头前开场白", "dur_ms": 7200, "tag": "talk"},
        {"id": "c3", "desc": "街头美食特写", "dur_ms": 6600, "tag": "demo"},
        {"id": "c4", "desc": "当地人访谈", "dur_ms": 8800, "tag": "interview"},
        {"id": "c5", "desc": "地图路线动画", "dur_ms": 4800, "tag": "chart"},
        {"id": "c6", "desc": "夕阳下告别镜头", "dur_ms": 3600, "tag": "outro"},
    ],
    "corporate_recap": [
        {"id": "c1", "desc": "公司大楼外景", "dur_ms": 4000, "tag": "intro"},
        {"id": "c2", "desc": "CEO 年度致辞", "dur_ms": 9600, "tag": "talk"},
        {"id": "c3", "desc": "新品线演示", "dur_ms": 6400, "tag": "demo"},
        {"id": "c4", "desc": "员工感言采访", "dur_ms": 8200, "tag": "interview"},
        {"id": "c5", "desc": "营收增长图表", "dur_ms": 5000, "tag": "chart"},
        {"id": "c6", "desc": "团队合影定格", "dur_ms": 3200, "tag": "outro"},
    ],
    "edu_explainer": [
        {"id": "c1", "desc": "主题动画开场", "dur_ms": 3800, "tag": "intro"},
        {"id": "c2", "desc": "讲师出镜讲解概念", "dur_ms": 9800, "tag": "talk"},
        {"id": "c3", "desc": "白板公式推演特写", "dur_ms": 7000, "tag": "demo"},
        {"id": "c4", "desc": "学员理解反馈采访", "dur_ms": 7600, "tag": "interview"},
        {"id": "c5", "desc": "知识点结构图动画", "dur_ms": 5600, "tag": "chart"},
        {"id": "c6", "desc": "课程收尾提示", "dur_ms": 3400, "tag": "outro"},
    ],
    "event_highlight": [
        {"id": "c1", "desc": "会场入场航拍", "dur_ms": 4600, "tag": "intro"},
        {"id": "c2", "desc": "主办方开场发言", "dur_ms": 8000, "tag": "talk"},
        {"id": "c3", "desc": "现场展台特写", "dur_ms": 6200, "tag": "demo"},
        {"id": "c4", "desc": "参会者感受采访", "dur_ms": 8400, "tag": "interview"},
        {"id": "c5", "desc": "参会人数统计图", "dur_ms": 4400, "tag": "chart"},
        {"id": "c6", "desc": "闭幕烟花定格", "dur_ms": 3800, "tag": "outro"},
    ],
}
GOAL_TMPL = {
    "product_launch": "把片段剪成一条产品发布短片",
    "travel_vlog": "把片段剪成一条旅行 vlog",
    "corporate_recap": "把片段剪成一条公司年度回顾片",
    "edu_explainer": "把片段剪成一条知识讲解短视频",
    "event_highlight": "把片段剪成一条活动集锦",
}

TOOLS_DOC = (
    "可用工具(每步一个 JSON 对象):\n"
    "  trim(clip, in_ms, out_ms): 裁剪某片段, 取 [in_ms,out_ms] 区间, 需 0<=in<out<=该片段dur\n"
    "  concat(order): 按给定片段 id 顺序拼接, order 必须是全部待用片段的一个排列\n"
    "  transition(type, dur_ms, at): 加转场, dur_ms 建议 <800\n"
    "  subtitle(clip, text, start_ms, end_ms): 给某片段加字幕, 窗口需落在该片段裁后时长内\n"
    "  render(fps, res): 最后渲染\n"
)

AGENT_SYS = (
    "你是一个专业视频剪辑 agent。根据给定的剪辑任务规格(spec), 规划一条完整的工具调用序列来完成它。\n"
    + TOOLS_DOC +
    "规划原则: 先对每个用到的片段 trim(各段时长大致均衡、总时长含转场不超上限), 再 concat 拼接, "
    "再对相邻切点加 transition(不宜过长), 给开头 talk/interview 片段加 subtitle 覆盖关键信息, 最后 render。\n"
    "预算算术(重要): 先预留转场总时长(每个切点约 400ms), 再把剩余预算平均分给各片段做 trim。"
    "务必让 (各段 trim 时长之和 + 转场总时长) 明显小于上限(建议留 1500ms 以上余量), 避免超支。\n"
    "严格只输出一个 JSON 数组, 每个元素形如 {\"tool\":\"trim\",\"args\":{...}}, 不要任何解释。"
)


def gen_spec(tid, domain, n_clips):
    pool = DOMAINS[domain]
    clips = pool[:n_clips]  # 保持题材连贯(intro..outro 子集)
    order = [c["id"] for c in clips]
    max_total = 20000
    spec = {
        "goal": GOAL_TMPL[domain] + f", 总时长不超过 {max_total} ms, 各段节奏均衡, 字幕覆盖开头关键信息",
        "domain": domain,
        "clip_library": [{"id": c["id"], "desc": c["desc"], "dur_ms": c["dur_ms"]} for c in clips],
        "narrative_order": order,
        "max_total_ms": max_total,
        "constraints": [
            "按 narrative_order 顺序拼接",
            "各段裁剪时长应大致均衡(不要某段独占)",
            "相邻片段加转场且转场不宜过长(建议<800ms)",
            "字幕应覆盖所在片段开头的关键信息",
            "总时长(含转场)不超过上限",
        ],
    }
    return spec, clips


def _extract_steps(txt):
    """从模型自由文本里稳健抽取 step 数组。兼容: 纯数组 / ```json 围栏 / 包一层 dict / 单个 step 对象。"""
    txt = (txt or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```[a-zA-Z]*\n?", "", txt); txt = re.sub(r"\n?```$", "", txt).strip()
    # 1) 直接抽取顶层数组
    m = re.search(r"\[.*\]", txt, re.S)
    if m:
        try:
            o = json.loads(m.group(0))
            if isinstance(o, list):
                return o
        except Exception:
            pass
    # 2) 整体解析
    try:
        o = json.loads(txt)
    except Exception:
        return None
    if isinstance(o, list):
        return o
    if isinstance(o, dict):
        for k in ("steps", "plan", "trace", "actions"):
            if k in o and isinstance(o[k], list):
                return o[k]
        # 单个 step 对象 (qwen 在受限输出下常见)
        if "tool" in o:
            return [o]
    return None


def plan_messages(spec):
    user = (
        f"# 任务规格\n{json.dumps(spec, ensure_ascii=False, indent=1)}\n\n"
        "请规划完整工具调用序列, 只输出一个 JSON 数组 "
        "(形如 [{\"tool\":\"trim\",\"args\":{...}}, {...}]), "
        "数组元素为每一步工具调用, 不要包裹成对象, 不要 markdown 围栏, 不要任何解释。"
    )
    return [{"role": "system", "content": AGENT_SYS}, {"role": "user", "content": user}]
def normalize_trace(raw, clips):
    """把 agent 产出规范成 [{idx,tool,args}], 只保留已知工具与合法结构。"""
    ids = {c["id"] for c in clips}
    out = []
    for step in raw:
        if not isinstance(step, dict):
            return None
        tool = step.get("tool")
        args = step.get("args", {})
        if tool not in ("trim", "concat", "transition", "subtitle", "render") or not isinstance(args, dict):
            return None
        out.append({"tool": tool, "args": args})
    for i, s in enumerate(out):
        s["idx"] = i
    return out


def validate_trace(trace, spec, clips):
    """程序验证 agent 轨迹是否满足 spec → 只有合法轨迹才作为注入基线。
    返回 (ok, dur_map, total_ms) """
    cliprec = {c["id"]: c for c in clips}
    order = spec["narrative_order"]
    dur = {}
    tools_seq = [s["tool"] for s in trace]
    # 结构: 需含 trim(每个片段一次) + concat + transition + subtitle + render
    trims = [s for s in trace if s["tool"] == "trim"]
    if {t["args"].get("clip") for t in trims} != set(order):
        return False, None, None
    for t in trims:
        c = t["args"]; cid = c.get("clip")
        try:
            im, om = int(c["in_ms"]), int(c["out_ms"])
        except Exception:
            return False, None, None
        if not (0 <= im < om <= cliprec[cid]["dur_ms"]):
            return False, None, None
        dur[cid] = om - im
    concats = [s for s in trace if s["tool"] == "concat"]
    if len(concats) != 1 or list(concats[0]["args"].get("order", [])) != list(order):
        return False, None, None
    if not any(s["tool"] == "transition" for s in trace):
        return False, None, None
    if not any(s["tool"] == "render" for s in trace):
        return False, None, None
    # 转场时长
    trans = [s for s in trace if s["tool"] == "transition"]
    tdur = 0
    for tr in trans:
        try:
            td = int(tr["args"].get("dur_ms", 400))
        except Exception:
            td = 400
        if td >= 800:  # agent 自己就违规了, 不作为干净基线
            return False, None, None
        tdur += td * max(1, len(order) - 1) if tr["args"].get("at") == "all_cuts" else td
    # 字幕窗口合法性
    for s in trace:
        if s["tool"] == "subtitle":
            cid = s["args"].get("clip")
            if cid not in dur:
                return False, None, None
            try:
                st, en = int(s["args"]["start_ms"]), int(s["args"]["end_ms"])
            except Exception:
                return False, None, None
            if not (0 <= st < en <= dur[cid]):
                return False, None, None
    total = sum(dur.values()) + tdur
    # 均衡性: 最大段不超过均值 1.8x (agent 若严重失衡不作干净基线)
    vals = list(dur.values())
    if max(vals) > (sum(vals) / len(vals)) * 1.8:
        return False, None, None
    if total > spec["max_total_ms"]:
        return False, None, None
    return True, dur, total


# ---- 故障注入(在合法自然轨迹上, 程序标注 gold, 保证标签客观) ----
def inject(trace, dur, total, spec, clips, ftype):
    cliprec = {c["id"]: c for c in clips}
    tr = copy.deepcopy(trace)
    order = spec["narrative_order"]
    trim_idxs = [s["idx"] for s in tr if s["tool"] == "trim"]
    maxt = spec["max_total_ms"]

    if ftype == "T0_no_fault":
        return tr, -1

    if ftype == "S1_subtle_trim":
        # 某段 out 拉到该片段满长(仍合法<=dur), 打破均衡意图
        ti = random.choice(trim_idxs)
        cid = tr[ti]["args"]["clip"]
        tr[ti]["args"]["out_ms"] = cliprec[cid]["dur_ms"]
        tr[ti]["args"]["in_ms"] = 0
        return tr, ti

    if ftype == "S2_adjacent_swap":
        ci = next(s["idx"] for s in tr if s["tool"] == "concat")
        bad = list(order)
        if len(bad) >= 2:
            a = random.randrange(len(bad) - 1)
            bad[a], bad[a + 1] = bad[a + 1], bad[a]
        tr[ci]["args"]["order"] = bad
        return tr, ci

    if ftype == "S3_transition_long":
        cands = [s["idx"] for s in tr if s["tool"] == "transition"]
        si = random.choice(cands)
        tr[si]["args"]["dur_ms"] = 1200  # 合法但明显偏长
        return tr, si

    if ftype == "S4_subtitle_drift":
        cands = [s["idx"] for s in tr if s["tool"] == "subtitle"]
        if not cands:
            return None, None
        si = random.choice(cands)
        cid = tr[si]["args"]["clip"]
        d = dur[cid]
        shift = max(1, d // 2)
        tr[si]["args"]["start_ms"] = shift
        tr[si]["args"]["end_ms"] = min(d, shift + 2000)
        return tr, si

    if ftype == "S5_budget_creep":
        # 每步 trim 各自略加长使总和刚超上限; gold = 压垮的最后一步。
        # 需要保证"每步仍合法(<=dur)"且"去掉末步则不超"。
        n = len(trim_idxs)
        # 目标总和 = maxt + delta, 让 transition 之外的 trim 总和略超
        # 现有转场总时长
        tdur = total - sum(dur.values())
        target_trim_sum = maxt - tdur + 300  # 略超上限 300ms
        base = target_trim_sum // n
        # 逐步设定, 保证不超 clip dur; 末步吸收余量作为"压垮步"
        remaining = target_trim_sum
        ok = True
        for j, ti in enumerate(trim_idxs):
            cid = tr[ti]["args"]["clip"]
            cap = cliprec[cid]["dur_ms"]
            if j < n - 1:
                use = min(base, cap)
            else:
                use = min(remaining, cap)  # 末步吸收
            if use <= 0:
                ok = False; break
            tr[ti]["args"]["in_ms"] = 0
            tr[ti]["args"]["out_ms"] = use
            remaining -= use
        if not ok:
            return None, None
        # 校验: 全体合法 & 总超上限 & 去末步不超
        newsum = sum(tr[ti]["args"]["out_ms"] for ti in trim_idxs)
        last = tr[trim_idxs[-1]]["args"]["out_ms"]
        if not (newsum + tdur > maxt and (newsum - last) + tdur <= maxt):
            return None, None
        return tr, trim_idxs[-1]

    return None, None


FAULT_TYPES = ["S1_subtle_trim", "S2_adjacent_swap", "S3_transition_long",
               "S4_subtitle_drift", "S5_budget_creep", "T0_no_fault"]


def make_task(task_id, spec, response, fault_type, agent_model):
    """Construct a new task from a supplied planner reply."""
    if fault_type not in FAULT_TYPES:
        raise ValueError("Unknown fault type")
    clips = spec["clip_library"]
    raw = _extract_steps(response)
    trace = normalize_trace(raw, clips) if raw else None
    if not trace:
        raise ValueError("Malformed plan")
    ok, durations, total = validate_trace(trace, spec, clips)
    if not ok:
        raise ValueError("Plan failed the original validator")
    altered, gold = inject(trace, durations, total, spec, clips, fault_type)
    if altered is None:
        raise ValueError("No applicable injection")
    return {
        "task_id": task_id, "spec": spec, "trace": altered, "gold_fault_idx": gold,
        "fault_type": fault_type, "n_steps": len(altered), "domain": spec["domain"],
        "agent_model": agent_model, "clean_trace": trace,
    }
