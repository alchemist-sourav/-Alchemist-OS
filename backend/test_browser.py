"""Manual Playwright smoke test for the browser tool.

Run from the repository root after configuring the backend environment:
    python backend/test_browser.py
"""

import asyncio

from tools.browser_agent import browser_close, browser_start, read_page_title


async def test_browser() -> None:
    try:
        result = await browser_start("https://example.com")
        print("browser_start:", result)
        title = await read_page_title()
        print("page title:", title)
    finally:
        result = await browser_close()
        print("browser_close:", result)


if __name__ == "__main__":
    asyncio.run(test_browser())
