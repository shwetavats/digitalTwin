#!/usr/bin/env python3
from __future__ import annotations

import os

import uvicorn


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.getenv("ONCOTWIN_HOST", "127.0.0.1"),
        port=int(os.getenv("ONCOTWIN_PORT", "8000")),
        reload=os.getenv("ONCOTWIN_RELOAD", "0") == "1",
    )
