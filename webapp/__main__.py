"""Run the OpenJyotish web edition: ``python -m webapp``.

Listens on 0.0.0.0 so the same server works locally and behind a forwarded
port (GitHub Codespaces, containers). HOST/PORT can be overridden via env.
"""

import os

import uvicorn


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("webapp.app:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
