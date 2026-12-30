"""Observable-only strategies and prompt ablations. No source or task-table access."""
from itertools import product


def hypotheses(obs):
    from .repair_xml import options, predict
    return [a for a in options(obs) if all(predict(obs, a, v) == y for v, y in obs["tests"])]


def active(obs):
    from .repair_xml import predict
    feasible = hypotheses(obs)
    if not feasible:
        return {"stop": True}
    if len(feasible) > 1 and obs["turns_left"] > 1 and obs["probes_left"]:
        seen = {v for v, _ in obs["tests"]}
        ranks = []
        for bits in product("01", repeat=obs["width"]):
            v = "".join(bits)
            n = sum(predict(obs, a, v) for a in feasible)
            if v not in seen and 0 < n < len(feasible):
                ranks.append((abs(len(feasible)-2*n), v))
        if ranks:
            return {"probe": [min(ranks)[1]]}
    return {"base": 0, "flip": feasible[0]}


def explain(obs, tools=False):
    from .repair_xml import predict
    lines = [
        "离线 PLC 布尔逻辑修复。若干信号极性变化。你要找到满足目标真值的触点翻转方案。",
        "输入位从左到右编号从0开始。一个支路内全部成立才导通，任一支路导通则输出1。"
        "以下为原件，每个触点写为 编号(输入位=导通值)。"]
    for path in obs["paths"]:
        lines.append(" AND ".join(f"{j}(x{obs['sites'][j][0]}={int(not obs['sites'][j][1])})"
                                  for j in path))
    lines.append("已知输入和目标输出 " + ", ".join(f"{v}→{y}" for v, y in obs["tests"]))
    for i, sites in enumerate(obs["versions"]):
        wrong = [v for v, y in obs["tests"] if predict(obs, sites, v) != y]
        lines.append(f"版本{i} 相对原件已翻转{sites}，已知错误输入{wrong}。禁止重复此版本。")
    if tools:
        possible = hypotheses(obs)
        lines.append(f"仅根据已知测试筛选，从版本0翻转这些触点仍可能成功 {possible}。"
                     "若只有一个方案，请直接提交。若多个方案都符合，优先测能区分它们的输入。")
    lines.append(f"上次状态{obs['last']}。还可决策{obs['turns_left']}次，"
                 f"写盘{obs['writes_left']}次，测{obs['probes_left']}个新输入。")
    lines.append('只返回一个JSON对象。编辑用字段base(任意已有版本整数)和flip(1至4个不同的触点编号数组)，'
                 '对父版本再次翻转。补测用字段probe(1至3个未测输入的字符串数组，每串长度'
                 f'{obs["width"]})。最后一轮只能编辑。')
    return "\n".join(lines)


def variant(obs, policy, default):
    if policy.endswith("-plain"):
        return explain(obs)
    if policy.endswith("-tools"):
        return explain(obs, tools=True)
    return default
