"""Browser smoke test of the main workflow (login, allocate, timetables, reports, history).

Needs a running app with demo data (python -m app.seed_demo) and an admin account.
    pip install playwright
    UCAS_E2E_PASSWORD=... python e2e/smoke_test.py
Env: UCAS_E2E_URL (default http://localhost:5173), UCAS_E2E_USER (default admin),
     UCAS_E2E_PASSWORD (required), UCAS_E2E_BROWSER (default msedge; e.g. chrome),
     UCAS_E2E_SHOTS (folder for screenshots, default e2e/screenshots).
Note: it makes one real allocation in the target database.
"""

import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.environ.get("UCAS_E2E_URL", "http://localhost:5173")
USER = os.environ.get("UCAS_E2E_USER", "admin")
PASSWORD = os.environ["UCAS_E2E_PASSWORD"]
OUT = os.environ.get("UCAS_E2E_SHOTS", os.path.join(os.path.dirname(__file__), "screenshots"))
os.makedirs(OUT, exist_ok=True)

for _ in range(30):
    try:
        urllib.request.urlopen(BASE + "/api/health", timeout=2)
        break
    except Exception:
        time.sleep(1)

errors = []
results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel=os.environ.get("UCAS_E2E_BROWSER", "msedge"), headless=True)
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(BASE)
    page.fill("input[autocomplete=username]", USER)
    page.fill("input[type=password]", "wrong-password")
    page.click("button:has-text('Sign in')")
    page.wait_for_selector(".alert-error")
    check("wrong password shows error", "Incorrect" in page.inner_text(".alert-error"))
    errors.clear()  # the 401 console line is expected

    page.fill("input[type=password]", PASSWORD)
    page.click("button:has-text('Sign in')")
    page.wait_for_selector("text=Classroom utilization")
    check("dashboard loads after login", page.is_visible("h1:has-text('Dashboard')"))
    page.screenshot(path=f"{OUT}/01-dashboard.png", full_page=True)

    page.click("a.nav:has-text('Allocate classrooms')")
    page.wait_for_selector(".lecture-item")
    before = int(page.inner_text(".badge-warning"))
    page.locator(".lecture-item").first.click()
    page.wait_for_selector(".room-option")
    check("recommendations shown", page.locator(".room-option").count() > 0)
    page.screenshot(path=f"{OUT}/02-recommendations.png", full_page=True)
    page.locator(".room-option").first.locator("button:has-text('Select')").click()
    page.wait_for_selector(".modal")
    modal_text = page.inner_text(".modal")
    for cb in page.locator(".modal input[type=checkbox]").all():
        cb.check()
    page.screenshot(path=f"{OUT}/03-confirm.png")
    page.locator(".modal-foot button").last.click()
    page.wait_for_selector(".alert-success")
    check("allocation confirmed: " + page.inner_text(".alert-success"), "allocated to" in page.inner_text(".alert-success"))
    page.wait_for_timeout(500)
    after = int(page.inner_text(".badge-warning"))
    check(f"unassigned count dropped {before} -> {after}", after == before - 1)

    page.click("a.nav:has-text('Lectures')")
    page.wait_for_selector("h1:has-text('Lectures')")
    page.wait_for_selector("table")
    check("lectures page shows a tick for assigned", page.locator("text=✓").count() >= 1)

    page.click("a.nav:has-text('Timetables')")
    page.wait_for_selector("h1:has-text('Weekly timetables')")
    page.select_option(".filters select >> nth=0", index=1)
    page.wait_for_selector(".tt-block")
    check("faculty timetable renders blocks", page.locator(".tt-block").count() > 0)
    page.screenshot(path=f"{OUT}/04-timetable-faculty.png", full_page=True)
    page.click("button.tab:has-text('Classroom')")
    page.wait_for_selector(".filters .field > span:text-is('Classroom')")
    page.select_option(".filters select >> nth=0", index=1)
    page.wait_for_selector(".tt-free")
    check("classroom timetable shows free slots", page.locator(".tt-free").count() > 0)
    page.click("button.tab:has-text('Teacher')")
    page.wait_for_selector(".filters .field > span:text-is('Teacher')")
    page.select_option(".filters select >> nth=0", index=1)
    try:
        page.wait_for_selector(".tt", timeout=10000)
    except Exception:
        pass
    check("teacher timetable renders", page.is_visible(".tt"))

    page.click("a.nav:has-text('Reports')")
    page.wait_for_selector("h1:has-text('Reports')")
    for tab in ["Faculty allocation", "Classroom utilization", "Teacher schedules", "Weekly allocation",
                "Assigned / unassigned", "Capacity mismatches", "Classroom conflicts"]:
        page.click(f"button.tab:has-text('{tab}')")
        page.wait_for_selector(f".card h2:has-text('{tab}')")
        page.wait_for_timeout(300)
        check(f"report '{tab}' renders", not page.is_visible(".alert-error"))
    page.click("button.tab:has-text('Classroom utilization')")
    page.wait_for_timeout(300)
    page.screenshot(path=f"{OUT}/05-report-utilization.png", full_page=True)

    page.click("a.nav:has-text('History')")
    page.wait_for_selector("h1:has-text('Allocation history')")
    page.wait_for_selector("table")
    check("history shows the allocation", page.locator("text=Allocated").count() >= 1)

    for nav in ["Faculties", "Classrooms", "Teachers"]:
        page.click(f"a.nav:text-is('{nav}')")
        page.wait_for_selector(f"h1:text-is('{nav}')")
        page.wait_for_selector("table")
        check(f"{nav} page lists rows", page.locator("tbody tr").count() > 0)

    page.click("a.nav:has-text('Dashboard')")
    page.wait_for_selector("text=Recent allocation activity")
    # The dashboard first shows cached data, then refetches; wait for the new row.
    try:
        page.wait_for_selector(".card:has-text('Recent allocation activity') tbody tr", timeout=5000)
    except Exception:
        pass
    check("dashboard recent activity lists the allocation", page.locator(".card:has-text('Recent allocation activity') tbody tr").count() >= 1)
    page.screenshot(path=f"{OUT}/06-dashboard-after.png", full_page=True)

    browser.close()

print("\nconsole errors:", errors or "none")
failed = [n for n, ok in results if not ok]
print(f"{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed or errors else 0)
