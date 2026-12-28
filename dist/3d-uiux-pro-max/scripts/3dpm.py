#!/usr/bin/env python3
"""3D UI/UX Pro Max — CLI entry point.

Usage:
    python scripts/3dpm.py gate --assets product.glb logo.svg
    python scripts/3dpm.py plan "<brief>" --name "Project" --assets product.glb
    python scripts/3dpm.py resource search "studio hdri"
    python scripts/3dpm.py slop ./my-project
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
