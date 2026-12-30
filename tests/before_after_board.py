"""Writes the board of a made-up search to <folder>/index.html, for the before/after comparison. No network, no account."""
import os
import sys
import time

sys.path[:0] = [os.path.join(os.getcwd(), "tests"), os.path.join(os.getcwd(), "plugin", "skills", "rfn1178", "scripts")]
import alone  # noqa: E402,F401 (first: nothing reaches the accounts nor the network)
import board  # noqa: E402
import test_page  # noqa: E402

time.time = lambda: 1798534800  # the board shows when it was written: the same minute in both states
search = test_page.search(40)
os.makedirs(sys.argv[1], exist_ok=True)
with open(os.path.join(sys.argv[1], "index.html"), "w", encoding="utf-8") as f:
    f.write(board.page(search, test_page.parts(search)))
