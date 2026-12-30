"""Run every test, and fail when one is skipped: without Playwright the page tests skip in silence, which hides their errors.
The diagram of the README must also match the script that draws it."""
import os, subprocess, sys, unittest
sys.dont_write_bytecode = True
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover("tests"))
for test, reason in result.skipped:
    print(f"SKIPPED {test}: {reason}")
if result.skipped:
    print("A skipped test proves nothing: pip install -r tests/requirements.txt, then playwright install chromium.")
if not result.testsRun:
    print("No test was found.")
drawn = subprocess.run([sys.executable, "tools/diagram.py", "--check"]).returncode == 0
sys.exit(0 if drawn and result.wasSuccessful() and result.testsRun and not result.skipped else 1)
