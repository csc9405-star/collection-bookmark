# 컬렉션 북마크 (PWA)

인스타그램·스레드·카카오·네이버에서 본 링크를 모아 두는 개인 북마크 앱입니다.
아이폰 사파리에서 열고 **공유 → 홈 화면에 추가**를 누르면 앱처럼(전체 화면) 쓸 수 있습니다.

- 주소: https://csc9405-star.github.io/collection-bookmark/
- 저장 위치: 이 기기 브라우저의 `localStorage` (기기마다 따로 저장됩니다)
- 백업: 앱 오른쪽 위 내려받기 버튼 또는 화면 아래 `JSON으로 백업하기`

## 파일

| 파일 | 설명 |
| --- | --- |
| `index.html` | 앱 본체 (단일 페이지, 외부 요청 없음) |
| `manifest.webmanifest` | PWA 매니페스트 (이름·아이콘·standalone) |
| `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` | 아이콘 |
| `make_icons.py` | 아이콘 생성 스크립트 (Pillow) |
| `tests/test_pwa.py` | Playwright 동작·레이아웃 검증 |

## 기능

- 제목·메모·`#태그`·컬렉션·URL·작성자·플랫폼 이름으로 실시간 검색
- 컬렉션(폴더)·즐겨찾기·플랫폼 필터
- 카드 전체를 누르면 원본 링크가 새 탭(외부 앱)으로 열림 — 추가한 링크도 바로 열림
- 카드 푸터와 저장 폼의 `📋 복사` 버튼 (클립보드 API + execCommand 폴백)
- 새 카드 저장·수정·삭제(확인 단계), 새 컬렉션 만들기
- 인스타 JSON 내려받기 파일 가져오기, JSON 백업/복원
