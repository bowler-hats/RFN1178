"""Run every test, and fail when one is skipped: without Playwright the page tests skip in silence, which hides their errors.
The diagram in docs/ must also match the script that draws it, and the guide must keep up with the tool (tools/guide_covers.py)."""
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
kept = [subprocess.run([sys.executable, *script]).returncode == 0 for script in (["tools/diagram.py", "--check"], ["tools/guide_covers.py"])]
sys.exit(0 if all(kept) and result.wasSuccessful() and result.testsRun and not result.skipped else 1)
