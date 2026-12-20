import json
import time
from urllib.request import Request, urlopen

from src.api import ApiServer
from src.raft import Cluster


def call(server, method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(f"http://127.0.0.1:{server.port}{path}", data=data, method=method,
                     headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=1) as response:
        return response.status, json.loads(response.read())


def test_rest_status_task_and_tasks_endpoints():
    cluster = Cluster(seed=7)
    cluster.start()
    servers = [ApiServer(cluster, node_id) for node_id in cluster.active_ids()]
    for server in servers: server.start()
    try:
        leader = cluster.wait_for_leader()
        leader_server = servers[leader - 1]
        status, body = call(leader_server, "GET", "/status")
        assert status == 200 and body["role"] == "LEADER"
        status, body = call(leader_server, "POST", "/task", {"data": "through-http"})
        assert status == 201 and body["status"] == "success"
        assigned = body["assigned_node"]
        status, body = call(servers[assigned - 1], "GET", f"/tasks/{assigned}")
        assert status == 200 and body["count"] == 1
    finally:
        for server in servers: server.stop()
        cluster.stop()
