#!/usr/bin/env python3
"""분류(대분류·소분류) 칩 세로 배치 검증 (읽기 전용, DB 쓰기 없음).

- 가로 스크롤이 없어야 한다: #chips / #subchips 의 scrollWidth <= clientWidth, 문서 가로 넘침 0
- 칩이 여러 줄로 감겨(wrap) 한눈에 보여야 한다
- 칩 클릭 → 필터링이 그대로 동작해야 한다
- 스크롤하면 분류 그리드가 한 줄 요약으로 접히고, 요약줄을 누르면 다시 펼쳐져야 한다
- 라이트/다크, 360·390·1024px

Usage: python3 test_chipwrap.py https://csc9405-star.github.io/collection-bookmark/
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8777/"
OUT = Path(__file__).parent / "shots"
OUT.mkdir(exist_ok=True)

failures = []
notes = []


def check(cond, label, detail=""):
    if cond:
        print(f"  ok   {label}")
    else:
        print(f"  FAIL {label} {detail}")
        failures.append(label + (" " + detail if detail else ""))


def metric(page):
    return page.evaluate("""() => {
        const top = document.querySelector('.top');
        const chips = document.querySelector('#chips');
        const sub = document.querySelector('#subchips');
        const sum = document.querySelector('#filterSum');
        const rows = new Set([...chips.children].map(c => Math.round(c.getBoundingClientRect().top)));
        const subRows = new Set([...sub.children].map(c => Math.round(c.getBoundingClientRect().top)));
        const clip = [...chips.children].filter(c => {
            const r = c.getBoundingClientRect();
            return r.left < -0.5 || r.right > window.innerWidth + 0.5;
        }).length;
        return {
            topH: Math.round(top.getBoundingClientRect().height),
            rows: rows.size,
            subRows: subRows.size,
            chips: chips.children.length,
            chipCount: chips.querySelectorAll('.chip').length,
            chipScrollW: chips.scrollWidth, chipClientW: chips.clientWidth,
            subScrollW: sub.scrollWidth, subClientW: sub.clientWidth,
            wrap: getComputedStyle(chips).flexWrap,
            overflowX: getComputedStyle(chips).overflowX,
            clipped: clip,
            folded: top.classList.contains('folded'),
            sumHidden: sum.hidden,
            sumText: document.querySelector('#filterSumText').textContent,
            sumN: document.querySelector('#filterSumN').textContent,
            docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            scrollY: Math.round(window.scrollY),
            cards: document.querySelectorAll('#grid .card').length,
            minChipH: Math.min(...[...chips.querySelectorAll('.chip')].map(c => Math.round(c.getBoundingClientRect().height))),
        };
    }""")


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
    with sync_playwright() as p:
        browser = p.chromium.launch()

        print("\n== 390px light: 분류가 세로로 펼쳐짐 ==")
        ctx, page, console = open_page(browser, 390, 844, "light")
        m = metric(page)
        notes.append(f"390 top: {m}")
        check(m["wrap"] == "wrap", "대분류 칩 flex-wrap: wrap", m["wrap"])
        check(m["overflowX"] in ("visible", "hidden"), "대분류 칩 가로 스크롤 없음(overflow-x)", m["overflowX"])
        check(m["chipScrollW"] <= m["chipClientW"] + 1, "대분류 scrollWidth <= clientWidth",
              f'{m["chipScrollW"]}/{m["chipClientW"]}')
        check(m["docOverflow"] <= 0, "문서 가로 넘침 없음 (390)", str(m["docOverflow"]))
        check(m["rows"] >= 3, "대분류가 여러 줄로 감김", f'{m["rows"]} rows')
        check(m["clipped"] == 0, "칩이 화면 밖으로 잘리지 않음", str(m["clipped"]))
        check(m["chipCount"] >= 12, "대분류 칩 12개 이상 보임", str(m["chipCount"]))
        check(m["minChipH"] >= 26, "칩 최소 높이 26px 이상(누르기 편함)", str(m["minChipH"]))
        check(m["sumHidden"] is True, "맨 위에서는 요약줄 숨김")
        check(m["topH"] < 360, "헤더 높이가 화면 절반 미만 (390)", f'{m["topH"]}px / 844')
        page.screenshot(path=str(OUT / "chipwrap-390-light.png"), full_page=False)

        print("\n== 대분류 → 소분류 ==")
        before = page.locator("#grid .card").count()
        page.locator("#chips .chip", has_text="맛집·카페").first.click()
        page.wait_for_timeout(700)
        m = metric(page)
        notes.append(f"390 맛집·카페: {m}")
        check(m["subRows"] >= 1, "소분류 칩 보임", f'{m["subRows"]} rows')
        check(m["subScrollW"] <= m["subClientW"] + 1, "소분류 scrollWidth <= clientWidth",
              f'{m["subScrollW"]}/{m["subClientW"]}')
        check(m["docOverflow"] <= 0, "소분류 펼친 상태 가로 넘침 없음", str(m["docOverflow"]))
        check(m["cards"] == 2 and before > 2, "맛집·카페 필터 → 2장", f'{m["cards"]} / before {before}')
        check(page.locator("#chips .chip.on").first.inner_text().startswith("맛집·카페"), "선택 칩 표시")
        page.screenshot(path=str(OUT / "chipwrap-390-sub.png"), full_page=False)

        print("\n== 스크롤: 한 줄로 접힘 ==")
        page.locator("#chips .chip", has_text="식물·원예").first.click()
        page.wait_for_timeout(700)
        check(metric(page)["cards"] == 11, "식물·원예 → 11장", str(metric(page)["cards"]))
        page.evaluate("window.scrollTo(0, 900)")
        page.wait_for_timeout(900)
        m = metric(page)
        notes.append(f"390 scrolled: {m}")
        check(m["folded"] is True, "스크롤하면 분류 그리드 접힘", str(m))
        check(m["sumHidden"] is False, "한 줄 요약줄 표시")
        check(m["topH"] <= 190, "접힌 헤더가 얇음", f'{m["topH"]}px')
        check("식물·원예" in m["sumText"], "요약줄에 현재 분류", m["sumText"])
        check(m["sumN"] == "11", "요약줄에 현재 장수", m["sumN"])
        check(m["scrollY"] > 400, "접힐 때 스크롤이 튀지 않음", str(m["scrollY"]))
        check(m["docOverflow"] <= 0, "접힌 상태 가로 넘침 없음", str(m["docOverflow"]))
        page.screenshot(path=str(OUT / "chipwrap-390-folded.png"), full_page=False)

        print("\n== 요약줄 누르면 다시 펼쳐짐 ==")
        page.locator("#filterSum").click()
        page.wait_for_timeout(800)
        m = metric(page)
        check(m["folded"] is False, "요약줄 클릭 → 펼쳐짐", str(m["folded"]))
        check(m["sumHidden"] is True, "요약줄 다시 숨김")
        check(m["rows"] >= 3, "대분류 그리드 복귀", f'{m["rows"]} rows')
        page.screenshot(path=str(OUT / "chipwrap-390-expanded.png"), full_page=False)

        print("\n== 다시 맨 위로 ==")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        m = metric(page)
        check(m["folded"] is False and m["sumHidden"] is True, "맨 위에서 펼친 상태 유지", str(m))
        # 즐겨찾기 칩도 세로 배치 안에서 동작
        page.locator("#chips .chip", has_text="즐겨찾기").first.click()
        page.wait_for_timeout(600)
        m = metric(page)
        check(m["docOverflow"] <= 0, "즐겨찾기 필터 가로 넘침 없음", str(m["docOverflow"]))
        page.locator("#chips .chip", has_text="전체").first.click()
        page.wait_for_timeout(600)
        check(metric(page)["cards"] == before, "전체 복귀", str(metric(page)["cards"]))
        err = errors(console)
        check(not err, "콘솔 에러 없음 (390 light)", str(err[:3]))
        ctx.close()

        print("\n== 390px dark ==")
        ctx, page, console = open_page(browser, 390, 844, "dark")
        m = metric(page)
        check(m["rows"] >= 3 and m["docOverflow"] <= 0, "다크: 세로 배치·넘침 없음", str(m))
        page.locator("#chips .chip", has_text="식물·원예").first.click()
        page.wait_for_timeout(700)
        m = metric(page)
        check(m["cards"] == 11, "다크: 식물·원예 → 11장", str(m["cards"]))
        page.screenshot(path=str(OUT / "chipwrap-390-dark.png"), full_page=False)
        page.evaluate("window.scrollTo(0, 900)")
        page.wait_for_timeout(900)
        m = metric(page)
        check(m["folded"] and m["topH"] <= 190, "다크: 스크롤 시 접힘", str(m))
        page.screenshot(path=str(OUT / "chipwrap-390-dark-folded.png"), full_page=False)
        err = errors(console)
        check(not err, "콘솔 에러 없음 (390 dark)", str(err[:3]))
        ctx.close()

        print("\n== 360px light ==")
        ctx, page, console = open_page(browser, 360, 780, "light")
        m = metric(page)
        notes.append(f"360 top: {m}")
        check(m["chipScrollW"] <= m["chipClientW"] + 1, "360: scrollWidth <= clientWidth",
              f'{m["chipScrollW"]}/{m["chipClientW"]}')
        check(m["clipped"] == 0, "360: 칩 잘림 없음", str(m["clipped"]))
        check(m["docOverflow"] <= 0, "360: 문서 가로 넘침 없음", str(m["docOverflow"]))
        check(m["rows"] >= 4, "360: 여러 줄로 감김", f'{m["rows"]} rows')
        page.screenshot(path=str(OUT / "chipwrap-360-light.png"), full_page=False)
        ctx.close()

        print("\n== 1024px light ==")
        ctx, page, console = open_page(browser, 1024, 900, "light")
        m = metric(page)
        notes.append(f"1024: {m}")
        check(m["docOverflow"] <= 0, "1024: 가로 넘침 없음", str(m["docOverflow"]))
        check(m["sumHidden"] is True, "1024: 접힘 요약줄은 쓰지 않음")
        page.evaluate("window.scrollTo(0, 700)")
        page.wait_for_timeout(600)
        check(metric(page)["folded"] is False, "1024: 스크롤해도 접히지 않음")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(400)
        page.locator("#chips .chip", has_text="운동").first.click()
        page.wait_for_timeout(600)
        check(metric(page)["cards"] == 5, "1024: 운동 → 5장", str(metric(page)["cards"]))
        page.screenshot(path=str(OUT / "chipwrap-1024-light.png"), full_page=False)
        err = errors(console)
        check(not err, "콘솔 에러 없음 (1024)", str(err[:3]))
        ctx.close()

        browser.close()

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
