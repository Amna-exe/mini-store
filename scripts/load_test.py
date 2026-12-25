#!/usr/bin/env python3
"""Gradually increase the load on the store and report how it copes.

Usage: python3 load_test.py [url] [seconds per level]
"""
import sys
import threading
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:30080/"
SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 60
LEVELS = [2, 5, 10, 20]


def user(stop_at, times, errors):
    while time.time() < stop_at:
        start = time.time()
        try:
            with urllib.request.urlopen(URL, timeout=15) as reply:
                reply.read()
            times.append(time.time() - start)
        except Exception:
            errors.append(1)
            time.sleep(0.2)


print(f"{'Users':>5} {'Requests':>9} {'Req/s':>7} {'Average':>9} {'95%':>9} {'Errors':>7}")
for users in LEVELS:
    times, errors = [], []
    stop_at = time.time() + SECONDS
    threads = [threading.Thread(target=user, args=(stop_at, times, errors))
               for _ in range(users)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    times.sort()
    average = sum(times) / len(times) * 1000 if times else 0
    slowest = times[int(len(times) * 0.95)] * 1000 if times else 0
    print(f"{users:>5} {len(times):>9} {len(times) / SECONDS:>7.1f} "
          f"{average:>7.0f}ms {slowest:>7.0f}ms {len(errors):>7}", flush=True)
