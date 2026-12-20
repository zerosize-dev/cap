#!/usr/bin/env python3
"""Deterministic 100 MB NDJSON log: homogeneous 10-field objects, one per line."""
import random, sys
out = sys.argv[1] if len(sys.argv) > 1 else "data/logs.ndjson"
target = int(sys.argv[2]) if len(sys.argv) > 2 else 100 * 1024 * 1024
rng = random.Random(8259)
levels = ["DEBUG", "INFO", "WARN", "ERROR"]
services = ["auth", "billing", "search", "gateway", "storage"]
paths = ["/api/v1/users", "/api/v1/orders", "/healthz", "/api/v2/search", "/login"]
msgs = ["request completed", "cache miss", "retrying upstream", "user \\\"admin\\\" logged in", "timeout after 30s"]
n = 0
with open(out, "w") as f:
    size = 0
    while size < target:
        line = ('{"id":%d,"ts":"2026-12-%02dT%02d:%02d:%02d.%03dZ","level":"%s","service":"%s",'
                '"host":"web-%02d","latency_ms":%.3f,"status":%d,"user":"u%06d","path":"%s","msg":"%s"}\n') % (
            n, 1 + n % 28, rng.randrange(24), rng.randrange(60), rng.randrange(60), rng.randrange(1000),
            rng.choice(levels), rng.choice(services), rng.randrange(100), rng.uniform(0.1, 2500.0),
            rng.choice([200, 200, 200, 201, 204, 301, 404, 500]), rng.randrange(1000000),
            rng.choice(paths), rng.choice(msgs))
        f.write(line); size += len(line); n += 1
print(f"{out}: {n} lines, {size} bytes")
