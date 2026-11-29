"""Streamlit Community Cloud entrypoint.

Set the main file to webapp/app.py so Cloud installs webapp/requirements.txt
(the slim dashboard stack) instead of the research-pipeline requirements.txt.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dashboard import main

main()
