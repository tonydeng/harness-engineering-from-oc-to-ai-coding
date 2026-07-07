"""分析流程图谱构建模块。

STUB: 此模块为骨架实现，仅提供预定义的静态节点和边清单，未实现完整的代码图自动构建。
当前 `build_analysis_graph()` 返回手工列出的节点/边，`impact_analysis()` 仅做 BFS 遍历。
如需真实的依赖关系图，需根据 `src/analyze.py` 的实际调用链动态构建。

使用 NetworkX 构建分析流程的依赖关系图。
注意：当前为 STUB 实现，仅提供骨架。

STUB: 数据血缘部分需要在实际数据流确定后完善。
"""

from __future__ import annotations

from typing import Any

try:
    import networkx as nx

    HAS_NETWORKX = True
except ImportError:
    HAS_NETWORKX = False


# 节点类型常量
NODE_TYPES = {
    "data": "data",
    "function": "function",
    "output": "output",
    "config": "config",
}

# 边类型常量
EDGE_TYPES = {
    "depends_on": "depends_on",
    "produces": "produces",
    "configures": "configures",
    "calls": "calls",
}


def build_analysis_graph() -> Any:
    """构建分析流程图。

    STUB: 当前返回简单的预定义图，需要根据实际分析流程动态构建。
    """
    if not HAS_NETWORKX:
        raise ImportError("需要安装 networkx: pip install networkx")

    G = nx.DiGraph()

    # 节点定义
    nodes = [
        # 数据节点
        ("survey_results.csv", {"type": "data", "description": "原始问卷数据"}),
        ("clean_survey.csv", {"type": "data", "description": "清洗后数据"}),
        # 函数节点
        ("config.py", {"type": "config", "description": "项目配置"}),
        ("data_cleaner.py", {"type": "function", "description": "数据清洗"}),
        ("hypothesis_tester.py", {"type": "function", "description": "假设检验"}),
        ("analyze.py", {"type": "function", "description": "主分析流程"}),
        # 输出节点
        ("analysis_log.jsonl", {"type": "output", "description": "分析日志"}),
        ("output/fig1.png", {"type": "output", "description": "分组对比图"}),
        ("output/fig2.png", {"type": "output", "description": "箱线图"}),
    ]

    # 边定义（手工清单，非自动生成）
    edges = [
        ("survey_results.csv", "data_cleaner.py", {"type": "depends_on"}),
        ("config.py", "data_cleaner.py", {"type": "configures"}),
        ("data_cleaner.py", "clean_survey.csv", {"type": "produces"}),
        ("clean_survey.csv", "hypothesis_tester.py", {"type": "depends_on"}),
        ("config.py", "hypothesis_tester.py", {"type": "configures"}),
        ("hypothesis_tester.py", "analysis_log.jsonl", {"type": "produces"}),
        ("clean_survey.csv", "analyze.py", {"type": "depends_on"}),
        ("analyze.py", "output/fig1.png", {"type": "produces"}),
        ("analyze.py", "output/fig2.png", {"type": "produces"}),
        ("analyze.py", "analysis_log.jsonl", {"type": "produces"}),
    ]

    G.add_nodes_from(nodes)
    G.add_edges_from(edges)

    return G


def impact_analysis(graph: Any, node: str, depth: int = 3) -> list[str]:
    """BFS 递归分析变更影响范围。

    返回从指定节点出发，沿 depends_on 边可达的所有节点。
    """
    if not HAS_NETWORKX:
        raise ImportError("需要安装 networkx: pip install networkx")

    visited = set()
    queue = [(node, 0)]
    affected = []

    while queue:
        current, current_depth = queue.pop(0)
        if current in visited or current_depth > depth:
            continue
        visited.add(current)
        if current != node:
            affected.append(current)

        # 沿 depends_on 边反向遍历（谁依赖我？）
        for predecessor in graph.predecessors(current):
            edge_data = graph.edges[predecessor, current]
            if edge_data.get("type") == "depends_on":
                queue.append((predecessor, current_depth + 1))

    return affected


def get_node_info(graph: Any, node: str) -> dict[str, Any]:
    """获取节点详细信息。"""
    if not HAS_NETWORKX:
        raise ImportError("需要安装 networkx: pip install networkx")

    if node not in graph:
        return {"error": f"节点 '{node}' 不存在"}

    data = graph.nodes[node]
    predecessors = list(graph.predecessors(node))
    successors = list(graph.successors(node))

    return {
        "node": node,
        "type": data.get("type", "unknown"),
        "description": data.get("description", ""),
        "depends_on": [
            p for p in predecessors
            if graph.edges[p, node].get("type") == "depends_on"
        ],
        "produces": [
            s for s in successors
            if graph.edges[node, s].get("type") == "produces"
        ],
    }


def export_gexf(graph: Any, path: str = "analysis_graph.gexf") -> None:
    """导出图谱为 GEXF 格式（可在 Gephi 中可视化）。"""
    if not HAS_NETWORKX:
        raise ImportError("需要安装 networkx: pip install networkx")

    nx.write_gexf(graph, path)
