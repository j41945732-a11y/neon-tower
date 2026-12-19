# NEON TOWER — 제작·배포 완료 보고

- 라이브: https://j41945732-a11y.github.io/neon-tower/ (200 OK, `version.json` build `2026-12-20a`)
- 저장소: https://github.com/j41945732-a11y/neon-tower (public, `main` + `gh-pages` 동일 커밋)
- 구조: 단일 `index.html`(의존성 0, 빌드 없음) + `version.json`, GitHub Pages(`gh-pages`, `/`)
- 검증: Playwright/Chromium 모바일 390×844(터치, DPR 2)
  - 로컬 `http://127.0.0.1:8765/index.html` → **44/44 통과** (`qa/local.log`, `qa/results-local.json`)
  - 라이브 `https://j41945732-a11y.github.io/neon-tower/` → **44/44 통과**, 콘솔/페이지/네트워크 에러 0건 (`qa/live.log`, `qa/results-live.json`)
- 스크린샷: `shots/title.png`, `shots/battle.png`, `shots/upgrade.png` (+ `shots/battle-crimson.png` 팔레트 전환 예시)

## 요구사항 대응
| 요구 | 구현 |
|---|---|
| 단일 `index.html` + `version.json`, `main`/`gh-pages` 푸시 | CSS·Canvas 엔진·WebAudio·UI 모두 인라인. 화면 BUILD 태그와 `version.json` build 비교(불일치 시 새로고침 토스트) |
| 60fps Canvas 전장 + 네온 경로 + 설치 타일 | 390×600 논리좌표(DPR 2 렌더), rAF + 1/30s 서브스텝. S자 네온 경로(점선 에너지 흐름 애니메이션), 8×12 타일 중 경로·코어에서 30px 이상 떨어진 타일만 설치 가능(선택 시 발광 표시, 경로 탭은 거부 토스트) |
| 타워 4종 + 업그레이드/판매 | PULSE(연사·호밍 탄환), FROST(주기 범위 빙결 감속 35→60%), LASER(관통 빔), NOVA(곡사 스플래시). 각 Lv.1→3. 타워 탭 → 사거리 원 점선 + 하단 패널에 스탯·⬆업그레이드(◆65/115 등)·판매(투자액 60% 환불) |
| 웨이브·보스·배속·스킬 | 20웨이브(그런트/스위프트/탱커, 5·10·15·20 보스 VANGUARD/WARDEN/OVERLORD/OMEGA) + 클리어 후 무한 모드. 1x/2x 토글. 시작/다음 웨이브 즉시 호출 보너스 최대 +15◆(6초 카운트다운). 메테오(지점 조준→3연타 92×3, 24초)·빙결 EMP(전체 3초 빙결+34 피해, 34초) 쿨다운 오버레이 |
| 사운드·저장 | WebAudio 합성 효과음(설치/사격/폭발/업그레이드/웨이브 클리어/보스/스킬/코어 피격/게임오버/승리) + 음소거(저장). localStorage `neon-tower.v1`에 최고 웨이브·최고 점수·팔레트·음소거. 팔레트 3종(사이버/에메랄드/크림슨)은 CSS 변수+캔버스 팔레트 동시 전환 |

## 검증 내역 (로컬·라이브 동일 44/44)
타이틀 표시·BEST 기록·BUILD 태그·version.json 일치·가로 스크롤 없음 → 시작(prep, 골드 220·코어 20) → WAVE 1 즉시 호출 +15◆ → 적 스폰·경로 이동 → 진행 중 버튼 비활성 → 카드 선택→설치 모드 → 경로 타일 설치 거부 → PULSE Lv.1 설치(-60) → FROST Lv.1 설치(-80) → 2x 배속 → 전투(battle.png: 적 4·링·데미지 표시) → 처치 시 킬·점수·골드 증가 → WAVE 1 클리어(+30◆, +100점, prep 전환) → WAVE 2 즉시 호출 보너스 +15◆ → 타워 탭 선택(사거리 원·패널) → 업그레이드 Lv.1→2(-65◆, DMG 9→15, RNG 96→104) → 판매(환불 +48◆) → FROST 재설치 → EMP(6마리 빙결, 쿨다운 34s, 재발동 차단) → 메테오 조준·지점 탭·3연타 폭발·쿨다운 24s → 팔레트 3종 전환(CSS 변수 확인) → 음소거·localStorage 저장 → 일시정지(시뮬레이션 정지)/재개 → 헤드리스 rAF **60.3fps** → WAVE 2 클리어(누적 2웨이브) → 새로고침 후 최고 기록·팔레트 유지 → 콘솔/페이지/네트워크 에러 0건.

## 참고
- 자동 테스트는 1~2웨이브 구간을 실제 터치 입력으로 검증했고, 20웨이브·보스·승리·게임오버 화면은 코드 경로로 구현되어 있습니다(자동 봇으로 20웨이브 완주 검증은 하지 않음).
- 헤드리스 소프트웨어 렌더 환경에서 60.3fps 측정. 실제 기기(GPU)에서는 더 여유가 있습니다.
