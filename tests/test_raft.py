import time

from src.raft import Cluster, Role


def test_initial_leader_is_elected_within_one_second():
    cluster = Cluster(seed=7)
    cluster.start()
    try:
        leader = cluster.wait_for_leader(1.0)
        assert leader in {1, 2, 3}
        assert cluster.nodes[leader].role == Role.LEADER
    finally:
        cluster.stop()


def test_new_leader_after_failure():
    cluster = Cluster(seed=7)
    cluster.start()
    try:
        old_leader = cluster.wait_for_leader(1.0)
        cluster.stop_node(old_leader)
        deadline = time.monotonic() + 1.0
        new_leader = None
        while time.monotonic() < deadline:
            new_leader = cluster.leader_id()
            if new_leader is not None and new_leader != old_leader:
                break
            time.sleep(0.01)
        assert new_leader is not None and new_leader != old_leader
    finally:
        cluster.stop()


def test_only_leader_accepts_tasks_and_round_robin_distribution():
    cluster = Cluster(seed=7)
    cluster.start()
    try:
        leader = cluster.wait_for_leader()
        follower = next(node for node in cluster.active_ids() if node != leader)
        assert cluster.submit_task(follower, "rejected")["status"] == "error"
        results = [cluster.submit_task(leader, f"task-{i}") for i in range(10)]
        assert all(result["status"] == "success" for result in results)
        assert {result["assigned_node"] for result in results} == set(cluster.active_ids())
    finally:
        cluster.stop()


def test_tasks_survive_leader_failure_and_sync():
    cluster = Cluster(seed=7)
    cluster.start()
    try:
        old_leader = cluster.wait_for_leader()
        for i in range(10):
            assert cluster.submit_task(old_leader, f"before-{i}")["status"] == "success"
        before_ids = {task["task_id"] for task in cluster.all_tasks()}
        cluster.stop_node(old_leader)
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline and (cluster.leader_id() is None or cluster.leader_id() == old_leader):
            time.sleep(0.01)
        new_leader = cluster.leader_id()
        assert new_leader is not None and new_leader != old_leader
        synced = cluster.sync_tasks(new_leader)
        assert {task["task_id"] for task in synced} == before_ids
        for i in range(5):
            assert cluster.submit_task(new_leader, f"after-{i}")["status"] == "success"
        assert len(cluster.all_tasks()) == 15
    finally:
        cluster.stop()
