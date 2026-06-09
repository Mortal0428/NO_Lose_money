from no_lose.browser_flow import run_browser_flow
from no_lose.config import load_config

result = run_browser_flow(load_config())
print(result.status)
print(result.detail)