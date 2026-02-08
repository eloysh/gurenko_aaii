"""Convenience entrypoint.

Render uses uvicorn directly (see render.yaml). This module exists so you can also
run the app as: `python -m app.main`.
"""

import os
import uvicorn


def run():
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app.api:app", host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    run()
