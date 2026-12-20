```mermaid
stateDiagram-v2
    [*] --> FOLLOWER
    FOLLOWER --> CANDIDATE: election timeout
    CANDIDATE --> LEADER: votes > N/2
    CANDIDATE --> FOLLOWER: heartbeat/newer term
    LEADER --> FOLLOWER: newer term or failure
    LEADER --> LEADER: AppendEntries heartbeat every 50 ms
```
