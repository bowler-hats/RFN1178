"""Imported first by every test file: the tests reach neither the accounts, nor the tastes, nor the cache of the computer
that runs them, nor any site (a script started by a test is only kept from the accounts). Without it, a test would sign in to INPI with the account kept in the keychain of a Mac."""
import os, shutil, sys, tempfile

# `security` (keychain) and `gh` (GitHub) are stand-ins that find nothing; a script started by a test gets them too.
NO_ACCOUNT = tempfile.mkdtemp()
for tool in ("security", "gh"):
    with open(os.path.join(NO_ACCOUNT, tool), "w") as f:
        f.write("#!/bin/sh\nexit 44\n")
    os.chmod(os.path.join(NO_ACCOUNT, tool), 0o755)
os.environ["PATH"] = NO_ACCOUNT + os.pathsep + os.environ["PATH"]
if any(shutil.which(tool) != os.path.join(NO_ACCOUNT, tool) for tool in ("security", "gh")):  # a temporary folder where nothing may run
    sys.exit("The stand-ins cannot run, so the tests would reach the real accounts: set TMPDIR to another folder.")
for k in list(os.environ):  # a proxy would carry a question outside from a local address
    if k in ("INPI_USERNAME", "INPI_PASSWORD", "GITHUB_TOKEN", "GH_TOKEN") or k.lower() in ("http_proxy", "https_proxy", "all_proxy"):
        del os.environ[k]
os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ.pop("NAMING_RESOLVERS", None)
os.environ["NAMING_CACHE"] = tempfile.mkdtemp()
os.environ["NAMING_PREFS"] = os.path.join(tempfile.mkdtemp(), "prefs.md")


def _stay(event, args):
    """Refuses every connection that leaves this computer, as a cut network would."""
    if event in ("socket.connect", "socket.sendto"):
        host = args[1][0] if isinstance(args[1], tuple) else None  # else a local socket, such as the browser's
    elif event == "socket.getaddrinfo":
        host = args[0]
    else:
        return
    if host not in (None, "", "127.0.0.1", "::1", "localhost"):
        raise OSError(f"no test leaves this computer: {host}")


sys.addaudithook(_stay)
