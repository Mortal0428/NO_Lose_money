import time

from no_lose.browser_flow import run_browser_flow
from no_lose.config import load_config

start = time.perf_counter()
result = run_browser_flow(load_config())
elapsed = time.perf_counter() - start

print(f"status={result.status}")
print(f"detail={result.detail}")
print(f"elapsed_seconds={elapsed:.3f}")