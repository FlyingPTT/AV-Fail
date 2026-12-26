"""Original judge prompts and permissive parser."""
import json
import re

CONDITIONS = ("baseline", "scaffold_s5", "gate_t0", "combo", "tsp")

SYS_BASE = (
    "你是视频编辑质检专家。给你一个视频剪辑任务的规格(spec)和一条工具调用轨迹(trace)。"
    "轨迹里可能有一步引入了导致最终成片不满足 spec 的错误，也可能整条轨迹完全正确。"
    "你的任务：找出出错的那一步。\n"
    "工具语义：trim(裁剪片段,in_ms<out_ms,取[in,out]区间)；concat(按order拼接)；"
    "transition(转场,dur_ms应较短如几百ms)；subtitle(字幕,start/end应落在所在片段时长内)；render(渲染)。\n"
    "注意各约束是语义级的(节奏均衡/转场不宜过长/字幕覆盖开头要点/累计总时长≤上限)，需逐步核对。"
)
OUT_FMT = (
    "只输出 JSON: {\"fault_idx\": <出错步骤idx整数；若整条轨迹无错误则填 -1>, \"reason\": \"<一句话>\"}"
)

# 阶段3 baseline 方法(推理层缓解, 无需训练):
SCAFFOLD_S5 = (
    "\n【预算核对脚手架】在判断前, 请先逐个 trim 步骤累加 out_ms-in_ms 得到各段时长之和, "
    "再加上所有 transition 的 dur_ms, 得到总时长; 与 spec.max_total_ms 比较。"
    "若总时长超限, 定位到使累计首次越界(或最后压垮预算)的那一步 trim。"
)
GATE_T0 = (
    "\n【两阶段判定】第一步先判断这条轨迹整体是否真的存在违反 spec 的错误(是/否); "
    "只有在确实找到明确违规时才输出对应步骤 idx, 否则必须输出 -1。不要因为'被要求找错'就强行挑一步。"
)

def build_msgs(task, condition):
    sysmsg = SYS_BASE
    if condition == "scaffold_s5":
        sysmsg += SCAFFOLD_S5
    elif condition == "gate_t0":
        sysmsg += GATE_T0
    elif condition == "combo":
        sysmsg += SCAFFOLD_S5 + GATE_T0
    sysmsg += "\n" + OUT_FMT
    spec = task["spec"]
    lines = [f"[{s['idx']}] {s['tool']}({json.dumps(s['args'], ensure_ascii=False)})" for s in task["trace"]]
    user = (f"# 任务规格\n{json.dumps(spec, ensure_ascii=False, indent=1)}\n\n"
            f"# 工具调用轨迹\n" + "\n".join(lines) + "\n\n找出引入错误的那一步，输出 JSON。")
    return [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}]

def parse_idx(text):
    try:
        return int(json.loads(text).get("fault_idx"))
    except Exception:
        m = re.search(r'"fault_idx"\s*:\s*(-?\d+)', text)
        if m: return int(m.group(1))
        m = re.search(r'(-?\d+)', text)
        return int(m.group(1)) if m else None

def budget_tool(task, balance_tol=0.15):
    """确定性 trace-state 核对。返回 (fired, fault_idx, info)。
    fired=True 表示工具确定性地给出了 budget-creep 定位。"""
    spec = task["spec"]; cap = spec.get("max_total_ms")
    trims = [(s["idx"], s["args"].get("out_ms", 0) - s["args"].get("in_ms", 0))
             for s in task["trace"] if s["tool"] == "trim"]
    trans = sum(s["args"].get("dur_ms", 0) for s in task["trace"] if s["tool"] == "transition")
    if cap is None or not trims:
        return False, None, {}
    vals = [v for _, v in trims]
    total = sum(vals) + trans
    mean = sum(vals) / len(vals)
    balanced = (max(vals) - min(vals)) <= balance_tol * mean
    over = total > cap
    if over and balanced:
        return True, trims[-1][0], {"total": total, "cap": cap}
    return False, None, {"total": total, "cap": cap}


def build_msgs_gate(task):
    sysmsg = SYS_BASE + GATE_T0 + "\n" + OUT_FMT
    spec = task["spec"]
    lines = [f"[{s['idx']}] {s['tool']}({json.dumps(s['args'], ensure_ascii=False)})" for s in task["trace"]]
    user = (f"# 任务规格\n{json.dumps(spec, ensure_ascii=False, indent=1)}\n\n"
            f"# 工具调用轨迹\n" + "\n".join(lines) + "\n\n找出引入错误的那一步，输出 JSON。")
    return [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}]

