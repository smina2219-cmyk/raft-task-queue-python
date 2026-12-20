from __future__ import annotations

import json
import time
from pathlib import Path

from src.raft import Cluster
from src.visualizer import create_failover_diagram


if __name__ == "__main__":
    cluster = Cluster(seed=7)
    cluster.start()
    try:
        first_leader = cluster.wait_for_leader()
        before = [cluster.submit_task(first_leader, f"task-{i}") for i in range(10)]
        cluster.stop_node(first_leader)
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline and (cluster.leader_id() is None or cluster.leader_id() == first_leader):
            time.sleep(0.01)
        second_leader = cluster.leader_id()
        synced = cluster.sync_tasks(second_leader)
        after = [cluster.submit_task(second_leader, f"after-failover-{i}") for i in range(5)]
        result = {"initial_leader": first_leader, "new_leader": second_leader,
                  "initial_tasks": before, "post_failover_tasks": after,
                  "all_tasks": cluster.all_tasks(), "snapshot": cluster.snapshot(),
                  "transitions": [t.to_dict() for node in cluster.nodes.values() for t in node.transitions]}
        Path("results").mkdir(exist_ok=True)
        Path("results/run_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        diagram = create_failover_diagram()
        print(json.dumps({"initial_leader": first_leader, "new_leader": second_leader,
                          "task_count_after_failover": len(synced), "total_tasks": len(cluster.all_tasks()),
                          "diagram": str(diagram)}, indent=2))
    finally:
        cluster.stop()
