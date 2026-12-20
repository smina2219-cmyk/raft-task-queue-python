from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def create_failover_diagram(output: Path | None = None) -> Path:
    output = output or RESULTS / "raft_failover.png"
    data = json.loads((RESULTS / "run_results.json").read_text(encoding="utf-8"))
    transitions = sorted(data["transitions"], key=lambda item: item["timestamp"])
    fig, axes = plt.subplots(2, 1, figsize=(12, 7), gridspec_kw={"height_ratios": [2, 1]})
    colors = {"FOLLOWER": "#3498db", "CANDIDATE": "#f39c12", "LEADER": "#27ae60"}
    for index, transition in enumerate(transitions):
        x = index
        y = transition["node_id"]
        axes[0].scatter(x, y, s=100, color=colors[transition["to_role"]], edgecolor="white", zorder=3)
        axes[0].text(x, y + (0.13 if index % 2 == 0 else -0.18), transition["to_role"], fontsize=7, ha="center")
    for node_id in sorted({t["node_id"] for t in transitions}):
        axes[0].axhline(node_id, color="#dfe6e9", linewidth=0.8)
    axes[0].set_title("Raft role transitions during leader failure and re-election")
    axes[0].set_xlabel("Transition order")
    axes[0].set_ylabel("Node ID")
    axes[0].set_yticks(sorted({t["node_id"] for t in transitions}))
    axes[0].grid(axis="x", alpha=0.2)
    counts = {}
    for task in data["all_tasks"]:
        counts[task["assigned_node"]] = counts.get(task["assigned_node"], 0) + 1
    nodes = sorted(counts)
    axes[1].bar([str(n) for n in nodes], [counts[n] for n in nodes], color="#5dade2")
    axes[1].set_title("Tasks assigned across nodes after failover")
    axes[1].set_xlabel("Node ID")
    axes[1].set_ylabel("Task count")
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)
    return output


if __name__ == "__main__":
    print(create_failover_diagram())
