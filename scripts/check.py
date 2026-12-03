"""One offline command for CI or a developer workstation."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
commands = [['tests/run_tests.py'], ['-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py'], ['scripts/evaluate.py']]
for command in commands:
    completed = subprocess.run([sys.executable, *command], cwd=root)
    if completed.returncode:
        sys.exit(completed.returncode)
