from __future__ import annotations

import asyncio
from pathlib import Path

import httpx


async def main() -> None:
    base_url = "http://localhost:8000/api/ingest/from-filename"
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"

    filenames = sorted(p.name for p in data_dir.glob("*.xml"))
    async with httpx.AsyncClient(timeout=30.0) as client:
        for name in filenames:
            resp = await client.post(base_url, params={"filename": name})
            print(f"Request for {name}: status={resp.status_code}")
            try:
                print(resp.json())
            except Exception:
                print(resp.text)


if __name__ == "__main__":
    asyncio.run(main())

