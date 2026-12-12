# 컬렉션 북마크 (PWA + Supabase)

인스타그램·스레드·카카오·네이버에서 본 링크를 모아 두는 개인 북마크 앱입니다.
아이폰 사파리에서 열고 **공유 → 홈 화면에 추가**를 누르면 앱처럼(전체 화면) 쓸 수 있습니다.

- 주소: https://csc9405-star.github.io/collection-bookmark/
- 저장 위치: Supabase Postgres(`collection-bookmark` 프로젝트, 서울 `ap-northeast-2`) — 폰·컴퓨터 어디서 열어도 같은 카드가 보입니다
- 앱으로 돌아오거나(visibilitychange) 헤더의 `↻` 버튼을 누르면 DB에서 최신 카드를 다시 불러옵니다
- 카드 추가·수정·삭제·즐겨찾기·컬렉션 추가·JSON 가져오기는 즉시 Supabase에도 반영됩니다(실패 시 토스트)
- 백업: 앱 오른쪽 위 내려받기 버튼 또는 화면 아래 `JSON으로 백업하기`

## Supabase

| 항목 | 값 |
| --- | --- |
| 프로젝트 | `collection-bookmark` (org `chan-money`) |
| project ref | `yzyymojordiququfmcun` |
| URL | `https://yzyymojordiququfmcun.supabase.co` |
| 리전 | Northeast Asia (Seoul) `ap-northeast-2` |

- 테이블: `bookmarks`(`id`, `url`, `title`, `collection`, `subcollection`, `tags` jsonb, `memo`, `author`, `fav`, `created`, `updated`), `collections`(`name`, `created`), `subcollections`(`id`, `parent`, `name`, `created`)
- `subcollections`가 대분류(`parent`) › 소분류(`name`) 관계를 담당합니다. `bookmarks.subcollection`은 소분류 이름(빈 문자열이면 대분류만)
- 두 테이블 모두 **RLS 활성화** + `anon`·`authenticated` 정책(select/insert/update/delete)
- 앱은 REST(`/rest/v1/...`)를 `fetch`로 직접 호출합니다. `index.html`에는 **public `anon` key만** 들어 있습니다.
- 스키마·정책·초기 데이터 SQL: 저장소 바깥 `work/supabase-collection-bookmark-schema.sql`
- DB 비밀번호·키 모음: 저장소 바깥 `work/.supabase-collection-bookmark.json` (커밋 금지, `service_role` 키는 보관하지 않음)

## 파일

| 파일 | 설명 |
| --- | --- |
| `index.html` | 앱 본체 (단일 페이지, Supabase REST 연동) |
| `manifest.webmanifest` | PWA 매니페스트 (이름·아이콘·standalone) |
| `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` | 아이콘 |
| `make_icons.py` | 아이콘 생성 스크립트 (Pillow) |
| `tests/test_supabase.py` | Playwright 검증 — DB 로드·추가/수정/삭제/즐겨찾기 영속성, 360·390·1024px 오버플로·콘솔 에러 |
| `tests/test_subcollection.py` | Playwright 검증 — 대분류›소분류 뱃지·2단 칩·소분류 검색·새 소분류 저장·백업 JSON·오버플로·콘솔 에러 |
| `tests/test_subcollection_extra.py` | 새 소분류 UI 생성→DB 저장→새로고침 유지, 구버전(v1) 백업 복원 호환 (끝나면 임시 소분류 자동 삭제) |
| `tests/test_chipwrap.py` | Playwright 검증 — 분류 칩 세로(wrap) 배치·가로 스크롤 없음·필터 동작·스크롤 시 한 줄 접힘 (읽기 전용) |
| `tests/test_import.py` | 인스타 JSON 가져오기·백업 왕복 검증 (끝나면 테스트 데이터 자동 삭제) |

테스트 실행 (로컬 서버 기준):

```bash
python3 -m http.server 8777 &
LD_LIBRARY_PATH=$PWD/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_supabase.py http://127.0.0.1:8777/
LD_LIBRARY_PATH=$PWD/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_subcollection.py http://127.0.0.1:8777/
LD_LIBRARY_PATH=$PWD/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_subcollection_extra.py http://127.0.0.1:8777/
LD_LIBRARY_PATH=$PWD/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_import.py http://127.0.0.1:8777/
LD_LIBRARY_PATH=$PWD/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_chipwrap.py http://127.0.0.1:8777/
```

## 기능

- 제목·메모·`#태그`·대분류·소분류·URL·작성자·플랫폼 이름으로 실시간 검색
- 대분류 칩은 가로 스크롤 없이 **세로로 펼쳐지는 wrap 그리드**로 한눈에 보고 고름 (소분류도 같은 방식), 즐겨찾기·플랫폼 필터
- 목록을 스크롤하면 분류 그리드가 **한 줄 요약(`현재 분류 · 장수 · 분류 전체 보기`)** 으로 접혀 카드 자리를 넓히고, 요약줄을 누르거나 맨 위로 가면 다시 펼쳐짐
- 카드 배지는 `대분류 › 소분류` (소분류가 없으면 대분류만)
- 저장/수정 폼에서 소분류 선택 또는 `+ 새 소분류` 직접 입력 — 새 소분류는 `subcollections`에 함께 등록
- 카드 전체를 누르면 원본 링크가 새 탭(외부 앱)으로 열림 — 추가한 링크도 바로 열림
- 카드 푸터와 저장 폼의 `📋 복사` 버튼 (클립보드 API + execCommand 폴백)
- 새 카드 저장·수정·삭제(확인 단계), 새 대분류·새 소분류 만들기
- 인스타 JSON 내려받기 파일 가져오기, JSON 백업/복원 (백업 v2: `subcollection`·`subcollections` 포함, 구버전 백업도 복원 가능)
