#!/usr/bin/env python3
"""Open the store twice a second and report any failure. Stop with Ctrl+C.

Usage: python3 check_available.py [url]
"""
import re
import sys
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:30080/"
ok = failed = 0
try:
    while True:
        now = time.strftime("%H:%M:%S")
        try:
            with urllib.request.urlopen(URL, timeout=5) as reply:
                page = reply.read().decode()
            ok += 1
            version = re.search(r"Version ([^<]+)", page)
            print(f"{now}  OK      version {version.group(1) if version else '?'}", flush=True)
        except Exception as error:
            failed += 1
            print(f"{now}  FAILED  {error}", flush=True)
        time.sleep(0.5)
except KeyboardInterrupt:
    print(f"\n{ok} successful, {failed} failed")
