"""Allow `python -m testmation`, which is how tm.py runs the command line."""

from __future__ import annotations

from testmation.cli import main

raise SystemExit(main())
