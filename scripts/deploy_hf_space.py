# -*- coding: utf-8 -*-
"""Upload the static DSS to a free Hugging Face Static Space."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_static_dss import build  # noqa: E402

SPACE_ID = "tuanhanh25101985/ota-raccoon-dss"


def hf(*args: str) -> None:
    cmd = ["hf", *args]
    print("+", " ".join(cmd))
    subprocess.check_call(cmd)


def main() -> None:
    path = build()
    hf(
        "repo",
        "create",
        SPACE_ID,
        "--type",
        "space",
        "--sdk",
        "static",
        "--private",
        "--exist-ok",
    )
    hf(
        "upload",
        SPACE_ID,
        str(path),
        ".",
        "--type",
        "space",
        "--commit-message",
        "Deploy Ota raccoon static DSS",
    )
    print("https://huggingface.co/spaces/" + SPACE_ID)


if __name__ == "__main__":
    main()
