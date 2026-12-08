#!/usr/bin/env python3
"""JSON 가져오기·백업 왕복 검증 (Instagram saved_posts.json 형식 + 앱 백업 파일)."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://csc9405-star.github.io/collection-bookmark/"
TMP = Path(__file__).parent / "tmp"
TMP.mkdir(exist_ok=True)

INSTA = {
    "saved_saved_media": [
        {
            "title": "https://www.instagram.com/reel/NEWCARD01/",
            "string_map_data": {"Saved on": {"timestamp": 1765000000}, "Collection": {"value": "가져온컬렉션"}},
        },
        {
            "title": "https://www.instagram.com/reel/NEWCARD02/?igsh=zzz",
            "string_map_data": {"Saved on": {"timestamp": 1765000100}},
        },
    ]
}
insta_path = TMP / "saved_posts.json"
insta_path.write_text(json.dumps(INSTA, ensure_ascii=False), encoding="utf-8")

fails = []


def cleanup():
    """테스트로 Supabase에 넣은 카드·컬렉션을 지운다."""
    import re
    import urllib.parse
    import urllib.request

    html = (Path(__file__).parent.parent / "index.html").read_text(encoding="utf-8")
    url = re.search(r"var SB_URL = '([^']+)'", html).group(1)
    key = re.search(r"var SB_KEY = '([^']+)'", html).group(1)
    hdr = {"apikey": key, "Authorization": "Bearer " + key, "Prefer": "return=minimal"}

    def call(path, method):
        req = urllib.request.Request(url + "/rest/v1/" + path, method=method, headers=hdr)
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status

    ids = []
    q = "bookmarks?select=id,url&url=like.*NEWCARD*"
    with urllib.request.urlopen(urllib.request.Request(url + "/rest/v1/" + q, headers=hdr), timeout=20) as r:
        ids = [row["id"] for row in json.load(r)]
    for i in ids:
        call("bookmarks?id=eq." + urllib.parse.quote(i), "DELETE")
    call("collections?name=eq." + urllib.parse.quote("가져온컬렉션"), "DELETE")
    print(f"  cleanup: removed {len(ids)} test card(s) + 가져온컬렉션")


def check(ok, label, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label + (" | " + str(detail) if detail else ""))
    if not ok:
        fails.append(label)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".card")
        base_n = page.locator(".card").count()

        print("[Instagram saved_posts.json 가져오기]")
        page.locator("#openImport").click()
        page.wait_for_selector("#importSheet.show")
        page.set_input_files("#fileInput", str(insta_path))
        page.wait_for_function("document.querySelector('#impres').textContent.includes('장')")
        res = page.locator("#impres").inner_text()
        check("2장" in res, "impres reports 2 added", res.replace("\n", " / "))
        check("가져온컬렉션" in res, "collection carried over", res.replace("\n", " / "))
        page.locator("#importSheet [data-close]").click()
        page.wait_for_timeout(300)
        check(page.locator(".card").count() == base_n + 2, "2 cards imported", page.locator(".card").count())
        hrefs = page.eval_on_selector_all(".card .open", "els => els.map(e => e.getAttribute('href'))")
        check("https://www.instagram.com/reel/NEWCARD02/" in hrefs, "igsh stripped on import", hrefs[:3])
        check("가져온컬렉션" in " ".join(page.locator("#chips .chip").all_inner_texts()), "new collection chip from import")

        print("[백업 파일 왕복]")
        with page.expect_download() as dl:
            page.locator("#openImport").click()
            page.wait_for_selector("#importSheet.show")
            page.locator("#backupBtn").click()
        path = TMP / "backup.json"
        dl.value.save_as(str(path))
        data = json.loads(path.read_text(encoding="utf-8"))
        check(data.get("app") == "insta-collection-bookmark", "backup payload app field", data.get("app"))
        check(len(data.get("items", [])) == base_n + 2, "backup item count", len(data.get("items", [])))

        # 같은 파일을 다시 넣으면 중복으로 건너뜀
        page.set_input_files("#fileInput", str(path))
        page.wait_for_function("document.querySelector('#impres').textContent.includes('건너뜀')")
        res2 = page.locator("#impres").inner_text()
        check("0장" in res2 and "건너뜀" in res2, "re-import skips duplicates", res2.replace("\n", " / "))
        page.locator("#importSheet [data-close]").click()
        page.wait_for_timeout(200)
        check(page.locator(".card").count() == base_n + 2, "no duplicate cards", page.locator(".card").count())
        check(not errors, "no console errors", errors[:3])
        b.close()

    cleanup()

    print("RESULT:", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
