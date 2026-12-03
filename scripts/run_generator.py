#!/usr/bin/env python3
"""Wrapper to run the data generator"""
import subprocess
import sys

result = subprocess.run([
    r"C:\Users\GenAIAHMGPUSR118\Music\hackathon_team004_implemented\.venv\Scripts\python.exe",
    r"C:\Users\GenAIAHMGPUSR118\Music\hackathon_team004_implemented\scripts\generate_data.py"
], capture_output=True, text=True)

print("STDOUT:", result.stdout)
print("STDERR:", result.stderr)
print("Return code:", result.returncode)
sys.exit(result.returncode)