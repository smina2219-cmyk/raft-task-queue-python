from __future__ import annotations

import random
import threading
import time
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class Role(str, Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"


@dataclass
class Task:
    task_id: int
    data: str
    timestamp: float
    status: str
    assigned_node: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Transition:
    node_id: int
    from_role: str
    to_role: str
    term: int
    reason: str
    timestamp: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RaftNode:
    def __init__(self, node_id: int, cluster: "Cluster", election_timeout: float) -> None:
        self.node_id = node_id
        self.cluster = cluster
        self.election_timeout = election_timeout
        self.role = Role.FOLLOWER
        self.current_term = 0
        self.voted_for: int | None = None
        self.votes_received: set[int] = set()
        self.last_heartbeat = time.monotonic()
        self.tasks: list[Task] = []
        self.transitions: list[Transition] = []
        self.alive = False
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            self.alive = True
            self.last_heartbeat = time.monotonic()
        self._thread = threading.Thread(target=self._watchdog, name=f"raft-node-{self.node_id}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self.alive = False
            self._change_role(Role.FOLLOWER, "node stopped")

    def _watchdog(self) -> None:
        while self.alive:
            now = time.monotonic()
            if self.role == Role.LEADER:
                self.cluster.broadcast_heartbeat(self.node_id, self.current_term)
                time.sleep(self.cluster.heartbeat_interval)
            elif now - self.last_heartbeat >= self.election_timeout:
                self.start_election()
                time.sleep(0.01)
            else:
                time.sleep(0.01)

    def _change_role(self, role: Role, reason: str) -> None:
        if self.role == role:
            return
        old = self.role
        self.role = role
        self.transitions.append(Transition(self.node_id, old.value, role.value, self.current_term, reason, time.time()))

    def start_election(self) -> None:
        with self._lock:
            if not self.alive:
                return
            self.current_term += 1
            self.voted_for = self.node_id
            self.votes_received = {self.node_id}
            self._change_role(Role.CANDIDATE, "election timeout")
            term = self.current_term
        for node_id in self.cluster.active_ids():
            if node_id != self.node_id:
                if self.cluster.request_vote(node_id, self.node_id, term):
                    self.votes_received.add(node_id)
        if len(self.votes_received) > len(self.cluster.nodes) // 2:
            with self._lock:
                if self.alive and self.current_term == term:
                    self._change_role(Role.LEADER, "majority quorum")
                    self.last_heartbeat = time.monotonic()
                    self.cluster.on_new_leader(self.node_id)
        else:
            self._change_role(Role.FOLLOWER, "election lost")
            self.last_heartbeat = time.monotonic()

    def request_vote(self, candidate_id: int, term: int) -> bool:
        with self._lock:
            if not self.alive or term < self.current_term:
                return False
            if term > self.current_term:
                self.current_term = term
                self.voted_for = None
                self._change_role(Role.FOLLOWER, "newer term received")
            if self.voted_for is None or self.voted_for == candidate_id:
                self.voted_for = candidate_id
                self.last_heartbeat = time.monotonic()
                return True
            return False

    def append_entries(self, leader_id: int, term: int) -> bool:
        with self._lock:
            if not self.alive or term < self.current_term:
                return False
            if term > self.current_term:
                self.current_term = term
                self.voted_for = None
            if self.node_id != leader_id:
                self._change_role(Role.FOLLOWER, "heartbeat received")
            self.last_heartbeat = time.monotonic()
            return True

    def receive_task(self, task: Task) -> bool:
        with self._lock:
            if not self.alive:
                return False
            self.tasks.append(task)
            return True

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {"node_id": self.node_id, "role": self.role.value, "current_term": self.current_term,
                    "voted_for": self.voted_for, "leader_id": self.cluster.leader_id(),
                    "alive": self.alive, "task_count": len(self.tasks)}

    def task_dicts(self) -> list[dict[str, Any]]:
        with self._lock:
            return [task.to_dict() for task in self.tasks]


class Cluster:
    def __init__(self, node_count: int = 3, seed: int = 42, heartbeat_interval: float = 0.05,
                 election_range: tuple[float, float] = (0.15, 0.30)) -> None:
        if not 3 <= node_count <= 5:
            raise ValueError("Raft cluster must contain 3 to 5 nodes")
        self.heartbeat_interval = heartbeat_interval
        self.nodes: dict[int, RaftNode] = {}
        randomizer = random.Random(seed)
        for node_id in range(1, node_count + 1):
            timeout = election_range[0] + (election_range[1] - election_range[0]) * randomizer.random()
            self.nodes[node_id] = RaftNode(node_id, self, timeout)
        self._task_counter = 0
        self._round_robin_index = 0
        self._replicated_tasks: dict[int, Task] = {}
        self._lock = threading.RLock()
        self.started_at = 0.0

    def start(self) -> None:
        self.started_at = time.monotonic()
        for node in self.nodes.values():
            node.start()

    def stop(self) -> None:
        for node in self.nodes.values():
            node.stop()

    def active_ids(self) -> list[int]:
        return [node_id for node_id, node in self.nodes.items() if node.alive]

    def request_vote(self, target_id: int, candidate_id: int, term: int) -> bool:
        return self.nodes[target_id].request_vote(candidate_id, term)

    def broadcast_heartbeat(self, leader_id: int, term: int) -> None:
        for node_id, node in self.nodes.items():
            if node_id != leader_id:
                node.append_entries(leader_id, term)

    def on_new_leader(self, leader_id: int) -> None:
        self.sync_tasks(leader_id)

    def leader_id(self) -> int | None:
        leaders = [node_id for node_id, node in self.nodes.items() if node.alive and node.role == Role.LEADER]
        return min(leaders) if leaders else None

    def wait_for_leader(self, timeout: float = 1.0) -> int:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            leader = self.leader_id()
            if leader is not None:
                return leader
            time.sleep(0.01)
        raise TimeoutError("No leader elected within timeout")

    def stop_node(self, node_id: int) -> None:
        self.nodes[node_id].stop()

    def submit_task(self, node_id: int, data: str) -> dict[str, Any]:
        with self._lock:
            leader = self.leader_id()
            if leader != node_id:
                return {"status": "error", "message": "This node is not the leader", "leader": leader}
            active = self.active_ids()
            target = active[self._round_robin_index % len(active)]
            self._round_robin_index += 1
            self._task_counter += 1
            task = Task(self._task_counter, data, time.time(), "PENDING", target)
            self._replicated_tasks[task.task_id] = task
            if not self.nodes[target].receive_task(task):
                return {"status": "error", "message": "Target node is unavailable"}
            return {"status": "success", "task_id": task.task_id, "assigned_node": target, "task": task.to_dict()}

    def sync_tasks(self, leader_id: int | None = None) -> list[dict[str, Any]]:
        leader_id = leader_id or self.leader_id()
        if leader_id is None:
            return []
        unique: dict[int, Task] = {}
        unique.update(self._replicated_tasks)
        for node_id in self.active_ids():
            for task in self.nodes[node_id].tasks:
                unique[task.task_id] = task
        with self.nodes[leader_id]._lock:
            self.nodes[leader_id].tasks = list(sorted(unique.values(), key=lambda task: task.task_id))
        return [task.to_dict() for task in self.nodes[leader_id].tasks]

    def all_tasks(self) -> list[dict[str, Any]]:
        unique: dict[int, Task] = dict(self._replicated_tasks)
        for node in self.nodes.values():
            for task in node.tasks:
                unique[task.task_id] = task
        return [task.to_dict() for task in sorted(unique.values(), key=lambda task: task.task_id)]

    def snapshot(self) -> dict[str, Any]:
        return {"leader": self.leader_id(), "nodes": [node.status() for node in self.nodes.values()], "tasks": self.all_tasks()}
