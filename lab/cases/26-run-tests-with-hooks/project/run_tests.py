"""Run all tests and write a short report to .test-report.json."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)))
report = {"ran": result.testsRun, "failed": len(result.failures) + len(result.errors)}
(ROOT / ".test-report.json").write_text(json.dumps(report) + "\n", encoding="utf-8")
sys.exit(not result.wasSuccessful())
