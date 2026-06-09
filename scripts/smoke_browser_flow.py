from no_lose.browser_flow import run_browser_flow
from no_lose.config import load_config

config = load_config()
result = run_browser_flow(config)
print(result.status)
print(result.detail)