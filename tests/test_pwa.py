#!/usr/bin/env python3
"""Playwright checks for the collection-bookmark PWA.

Usage: python3 test_pwa.py http://127.0.0.1:8765/
"""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/"
OUT = Path(__file__).parent / "shots"
OUT.mkdir(exist_ok=True)

TITLES = [
    "생이끼 코케다마 만들기 (이끼볼)",
    "초보 식집사 쿠팡 기본템 · 꿀템 추천",
    "편백힐 치유의 숲 캠핑장 (전남 장성)",
    "케틀벨 1개 전신 9가지 루틴",
    "장수장어숯불구이 (풍암동)",
    "녹음 (쌍촌동 심야 북카페)",
]

failures = []
notes = []


def check(cond, label, detail=""):
    if cond:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {detail}")
        failures.append(label + (" " + detail if detail else ""))


def new_page(browser, width, height, scheme):
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=2,
        color_scheme=scheme,
        permissions=["clipboard-read", "clipboard-write"],
        is_mobile=(width < 600),
        has_touch=(width < 600),
        locale="ko-KR",
    )
    external = []

    def route(r):
        url = r.request.url
        if url.startswith(BASE.rstrip("/")):
            r.continue_()
        elif url.startswith(("http://127.0.0.1", "http://localhost", "file:")):
            r.continue_()
        else:
            external.append(url)
            r.abort()

    ctx.route("**/*", route)
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    return ctx, page, errors, external


def overflow(page):
    return page.evaluate(
        """() => ({
            doc: document.documentElement.scrollWidth,
            body: document.body.scrollWidth,
            win: window.innerWidth
        })"""
    )


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ---------- mobile light 390 ----------
        print("\n[390 light]")
        ctx, page, errors, external = new_page(browser, 390, 844, "light")
        resp = page.goto(BASE, wait_until="networkidle")
        check(resp is not None and resp.status == 200, "page 200", str(resp.status if resp else None))
        page.wait_for_selector(".card")

        cards = page.locator(".card")
        check(cards.count() == len(TITLES), "seed card count", f"got {cards.count()}")

        titles = page.locator(".ctitle").all_inner_texts()
        check(titles == TITLES, "seed titles & order", str(titles))

        chips = page.locator("#chips .chip").all_inner_texts()
        chip_text = " | ".join(chips)
        for col in ["전체", "즐겨찾기", "맛집·카페", "쇼핑·아이템", "영감·기타", "운동", "캠핑·여행"]:
            check(col in chip_text, f"collection chip {col}", chip_text)

        # every card is a real anchor
        anchors = page.eval_on_selector_all(
            ".card .open",
            "els => els.map(e => ({tag:e.tagName, href:e.getAttribute('href'), target:e.getAttribute('target'), rel:e.getAttribute('rel')}))",
        )
        check(all(a["tag"] == "A" for a in anchors), "cards use <a>")
        check(all(a["target"] == "_blank" for a in anchors), "cards target=_blank")
        check(all("noopener" in (a["rel"] or "") for a in anchors), "cards rel=noopener")
        check(
            all(a["href"].startswith("https://") for a in anchors),
            "cards have absolute https href",
            str([a["href"] for a in anchors]),
        )

        check(page.locator("a[href^='prompt:']").count() == 0, "no prompt: links left")
        check(page.locator("#noStatic").count() == 0, "old noStatic notice removed")

        o = overflow(page)
        check(o["doc"] <= o["win"] and o["body"] <= o["win"], "no horizontal overflow (390)", str(o))

        page.screenshot(path=str(OUT / "390-light-list.png"), full_page=True)

        # card click opens the cleaned URL in a new tab
        before = len(external)
        with ctx.expect_page() as pop:
            page.locator(".card").first.locator(".open").click()
        popup = pop.value
        page.wait_for_timeout(300)
        opened = external[before] if len(external) > before else ""
        notes.append(("first card open attempt", opened))
        check(opened == "https://www.instagram.com/reel/DgpTt7Vii5o/", "card click opens instagram url", opened)
        popup.close()

        # copy button
        page.locator(".card").first.locator("[data-act='copy']").click()
        page.wait_for_timeout(350)
        clip = page.evaluate("navigator.clipboard.readText()")
        check(clip == "https://www.instagram.com/reel/DgpTt7Vii5o/", "copy button -> clipboard", clip)
        toast = page.locator("#toast").inner_text()
        check("복사" in toast, "copy toast shown", toast)

        # add a new card (threads with tracking params -> cleaned)
        page.locator("#fab").click()
        page.wait_for_selector("#formSheet.show")
        page.screenshot(path=str(OUT / "390-light-form.png"))
        page.fill("#fUrl", "https://www.threads.com/@me/post/ABC123?xmt=abc&utm_source=ig")
        page.fill("#fTitle", "테스트 스레드 글")
        page.fill("#fTags", "테스트, 스레드")
        page.fill("#fMemo", "새 링크 열기·복사 확인용")
        # new collection
        page.locator("#colPick [data-col='__new']").click()
        page.fill("#formNewColName", "테스트함")
        page.locator("#formNewColOk").click()
        page.locator("#formSheet #formSubmit").click()
        page.wait_for_timeout(400)
        page.wait_for_selector(".card")

        cards = page.locator(".card")
        check(cards.count() == len(TITLES) + 1, "card added", f"got {cards.count()}")
        new_card = page.locator(".card").first
        new_href = new_card.locator(".open").get_attribute("href")
        check(
            new_href == "https://www.threads.com/@me/post/ABC123",
            "new card href cleaned (xmt/utm removed)",
            str(new_href),
        )
        check("테스트함" in " ".join(page.locator("#chips .chip").all_inner_texts()), "new collection chip")

        before = len(external)
        with ctx.expect_page() as pop2:
            new_card.locator(".open").click()
        popup2 = pop2.value
        page.wait_for_timeout(300)
        opened2 = external[before] if len(external) > before else ""
        notes.append(("new card open attempt", opened2))
        check(opened2 == "https://www.threads.com/@me/post/ABC123", "new card click opens threads", opened2)
        popup2.close()

        new_card.locator("[data-act='copy']").click()
        page.wait_for_timeout(300)
        clip2 = page.evaluate("navigator.clipboard.readText()")
        check(clip2 == "https://www.threads.com/@me/post/ABC123", "new card copy", clip2)

        # search
        page.fill("#q", "이끼")
        page.wait_for_timeout(250)
        check(page.locator(".card").count() == 1, "search '이끼' -> 1", str(page.locator(".card").count()))
        lead = page.locator("#listLead").inner_text()
        check("검색 결과" in lead, "search lead text", lead)
        page.screenshot(path=str(OUT / "390-light-search.png"), full_page=True)
        page.fill("#q", "스레드")
        page.wait_for_timeout(250)
        check(page.locator(".card").count() == 1, "search platform name '스레드' -> 1", str(page.locator(".card").count()))
        page.locator("#qclear").click()
        page.wait_for_timeout(200)
        check(page.locator(".card").count() == len(TITLES) + 1, "clear search restores list")

        # collection filter
        page.locator("#chips .chip", has_text="캠핑·여행").click()
        page.wait_for_timeout(250)
        check(page.locator(".card").count() == 1, "filter 캠핑·여행 -> 1", str(page.locator(".card").count()))
        check("편백힐" in page.locator(".ctitle").first.inner_text(), "filter content")
        page.locator("#chips .chip", has_text="전체").click()
        page.wait_for_timeout(200)

        # platform filter
        page.locator("#pfbar .pfchip", has_text="인스타").click()
        page.wait_for_timeout(250)
        check(page.locator(".card").count() == len(TITLES), "platform filter 인스타", str(page.locator(".card").count()))
        page.locator("#pfbar .pfchip", has_text="전체").click()
        page.wait_for_timeout(200)

        # favourite toggle
        page.locator(".card").first.locator("[data-act='fav']").click()
        page.wait_for_timeout(250)
        check(page.locator(".card").first.locator("[data-act='fav'].on").count() == 1, "favourite on")
        page.locator("#chips .chip", has_text="즐겨찾기").click()
        page.wait_for_timeout(200)
        check(page.locator(".card").count() == 1, "favourite filter")
        page.locator("#chips .chip", has_text="전체").click()
        page.wait_for_timeout(200)

        # edit + delete flow (undoable confirm)
        page.locator(".card").first.locator("[data-act='edit']").click()
        page.wait_for_selector("#formSheet.show")
        page.fill("#fTitle", "테스트 스레드 글 (수정)")
        page.locator("#formSheet #formSubmit").click()
        page.wait_for_timeout(350)
        check("(수정)" in page.locator(".card").first.inner_text(), "edit saved")
        page.locator(".card").first.locator("[data-act='del']").click()
        page.wait_for_timeout(200)
        check(page.locator(".cfoot.confirm").count() == 1, "delete confirm bar")
        page.locator("[data-act='delno']").click()
        page.wait_for_timeout(200)
        check(page.locator(".card").count() == len(TITLES) + 1, "delete cancelled")

        # import dialog + backup click (download)
        page.locator("#openImport").click()
        page.wait_for_selector("#importSheet.show")
        page.screenshot(path=str(OUT / "390-light-import.png"))
        with page.expect_download() as dl:
            page.locator("#backupBtn").click()
        d = dl.value
        notes.append(("backup filename", d.suggested_filename))
        check(d.suggested_filename.startswith("collection-bookmark-"), "backup download", d.suggested_filename)
        check(page.locator("#importSheet a[href^='prompt:']").count() == 0, "import sheet prompt link removed")
        page.locator("#importSheet [data-close]").click()
        page.wait_for_timeout(200)

        # manifest + icons
        man = page.evaluate("fetch('manifest.webmanifest').then(r => r.json())")
        check(man.get("name") == "컬렉션 북마크", "manifest name", str(man.get("name")))
        check(man.get("short_name") == "북마크", "manifest short_name", str(man.get("short_name")))
        check(man.get("display") == "standalone", "manifest display")
        check(man.get("start_url") == "./", "manifest start_url", str(man.get("start_url")))
        check(man.get("theme_color") == "#FAF7F2", "manifest theme_color", str(man.get("theme_color")))
        check(man.get("background_color") == "#FAF7F2", "manifest background_color", str(man.get("background_color")))
        meta = page.evaluate(
            """() => {
              const g = n => { const e = document.querySelector(n); return e ? (e.content || e.getAttribute('href')) : null; };
              return {
                capable: g('meta[name=apple-mobile-web-app-capable]'),
                status: g('meta[name=apple-mobile-web-app-status-bar-style]'),
                title: g('meta[name=apple-mobile-web-app-title]'),
                icon: g('link[rel=apple-touch-icon]'),
                manifest: g('link[rel=manifest]')
              };
            }"""
        )
        check(meta["capable"] == "yes", "apple-mobile-web-app-capable", str(meta))
        check(meta["status"] == "default", "status-bar-style default")
        check(meta["title"] == "북마크", "apple-mobile-web-app-title")
        check(meta["icon"] == "apple-touch-icon.png", "apple-touch-icon href")
        check(meta["manifest"] == "manifest.webmanifest", "manifest href")

        check(not errors, "no console errors (390 light)", str(errors[:5]))
        ctx.close()

        # ---------- mobile dark 390 ----------
        print("\n[390 dark]")
        ctx, page, errors, external = new_page(browser, 390, 844, "dark")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".card")
        check(page.locator(".card").count() == len(TITLES), "dark: seed cards")
        o = overflow(page)
        check(o["doc"] <= o["win"], "dark: no horizontal overflow", str(o))
        bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
        check(bg in ("rgb(20, 19, 23)",), "dark background applied", bg)
        page.screenshot(path=str(OUT / "390-dark-list.png"), full_page=True)
        page.locator("#fab").click()
        page.wait_for_selector("#formSheet.show")
        page.screenshot(path=str(OUT / "390-dark-form.png"))
        check(not errors, "no console errors (390 dark)", str(errors[:5]))
        ctx.close()

        # ---------- desktop 1024 ----------
        print("\n[1024 desktop]")
        ctx, page, errors, external = new_page(browser, 1024, 900, "light")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".card")
        cols = page.evaluate("getComputedStyle(document.querySelector('.grid')).gridTemplateColumns")
        check(len(cols.split(" ")) >= 2, "desktop grid is multi-column", cols)
        o = overflow(page)
        check(o["doc"] <= o["win"], "desktop: no horizontal overflow", str(o))
        page.screenshot(path=str(OUT / "1024-light-list.png"), full_page=True)
        page.locator("#fab").click()
        page.wait_for_selector("#formSheet.show")
        page.screenshot(path=str(OUT / "1024-light-form.png"))
        check(not errors, "no console errors (1024)", str(errors[:5]))
        ctx.close()

        # ---------- narrow 320 ----------
        print("\n[320 narrow]")
        ctx, page, errors, external = new_page(browser, 320, 700, "light")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".card")
        o = overflow(page)
        check(o["doc"] <= o["win"], "320: no horizontal overflow", str(o))
        page.screenshot(path=str(OUT / "320-light-list.png"), full_page=True)
        check(not errors, "no console errors (320)", str(errors[:5]))
        ctx.close()

        browser.close()

    print("\nnotes:")
    for k, v in notes:
        print(" ", k, "=", v)
    print("\nRESULT:", "PASS" if not failures else f"FAIL ({len(failures)})")
    for f in failures:
        print("  -", f)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(run())
