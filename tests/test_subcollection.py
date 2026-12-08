#!/usr/bin/env python3
"""대분류 · 소분류 2단계 분류 검증 (Playwright).

Usage: python3 test_subcollection.py https://csc9405-star.github.io/collection-bookmark/
"""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8777/"
OUT = Path(__file__).parent / "shots"
OUT.mkdir(exist_ok=True)

SB = "https://yzyymojordiququfmcun.supabase.co"
KEY = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inl6eXltb2pv"
       "cmRpcXVxdWZtY3VuIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY3NDIzNjUsImV4cCI6MjExMjMxODM2NX0."
       "XUUkLOMqhI3V-_CM30RnxwBx3vfe9MkhyTtMjznpF4w")

EXPECT = {
    "녹음 (쌍촌동 심야 북카페)": "맛집·카페 › 광주",
    "장수장어숯불구이 (풍암동)": "맛집·카페 › 광주",
    "편백힐 치유의 숲 캠핑장 (전남 장성)": "캠핑·여행 › 전남",
    "케틀벨 1개 전신 9가지 루틴": "운동 › 케틀벨",
    "케틀벨 1개 전신 8동작 4라운드": "운동 › 케틀벨",
    "초보 식집사 쿠팡 기본템 · 꿀템 추천": "쇼핑·아이템 › 식물·원예",
    "생이끼 코케다마 만들기 (이끼볼)": "영감·기타 › 식물·원예",
}
TEST_TITLE = "소분류 검증용 카드 (삭제 예정)"
TEST_URL = "https://example.com/subcollection-check-20261209"

failures = []
notes = []


def check(cond, label, detail=""):
    if cond:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {detail}")
        failures.append(label + (" " + detail if detail else ""))


def rest(path):
    req = urllib.request.Request(SB + "/rest/v1/" + path,
                                 headers={"apikey": KEY, "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def db_count():
    return len(rest("bookmarks?select=id"))


def badges(page):
    out = {}
    for el in page.locator("#grid .card").all():
        title = el.locator(".ctitle").inner_text().strip()
        out[title] = " ".join(el.locator(".coltab").inner_text().split())
    return out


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
    page.wait_for_timeout(900)
    return ctx, page, console


def errors(console):
    return [c for c in console if c[0] in ("error", "pageerror")]


def main():
    base = db_count()
    notes.append(f"시작 시점 DB 카드 수: {base}")
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("\n== 390px light: 카드 전체, 대분류 › 소분류 badges ==")
        ctx, page, console = open_page(browser, 390, 844, "light")
        got = badges(page)
        check(len(got) == base, f"{base} cards loaded", str(len(got)))
        for title, want in EXPECT.items():
            check(got.get(title) == want, f"badge: {title} -> {want}", str(got.get(title)))
        check(f"카드 {base}장" in page.locator("#cntMain").inner_text(), f"header count {base}",
              page.locator("#cntMain").inner_text())

        print("\n== 대분류 → 소분류 칩 ==")
        check(page.locator("#subBar").is_hidden(), "sub chip row hidden on 전체")
        page.locator("#chips .chip", has_text="맛집·카페").first.click()
        page.wait_for_timeout(400)
        check(page.locator("#subBar").is_visible(), "sub chip row appears for 맛집·카페")
        subs = [" ".join(t.split()) for t in page.locator("#subchips .chip").all_inner_texts()]
        notes.append("맛집·카페 소분류 칩: " + " | ".join(subs))
        for want in ("전체", "광주", "전남", "전북", "인천", "부산", "서울·경기", "+ 소분류"):
            check(any(s.startswith(want) for s in subs), f"sub chip present: {want}", str(subs))
        page.locator("#subchips .chip", has_text="광주").first.click()
        page.wait_for_timeout(400)
        titles = [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]
        check(len(titles) == 2 and all(("녹음" in t or "장수장어" in t) for t in titles),
              "광주 sub filter -> 2 cards", str(titles))
        check("광주" in page.locator("#listLead").inner_text(), "lead shows 맛집·카페 › 광주",
              page.locator("#listLead").inner_text())
        page.screenshot(path=str(OUT / "sub-390-light.png"), full_page=True)

        print("\n== 대분류 변경 시 소분류 초기화 ==")
        page.locator("#chips .chip", has_text="운동").first.click()
        page.wait_for_timeout(400)
        subtext = " ".join(page.locator("#subchips .chip.on").first.inner_text().split())
        check(subtext.startswith("전체"), "sub filter reset to 전체 on 대분류 change", subtext)
        titles = [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]
        check(len(titles) == 2, "운동 -> 2 cards", str(titles))

        print("\n== 검색: 소분류명으로 검색 ==")
        page.locator("#chips .chip", has_text="전체").first.click()
        page.wait_for_timeout(300)
        page.fill("#q", "케틀벨")
        page.wait_for_timeout(500)
        titles = [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]
        check(len(titles) == 2 and all("케틀벨" in t for t in titles), "search 케틀벨 -> 2", str(titles))
        page.fill("#q", "전남")
        page.wait_for_timeout(500)
        titles = [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]
        check(len(titles) == 1 and "편백힐" in titles[0], "search 전남 -> 편백힐", str(titles))
        page.fill("#q", "")
        page.wait_for_timeout(400)

        print("\n== 새 카드: 맛집·카페 › 부산 (새 소분류 직접 입력) ==")
        page.locator("#chips .chip", has_text="전체").first.click()
        page.wait_for_timeout(300)
        page.locator("#fab").click()
        page.wait_for_selector("#formSheet.show", timeout=5000)
        page.fill("#fUrl", TEST_URL)
        page.fill("#fTitle", TEST_TITLE)
        page.locator("#colPick .cchip", has_text="맛집·카페").first.click()
        page.wait_for_timeout(300)
        subpicks = [" ".join(t.split()) for t in page.locator("#subPick .cchip").all_inner_texts()]
        check(any("광주" in s for s in subpicks) and any("새 소분류" in s for s in subpicks),
              "form shows sub chips for chosen 대분류", str(subpicks))
        page.locator("#subPick .cchip", has_text="새 소분류").first.click()
        page.fill("#formNewSubName", "부산")
        page.locator("#formNewSubOk").click()
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "sub-form-390.png"), full_page=True)
        page.locator("#formSubmit").click()
        page.wait_for_timeout(2200)
        got = badges(page)
        check(got.get(TEST_TITLE) == "맛집·카페 › 부산", "new card badge 맛집·카페 › 부산",
              str(got.get(TEST_TITLE)))

        print("\n== 새로고침 후 유지 ==")
        page.reload(wait_until="load")
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(1000)
        got = badges(page)
        check(got.get(TEST_TITLE) == "맛집·카페 › 부산", "card + sub survive reload",
              str(got.get(TEST_TITLE)))
        page.locator("#chips .chip", has_text="맛집·카페").first.click()
        page.wait_for_timeout(400)
        subs = [" ".join(t.split()) for t in page.locator("#subchips .chip").all_inner_texts()]
        check(any(s.startswith("부산") for s in subs), "부산 sub chip registered", str(subs))
        page.locator("#subchips .chip", has_text="부산").first.click()
        page.wait_for_timeout(400)
        titles = [t.strip() for t in page.locator("#grid .ctitle").all_inner_texts()]
        check(titles == [TEST_TITLE], "부산 filter -> only test card", str(titles))

        print("\n== 백업 JSON에 subcollection 포함 ==")
        with page.expect_download(timeout=15000) as dl:
            page.locator("#openImport").click()
            page.wait_for_timeout(500)
            page.locator("#backupBtn").click()
        path = dl.value.path()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        check(data.get("version") == 2, "backup version 2", str(data.get("version")))
        check(isinstance(data.get("subcollections"), list) and len(data["subcollections"]) >= 10,
              "backup lists subcollections", str(len(data.get("subcollections") or [])))
        check(any(i.get("subcollection") == "부산" for i in data["items"]),
              "backup items carry subcollection")
        page.locator("#importSheet [data-close]").first.click()
        page.wait_for_timeout(400)

        print("\n== 삭제 정리 ==")
        row = page.locator(f"#grid .card:has-text('{TEST_TITLE}')")
        row.locator("button[data-act='del']").click()
        page.wait_for_timeout(300)
        page.locator("#grid button[data-act='delok']").first.click()
        page.wait_for_timeout(1800)
        page.reload(wait_until="load")
        page.wait_for_timeout(1200)
        # 소분류 필터(맛집·카페 › 부산)가 남아 있으니 빈 화면이 정상
        page.wait_for_selector("#subchips .chip.on", timeout=20000)
        subon = page.locator("#subchips .chip.on").first.inner_text()
        check("부산" in subon, "sub filter survives reload", subon)
        check(page.locator("#grid .card").count() == 0, "no card left under 부산 filter")
        page.locator("#chips .chip", has_text="전체").first.click()
        page.wait_for_selector("#grid .card", timeout=20000)
        page.wait_for_timeout(700)
        got = badges(page)
        check(TEST_TITLE not in got, "test card gone after reload")
        check(len(got) == db_count(), f"back to DB count ({db_count()})", str(len(got)))

        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow (390)", str(ov))
        err = errors(console)
        check(not err, "no console errors (390 light)", str(err[:4]))
        ctx.close()

        print("\n== 390px dark ==")
        ctx, page, console = open_page(browser, 390, 844, "dark")
        page.locator("#chips .chip", has_text="맛집·카페").first.click()
        page.wait_for_timeout(500)
        check(page.locator("#subBar").is_visible(), "sub row visible (dark)")
        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow (390 dark)", str(ov))
        page.screenshot(path=str(OUT / "sub-390-dark.png"), full_page=True)
        err = errors(console)
        check(not err, "no console errors (390 dark)", str(err[:4]))
        ctx.close()

        print("\n== 1024px light ==")
        ctx, page, console = open_page(browser, 1024, 900, "light")
        page.locator("#chips .chip", has_text="운동").first.click()
        page.wait_for_timeout(500)
        check(page.locator("#subchips .chip").count() >= 3, "sub chips at 1024",
              str(page.locator("#subchips .chip").count()))
        ov = overflow(page)
        check(ov["doc"] <= 0 and ov["body"] <= 0, "no horizontal overflow (1024)", str(ov))
        page.screenshot(path=str(OUT / "sub-1024-light.png"), full_page=True)
        err = errors(console)
        check(not err, "no console errors (1024)", str(err[:4]))
        ctx.close()

        browser.close()

    print("\n== Supabase 잔여물 확인 ==")
    rows = rest("bookmarks?select=id,title,subcollection&order=created.desc")
    check(not any(TEST_TITLE in (r.get("title") or "") for r in rows), "no test row left in DB")
    check(not any("example.com" in (r.get("id") or "") for r in rows), "no test id left in DB")
    notes.append(f"종료 시점 DB 카드 수: {len(rows)} (시작 {base})")
    subs = rest("subcollections?select=parent,name&order=parent.asc")
    notes.append("등록된 소분류: " + ", ".join(f"{s['parent']}›{s['name']}" for s in subs))

    print("\n=== RESULT ===")
    for n in notes:
        print("note:", n)
    if failures:
        print(f"{len(failures)} FAILURE(S)")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
