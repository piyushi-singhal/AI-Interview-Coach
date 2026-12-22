#!/bin/sh
# Waits for PostgreSQL to accept connections, then runs the given command.
set -e
python - <<'PY'
import asyncio, os, sys, time
import asyncpg

url = os.environ.get("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")
deadline = time.time() + 60
async def wait():
    while True:
        try:
            conn = await asyncpg.connect(url)
            await conn.close()
            return
        except Exception as exc:
            if time.time() > deadline:
                print(f"database not reachable: {exc}", file=sys.stderr)
                sys.exit(1)
            await asyncio.sleep(1)
asyncio.run(wait())
PY
exec "$@"
