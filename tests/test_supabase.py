#!/usr/bin/env python3
"""Supabase-backed collection-bookmark PWA checks.

Usage: python3 test_supabase.py https://csc9405-star.github.io/collection-bookmark/
"""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8777/"
OUT = Path(__file__).parent / "shots"
OUT.mkdir(exist_ok=True)

SEED_TITLES = [
    "케틀벨 1개 전신 8동작 4라운드",
    "생이끼 코케다마 만들기 (이끼볼)",
    "초보 식집사 쿠팡 기본템 · 꿀템 추천",
    "편백힐 치유의 숲 캠핑장 (전남 장성)",
    "케틀벨 1개 전신 9가지 루틴",
    "장수장어숯불구이 (풍암동)",
    "녹음 (쌍촌동 심야 북카페)",
]
TEST_TITLE = "PWA 검증용 테스트 카드 (삭제 예정)"
TEST_URL = "https://example.com/pwa-check-20261209"

failures = []
notes = []


def check(cond, label, detail=""):
    if cond:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {detail}")
        failures.append(label + (" " + detail if detail else ""))


def cards(page):
    return page.locator("#grid .card")


def titles(page):
    return [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]


def overflow(page):
    return page.evaluate(
        """() => ({doc: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                   body: document.body.scrollWidth - document.body.clientWidth})"""
    )


def open_page(browser, width, height, scheme):
    ctx = browser.new_context(viewport={"width": width, "height": height},
                              color_scheme=scheme, device_scale_factor=2,
                              is_mobile=width < 600, has_touch=width < 600)
    page = ctx.new_page()
    console = []
    page.on("console", lambda m: console.append((m.type, m.text)))
    page.on("pageerror", lambda e: console.append(("pageerror", str(e))))
    page.goto(BASE, wait_until="load")
    page.wait_for_selector("#grid .card", timeout=25000)
    page.wait_for_timeout(700)
    return ctx, page, console


def errors(console):
    return [c for c in console if c[0] in ("error", "pageerror")]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("\n== 390px light ==")
        ctx, page, console = open_page(browser, 390, 844, "light")
        got = titles(page)
        check(len(got) == 7, "7 cards loaded from Supabase", str(got))
        check(got[:1] == ["케틀벨 1개 전신 8동작 4라운드"], "newest first", str(got[:2]))
        for t in SEED_TITLES:
            check(t in got, f"card present: {t}")
        chips = page.locator("#chips .chip").all_inner_texts()
        check(any("운동" in c for c in chips), "운동 collection chip", str(chips))
        check(any("캠핑·여행" in c for c in chips), "캠핑·여행 collection chip", str(chips))
        check("카드 7장" in page.locator("#cntMain").inner_text(), "header count = 7",
              page.locator("#cntMain").inner_text())
        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow", str(ov))
        page.screenshot(path=str(OUT / "sb-mobile-light.png"), full_page=True)

        print("\n== add a card ==")
        page.locator("#fab").click()
        page.wait_for_selector("#formSheet.show", timeout=5000)
        page.fill("#fUrl", TEST_URL)
        page.fill("#fTitle", TEST_TITLE)
        page.fill("#fTags", "테스트,검증")
        page.fill("#fMemo", "Supabase 연동 확인용")
        page.locator("#formSubmit").click()
        page.wait_for_timeout(2500)
        got = titles(page)
        check(TEST_TITLE in got, "new card appears", str(got[:3]))
        check("카드 8장" in page.locator("#cntMain").inner_text(), "count = 8",
              page.locator("#cntMain").inner_text())

        print("\n== reload keeps it (DB persistence) ==")
        page.reload(wait_until="load")
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(800)
        got = titles(page)
        check(TEST_TITLE in got, "card survives reload", str(got[:3]))
        row = page.locator(f"#grid .card:has-text('{TEST_TITLE}')")
        cid = row.get_attribute("data-id")
        notes.append(f"test card id: {cid}")

        print("\n== favourite toggle persists ==")
        row.locator("button[data-act='fav']").click()
        page.wait_for_timeout(1500)
        check(row.locator("button[data-act='fav']").get_attribute("aria-pressed") == "true",
              "fav on after click")
        page.reload(wait_until="load")
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(800)
        row = page.locator(f"#grid .card:has-text('{TEST_TITLE}')")
        check(row.locator("button[data-act='fav']").get_attribute("aria-pressed") == "true",
              "fav survives reload")
        favcount = page.locator("#cntSub").inner_text()
        check("1" in favcount, "header favourite count 1", favcount)

        print("\n== edit persists ==")
        row.locator("button[data-act='edit']").click()
        page.wait_for_selector("#formSheet.show", timeout=5000)
        page.fill("#fTitle", TEST_TITLE + " (수정)")
        page.locator("#formSubmit").click()
        page.wait_for_timeout(2000)
        page.reload(wait_until="load")
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(800)
        got = titles(page)
        check((TEST_TITLE + " (수정)") in got, "edited title survives reload", str(got[:3]))

        print("\n== collection filter ==")
        page.locator("#chips .chip", has_text="운동").first.click()
        page.wait_for_timeout(500)
        got = titles(page)
        check(len(got) == 2 and all("케틀벨" in t for t in got), "운동 filter shows 2 kettlebell cards", str(got))
        page.locator("#chips .chip", has_text="전체").first.click()
        page.wait_for_timeout(400)

        print("\n== delete ==")
        row = page.locator(f"#grid .card:has-text('{TEST_TITLE}')")
        row.locator("button[data-act='del']").click()
        page.wait_for_timeout(300)
        page.locator("#grid button[data-act='delok']").first.click()
        page.wait_for_timeout(1800)
        got = titles(page)
        check(not any(TEST_TITLE in t for t in got), "card gone after delete", str(got))
        page.reload(wait_until="load")
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(800)
        got = titles(page)
        check(not any(TEST_TITLE in t for t in got), "deleted card stays gone after reload")
        check(len(got) == 7, "back to 7 cards", str(len(got)))
        for t in SEED_TITLES:
            check(t in got, f"seed intact: {t}")

        print("\n== refresh button ==")
        page.locator("#refresh").click()
        page.wait_for_timeout(1500)
        check(cards(page).count() == 7, "refresh keeps 7 cards")

        err = errors(console)
        check(not err, "no console errors (390px)", str(err[:4]))
        ctx.close()

        print("\n== 1024px dark ==")
        ctx, page, console = open_page(browser, 1024, 900, "dark")
        check(cards(page).count() == 7, "7 cards at 1024px", str(cards(page).count()))
        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow (1024)", str(ov))
        page.screenshot(path=str(OUT / "sb-wide-dark.png"), full_page=True)
        err = errors(console)
        check(not err, "no console errors (1024px)", str(err[:4]))
        ctx.close()

        print("\n== 360px light ==")
        ctx, page, console = open_page(browser, 360, 780, "light")
        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow (360)", str(ov))
        check(cards(page).count() == 7, "7 cards at 360px", str(cards(page).count()))
        ctx.close()

        browser.close()

    print("\n=== RESULT ===")
    for n in notes:
        print("note:", n)
    if failures:
        print(f"{len(failures)} FAILURE(S)")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
