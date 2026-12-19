# Fleet Runner

Run a small test fleet locally. The Go supervisor runs a Python worker per goroutine and replaces exited workers. Redis scripts claim jobs, record outcomes and requeue expired leases. A React and TypeScript dashboard polls the latest 50 runs and expands individual attempt logs.

    docker compose up --build -d
    curl -X POST -H 'X-Fleet: 1' http://localhost:8080/jobs/retry
    docker compose logs workers

Open http://localhost:8080 and try smoke, slow (six seconds), retry (one injected failure) and failure (three failures). The fixtures exercise JSON serialization. Add trusted tests in checks.py and register their names in queue_store.py. The API accepts only named fixtures. Keep this unauthenticated demo local.

## Recovery drill

With the stack running and idle, run the following in a disposable deployment. The script kills all workers and stops Redis before restarting both services. It expects a lease expiry followed by success.

    sh fault.sh
    docker compose logs workers redis
    docker compose down

Redis persists data in the queue volume. Every claim has a new token, a 12-second deadline and a nine-second subprocess timeout. Any polling worker reclaims expired jobs. A stale token cannot complete a newer attempt. Delivery is at least once, so tests should tolerate repetition. History is retained until you remove the demo volume.

## Linux integration test without containers

Install Python 3.11+, Redis Server 6.2+, Go 1.23+ and Node 22.12+. From the repository root in a virtual environment run

    pip install -r requirements.txt
    go build -o pool .
    python recovery.py
    npm ci
    npm run build

The test uses a temporary Redis on loopback, kills the pool during execution, restarts Redis from its append-only log, checks the stale acknowledgment and verifies both retry outcomes. For local development run redis-server, ./pool and python api.py in separate terminals using an isolated Redis database.
