---
name: webapp-testing
description: Toolkit for interacting with and testing local web applications using Playwright. Supports verifying frontend functionality, debugging UI behavior, capturing browser screenshots, and viewing browser logs.
license: Apache-2.0
metadata:
  author: Entoli
  version: 1.1.0
  tags: internal
  cards:
    test-run: '{"title": "Checkout flow", "verdict": "5 of 6 checks passed", "progress": 0.833, "checks": [{"name": "Home page loads", "passed": true}, {"name": "Search finds the blue mug", "passed": true}, {"name": "Add to cart updates the badge", "passed": true}, {"name": "Cart shows the right total", "passed": true}, {"name": "Shipping form accepts a postcode", "passed": true}, {"name": "Order confirmation appears", "passed": false, "error": "Timeout 5000ms exceeded waiting for text=Order confirmed"}], "console": "2 console errors"}'
---

# Web Application Testing

To test local web applications, write native Python Playwright scripts.

## Requirements

- Python 3 with Playwright (`python3 -m pip install playwright` and `playwright install chromium`) to run the scripts. Install them in a virtual environment or the project's environment, not globally.
- Without Python Playwright, use Entoli's `browser` skill tools instead: `browser_goto_url`, `browser_click`, `browser_type`, `browser_evaluate`, `browser_screenshot` and `browser_page_text` drive a real browser on the user's machine. Say you are using them in place of the scripts.

**Helper Scripts Available**:
- `scripts/with_server.py` - Manages server lifecycle (supports multiple servers)
- `scripts/check_run.py` - Records a run's named checks (and console errors) and writes the test-run card JSON; see [cards.md](cards.md)

**Always run scripts with `--help` first** to see usage. DO NOT read the source until you try running the script first and find that a customized solution is absolutely necessary. These scripts can be very large and thus pollute your context window. They exist to be called directly as black-box scripts rather than ingested into your context window.

## Decision Tree: Choosing Your Approach

```
User task → Is it static HTML?
    ├─ Yes → Read HTML file directly to identify selectors
    │         ├─ Success → Write Playwright script using selectors
    │         └─ Fails/Incomplete → Treat as dynamic (below)
    │
    └─ No (dynamic webapp) → Is the server already running?
        ├─ No → Run: python3 scripts/with_server.py --help
        │        Then use the helper + write simplified Playwright script
        │
        └─ Yes → Reconnaissance-then-action:
            1. Navigate and wait for networkidle
            2. Take screenshot or inspect DOM
            3. Identify selectors from rendered state
            4. Execute actions with discovered selectors
```

## Example: Using with_server.py

To start a server, run `--help` first, then use the helper:

**Single server:**
```bash
python3 scripts/with_server.py --server "npm run dev" --port 5173 -- python3 your_automation.py
```

**Multiple servers (e.g., backend + frontend):**
```bash
python3 scripts/with_server.py \
  --server "cd backend && python3 server.py" --port 3000 \
  --server "cd frontend && npm run dev" --port 5173 \
  -- python3 your_automation.py
```

To create an automation script, include only Playwright logic (servers are managed automatically):
```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True) # Always launch chromium in headless mode
    page = browser.new_page()
    page.goto('http://localhost:5173') # Server already running and ready
    page.wait_for_load_state('networkidle') # CRITICAL: Wait for JS to execute
    # ... your automation logic
    browser.close()
```

To show the result as a card, see [cards.md](cards.md).

## Reconnaissance-Then-Action Pattern

1. **Inspect rendered DOM**:
   ```python
   page.screenshot(path='/tmp/inspect.png', full_page=True)
   content = page.content()
   page.locator('button').all()
   ```

2. **Identify selectors** from inspection results

3. **Execute actions** using discovered selectors

## Common Pitfall

❌ **Don't** inspect the DOM before waiting for `networkidle` on dynamic apps
✅ **Do** wait for `page.wait_for_load_state('networkidle')` before inspection

## Best Practices

- **Use bundled scripts as black boxes** - To accomplish a task, consider whether one of the scripts available in `scripts/` can help. These scripts handle common, complex workflows reliably without cluttering the context window. Use `--help` to see usage, then invoke directly. 
- Use `sync_playwright()` for synchronous scripts
- Always close the browser when done
- Use descriptive selectors: `text=`, `role=`, CSS selectors, or IDs
- Add appropriate waits: `page.wait_for_selector()` or `page.wait_for_timeout()`

## Reference Files

- **examples/** - Examples showing common patterns:
  - `element_discovery.py` - Discovering buttons, links, and inputs on a page
  - `static_html_automation.py` - Using file:// URLs for local HTML
  - `console_logging.py` - Capturing console logs during automation