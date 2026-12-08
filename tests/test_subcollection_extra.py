#!/usr/bin/env python3
"""추가 검증: (1) 새 소분류 생성이 DB에 저장·유지되는지, (2) 구버전(v1) 백업 복원 호환."""
import json
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://csc9405-star.github.io/collection-bookmark/"
SB = "https://yzyymojordiququfmcun.supabase.co"
KEY = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inl6eXltb2pv"
       "cmRpcXVxdWZtY3VuIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY3NDIzNjUsImV4cCI6MjExMjMxODM2NX0."
       "XUUkLOMqhI3V-_CM30RnxwBx3vfe9MkhyTtMjznpF4w")
TMP = Path(__file__).parent / "tmp"
TMP.mkdir(exist_ok=True)
NEW_SUB = "검증임시"

failures = []


def check(cond, label, detail=""):
    print(("  ok   " if cond else "  FAIL ") + label + (" " + detail if detail and not cond else ""))
    if not cond:
        failures.append(label)


def rest(path, method="GET", body=None, prefer=None):
    h = {"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
    if prefer:
        h["Prefer"] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(SB + "/rest/v1/" + path, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw.strip() else []


def main():
    rows = rest("bookmarks?select=*&order=created.desc")
    print(f"DB 카드 {len(rows)}장")

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, color_scheme="light")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(BASE, wait_until="load")
        page.wait_for_selector("#grid .card", timeout=25000)
        page.wait_for_timeout(800)

        print("\n== 새 소분류 만들기 (UI → DB 저장) ==")
        page.locator("#chips .chip", has_text="운동").first.click()
        page.wait_for_timeout(400)
        page.locator("#subchips .chip", has_text="+ 소분류").first.click()
        page.wait_for_timeout(300)
        page.fill("#newSubInput", NEW_SUB)
        page.locator("#newSubOk").click()
        page.wait_for_timeout(1800)
        chips = [" ".join(t.split()) for t in page.locator("#subchips .chip").all_inner_texts()]
        check(any(c.startswith(NEW_SUB) for c in chips), "새 소분류 칩 생성", str(chips))
        saved = rest("subcollections?select=parent,name&name=eq." + urllib.parse.quote(NEW_SUB))
        check(len(saved) == 1 and saved[0]["parent"] == "운동", "DB에 저장됨", str(saved))
        page.reload(wait_until="load")
        page.wait_for_selector("#subchips .chip", timeout=20000)
        page.wait_for_timeout(1200)
        chips = [" ".join(t.split()) for t in page.locator("#subchips .chip").all_inner_texts()]
        check(any(c.startswith(NEW_SUB) for c in chips), "새로고침 후에도 유지", str(chips))

        print("\n== 구버전(v1) 백업 복원 호환 ==")
        v1 = {"app": "insta-collection-bookmark", "version": 1, "clients": None,
              "collections": ["맛집·카페", "운동"],
              "items": [{k: v for k, v in r.items() if k != "subcollection"} for r in rows]}
        f = TMP / "backup-v1.json"
        f.write_text(json.dumps(v1, ensure_ascii=False, indent=2), encoding="utf-8")
        page.locator("#openImport").click()
        page.wait_for_selector("#importSheet.show", timeout=5000)
        page.set_input_files("#fileInput", str(f))
        page.wait_for_timeout(2500)
        res = " ".join(page.locator("#impres").inner_text().split())
        check("0장" in res and f"{len(rows)}장은 건너뜀" in res, "v1 백업: 중복 건너뜀", res)
        page.screenshot(path=str(Path(__file__).parent / "shots" / "sub-v1-import.png"))
        page.locator("#importSheet [data-close]").first.click()
        page.wait_for_timeout(500)
        after = rest("bookmarks?select=id")
        check(len(after) == len(rows), f"복원 후 카드 수 그대로 ({len(rows)})", str(len(after)))
        check(not errs, "콘솔 에러 없음", str(errs[:3]))
        ctx.close()
        b.close()

    print("\n== 정리: 임시 소분류 삭제 ==")
    rest("subcollections?parent=eq." + urllib.parse.quote("운동") + "&name=eq." + urllib.parse.quote(NEW_SUB),
         method="DELETE", prefer="return=minimal")
    left = rest("subcollections?select=name&name=eq." + urllib.parse.quote(NEW_SUB))
    check(len(left) == 0, "임시 소분류 삭제됨")

    print("\n=== RESULT ===")
    if failures:
        print(f"{len(failures)} FAILURE(S)")
        sys.exit(1)
    print("all extra checks passed")


if __name__ == "__main__":
    import urllib.parse  # noqa: E402
    main()
