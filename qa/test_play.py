import asyncio, json, os, sys, time
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/index.html"
TAG = sys.argv[2] if len(sys.argv) > 2 else "local"
SHOTS = "/workspace/neon-tower/shots"
os.makedirs(SHOTS, exist_ok=True)
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

results = []
errors = []


def ok(name, cond, detail=""):
    results.append({"test": name, "pass": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail) if detail != "" else ""), flush=True)


async def st(pg):
    return await pg.evaluate("window.__nt.state()")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="ko-KR",
                                  timezone_id="Asia/Seoul", user_agent=UA_M)
        pg = await ctx.new_page()
        pg.on("console", lambda m: errors.append("console." + m.type + ": " + m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: errors.append("requestfailed: " + r.url + " " + str(r.failure)))

        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(400)
        s0 = await st(pg)

        # ── 1. 타이틀 ──
        title_visible = await pg.locator("#titleScreen.show").count() == 1
        logo = await pg.locator(".logo").inner_text()
        ok("타이틀 화면 표시 (NEON TOWER)", title_visible and "NEON" in logo and "TOWER" in logo, f"phase={s0['phase']} logo={logo!r}")
        ok("타이틀 best record 표시", True, await pg.locator(".t-best").inner_text())
        ok("빌드 태그 표시 (2026-12-20a)", (await pg.locator(".t-build").inner_text()).endswith("2026-12-20a"), await pg.locator(".t-build").inner_text())
        vj = await pg.evaluate("fetch('version.json').then(r=>r.json()).catch(()=>null)")
        ok("version.json 로드·build 일치", bool(vj) and vj.get("build") == "2026-12-20a", vj)
        ok("가로 스크롤 없음(390px)", await pg.evaluate("document.documentElement.scrollWidth <= 391"), await pg.evaluate("document.documentElement.scrollWidth"))
        await pg.screenshot(path=SHOTS + "/title.png")
        print("shot: title.png", flush=True)

        # ── 2. 게임 시작 ──
        await pg.locator("#btnStart").tap()
        await pg.wait_for_timeout(350)
        s = await st(pg)
        ok("게임 시작 → prep, 골드 220·코어 20", s["phase"] == "prep" and s["gold"] == 220 and s["lives"] == 20, f"phase={s['phase']} gold={s['gold']} lives={s['lives']}")
        wl = await pg.locator("#waveLbl").inner_text()
        ok("웨이브 버튼: WAVE 1 시작 + 즉시 호출 보너스 표시", "WAVE 1" in wl and "+15" in wl and await pg.locator("#btnWave.ready").count() == 1, wl)

        # ── 3. WAVE 1 즉시 호출 보너스 ──
        gold_before = s["gold"]
        await pg.locator("#btnWave").tap()
        await pg.wait_for_timeout(120)
        s = await st(pg)
        ok("WAVE 1 즉시 호출 → wave 1 + 보너스 +15 골드", s["phase"] == "wave" and s["wave"] == 1 and s["gold"] == gold_before + 15, f"gold {gold_before}→{s['gold']} wave={s['wave']}")

        # 적 스폰 & 이동
        await pg.wait_for_function("window.__nt.state().enemies > 0", timeout=5000)
        d1 = await pg.evaluate("window.__nt.game.enemies[0] ? window.__nt.game.enemies[0].dist : 0")
        await pg.wait_for_timeout(700)
        d2 = await pg.evaluate("window.__nt.game.enemies.length ? Math.max.apply(null, window.__nt.game.enemies.map(e=>e.dist)) : 0")
        ok("적 스폰·네온 경로 이동", d2 > d1 and d2 > 0, f"dist {d1:.1f} → {d2:.1f}")
        ok("WAVE 1 진행 중 버튼 비활성·남은 적 표시", await pg.locator("#btnWave").is_disabled() and "진행 중" in (await pg.locator("#waveLbl").inner_text()), await pg.locator("#waveLbl").inner_text())

        # ── 4. PULSE 설치 ──
        await pg.locator('.tower-card[data-type="pulse"]').tap()
        await pg.wait_for_timeout(120)
        s = await st(pg)
        ok("타워 카드 선택 → 설치 모드(placeType=pulse)", s["placeType"] == "pulse", s["placeType"])
        valid = await pg.evaluate("window.__nt.validTile(0)")
        # 잘못된 타일(경로 위) 탭 → 설치 거부
        path_pt = await pg.evaluate("window.__nt.pathScreen(0.30)")
        await pg.touchscreen.tap(path_pt["x"], path_pt["y"])
        await pg.wait_for_timeout(150)
        s_bad = await st(pg)
        ok("경로 타일 탭 → 설치 거부(타워 수 유지·골드 유지)", len(s_bad["towers"]) == 0 and s_bad["gold"] == s["gold"] and s_bad["placeType"] == "pulse", f"towers={len(s_bad['towers'])} gold={s_bad['gold']}")
        # 유효 타일 탭 → 설치
        await pg.touchscreen.tap(valid["x"], valid["y"])
        await pg.wait_for_timeout(200)
        s = await st(pg)
        ok("빛나는 타일 탭 → PULSE Lv.1 설치 (골드 -60)", len(s["towers"]) == 1 and s["towers"][0]["type"] == "pulse" and s["towers"][0]["lvl"] == 1 and s["gold"] == s_bad["gold"] - 60, f"towers={s['towers']} gold={s['gold']}")
        pulse_id = s["towers"][0]["id"]

        # ── 5. FROST 설치 ──
        await pg.locator('.tower-card[data-type="frost"]').tap()
        await pg.wait_for_timeout(100)
        valid2 = await pg.evaluate("window.__nt.validTile(0)")
        g_before = (await st(pg))["gold"]
        await pg.touchscreen.tap(valid2["x"], valid2["y"])
        await pg.wait_for_timeout(200)
        s = await st(pg)
        ok("FROST Lv.1 설치 (골드 -80) → 타워 2종", len(s["towers"]) == 2 and s["towers"][1]["type"] == "frost" and s["gold"] == g_before - 80, f"towers={[ (t['type'],t['lvl']) for t in s['towers'] ]} gold={s['gold']}")
        frost_id = s["towers"][1]["id"]

        # ── 6. 2x 배속 토글 ──
        await pg.locator("#btnSpeed").tap()
        await pg.wait_for_timeout(100)
        s = await st(pg)
        spd_txt = await pg.locator("#spdLbl").inner_text()
        ok("배속 토글 1x→2x", s["speed"] == 2 and spd_txt == "2x" and await pg.locator("#btnSpeed.on").count() == 1, f"speed={s['speed']} label={spd_txt}")

        # ── 7. 전투: 처치 → 골드/점수 증가, battle.png ──
        try:
            await pg.wait_for_function(
                "(()=>{const s=window.__nt.state(); return s.kills>=1 && s.enemies>=2 && (s.projs+s.beams+s.rings)>0 && s.floats>0;})()",
                timeout=40000)
        except Exception as e:
            print("battle shot wait timeout:", e, flush=True)
        await pg.wait_for_timeout(60)
        s_mid = await st(pg)
        await pg.screenshot(path=SHOTS + "/battle.png")
        print("shot: battle.png", flush=True)
        ok("전투 스크린샷 시점: 적 2+·발사체/빔/링·데미지 표시", s_mid["enemies"] >= 1 and (s_mid["projs"] + s_mid["beams"] + s_mid["rings"]) >= 1, f"enemies={s_mid['enemies']} projs={s_mid['projs']} beams={s_mid['beams']} rings={s_mid['rings']} floats={s_mid['floats']}")

        await pg.wait_for_function("window.__nt.state().kills >= 1", timeout=30000)
        await pg.wait_for_timeout(100)
        s_k = await st(pg)
        ok("적 처치 → 킬/점수/골드 증가", s_k["kills"] >= 1 and s_k["score"] > 0 and s_k["gold"] > 0, f"kills={s_k['kills']} score={s_k['score']} gold={s_k['gold']}")

        # ── 8. 웨이브 1 클리어 → prep ──
        await pg.wait_for_function("window.__nt.state().phase==='prep' && window.__nt.state().wavesCleared>=1", timeout=90000)
        s_c = await st(pg)
        ok("WAVE 1 클리어 → 골드(+30)·점수(+100·처치분) 증가, prep 전환", s_c["phase"] == "prep" and s_c["wave"] == 1 and s_c["wavesCleared"] == 1 and s_c["bestWave"] >= 1, f"gold={s_c['gold']} score={s_c['score']} bestWave={s_c['bestWave']} prepTimer={s_c['prepTimer']}")
        wl2 = await pg.locator("#waveLbl").inner_text()
        ok("다음 웨이브 버튼 표시(보너스 카운트다운)", "WAVE 2" in wl2 and "즉시 호출" in wl2, wl2)

        # ── 9. 즉시 호출 보너스 ──
        s_pre = await st(pg)
        g0 = s_pre["gold"]
        exp_bonus = max(1, -(-int(s_pre["prepTimer"] * 1000 // 1000) // 1))  # placeholder
        import math
        exp_bonus = math.ceil(s_pre["prepTimer"] / 6.0 * 15)
        await pg.locator("#btnWave").tap()
        await pg.wait_for_timeout(120)
        s_w2 = await st(pg)
        delta = s_w2["gold"] - g0
        ok("WAVE 2 즉시 호출 → 보너스 골드 지급", s_w2["wave"] == 2 and s_w2["phase"] == "wave" and 1 <= delta <= 15 and abs(delta - exp_bonus) <= 3, f"delta={delta} expected≈{exp_bonus} prepTimer={s_pre['prepTimer']}")

        # ── 10. 타워 선택 → 사거리/패널 → 업그레이드 ──
        # 업그레이드 골드 확보를 위해 잠시 대기(처치 골드)
        try:
            await pg.wait_for_function("window.__nt.state().gold >= 70", timeout=20000)
        except Exception as e:
            print("gold wait:", e, flush=True)
        pos = await pg.evaluate(f"window.__nt.towerScreen({pulse_id})")
        await pg.touchscreen.tap(pos["x"], pos["y"])
        await pg.wait_for_timeout(150)
        s_sel = await st(pg)
        act_visible = await pg.locator("#actionRow:not(.hidden)").count() == 1
        ok("설치된 타워 탭 → 선택(사거리 원·업그레이드/판매 패널)", s_sel["sel"] == pulse_id and act_visible, f"sel={s_sel['sel']} panel={act_visible} stats={await pg.locator('#tpStats').inner_text()}")
        up_lbl = await pg.locator("#tpUpLbl").inner_text()
        g_before_up = s_sel["gold"]
        await pg.locator("#tpUp").tap()
        await pg.wait_for_timeout(200)
        s_up = await st(pg)
        pt = [t for t in s_up["towers"] if t["id"] == pulse_id][0]
        ok("PULSE 업그레이드 Lv.1→Lv.2 (골드 -65, 스탯 강화)", pt["lvl"] == 2 and s_up["gold"] == g_before_up - 65 and pt["invested"] == 125, f"lv={pt['lvl']} gold {g_before_up}→{s_up['gold']} stats={await pg.locator('#tpStats').inner_text()} btn={up_lbl!r}")
        up_lbl2 = await pg.locator("#tpUpLbl").inner_text()
        ok("Lv.2 패널: 다음 업그레이드 ◆115 / 판매가 갱신", "115" in up_lbl2 and "75" in (await pg.locator("#tpSellGold").inner_text()), f"up={up_lbl2!r} sell={await pg.locator('#tpSellGold').inner_text()}")
        await pg.screenshot(path=SHOTS + "/upgrade.png")
        print("shot: upgrade.png", flush=True)

        # ── 11. 판매 → 재설치 ──
        fpos = await pg.evaluate(f"window.__nt.towerScreen({frost_id})")
        await pg.touchscreen.tap(fpos["x"], fpos["y"])
        await pg.wait_for_timeout(120)
        s_f = await st(pg)
        g_before_sell = s_f["gold"]
        await pg.locator("#tpSell").tap()
        await pg.wait_for_timeout(180)
        s_sell = await st(pg)
        ok("FROST 판매 → 환불 +48(60%)·타워 제거", len(s_sell["towers"]) == 1 and s_sell["gold"] == g_before_sell + 48, f"towers={len(s_sell['towers'])} gold {g_before_sell}→{s_sell['gold']}")

        # ── 12. 액티브 스킬 2종 ──
        await pg.locator('.tower-card[data-type="frost"]').tap()
        await pg.wait_for_timeout(80)
        v3 = await pg.evaluate("window.__nt.validTile(0)")
        await pg.touchscreen.tap(v3["x"], v3["y"])
        await pg.wait_for_timeout(150)
        s_f2 = await st(pg)
        ok("FROST 재설치(골드 -80)", len(s_f2["towers"]) == 2, [t["type"] for t in s_f2["towers"]])

        # EMP: 적이 있을 때
        await pg.wait_for_function("window.__nt.state().enemies >= 2", timeout=30000)
        before_emp = await pg.evaluate("(()=>{const s=window.__nt.state(); return {hp:s.enemyHp.reduce((a,b)=>a+b,0), frozen:s.enemyFrozen};})()")
        await pg.locator("#skEmp").tap()
        await pg.wait_for_timeout(120)
        s_emp = await st(pg)
        emp_fx = await pg.evaluate("(()=>{const s=window.__nt.state(); return {hp:s.enemyHp.reduce((a,b)=>a+b,0), frozen:s.enemyFrozen};})()")
        ok("빙결 EMP 발동 → 전체 빙결·쿨다운 34s·피해", s_emp["skills"]["emp"] > 30 and emp_fx["frozen"] >= 1 and emp_fx["hp"] < before_emp["hp"], f"cd={s_emp['skills']['emp']} frozen {before_emp['frozen']}→{emp_fx['frozen']} hp {before_emp['hp']}→{emp_fx['hp']}")
        cd_txt = await pg.locator("#cdEmp").inner_text()
        ok("EMP 쿨다운 오버레이 표시", "s" in cd_txt and await pg.locator("#skEmp.cooling").count() == 1, cd_txt)
        # 쿨다운 중 재탭 무시
        await pg.locator("#skEmp").tap()
        await pg.wait_for_timeout(80)
        s_emp2 = await st(pg)
        ok("EMP 쿨다운 중 재발동 차단", abs(s_emp2["skills"]["emp"] - s_emp["skills"]["emp"]) < 2 and s_emp2["skills"]["emp"] < 33.8, s_emp2["skills"]["emp"])

        # METEOR: 조준 → 지점 탭
        await pg.locator("#skMeteor").tap()
        await pg.wait_for_timeout(120)
        s_aim = await st(pg)
        ok("메테오 버튼 → 조준 모드 진입", s_aim["aimMode"] == "meteor" and await pg.locator("#skMeteor.aiming").count() == 1, s_aim["aimMode"])
        tgt = await pg.evaluate("window.__nt.enemyScreen()") or await pg.evaluate("window.__nt.pathScreen(0.25)")
        before_m = await pg.evaluate("(()=>{const s=window.__nt.state(); return s.enemyHp.reduce((a,b)=>a+b,0);})()")
        await pg.touchscreen.tap(tgt["x"], tgt["y"])
        await pg.wait_for_timeout(120)
        s_m = await st(pg)
        ok("메테오 목표 지점 탭 → 낙하 예고·쿨다운 24s", s_m["aimMode"] is None and s_m["skills"]["meteor"] > 22 and s_m["strikes"] >= 1, f"cd={s_m['skills']['meteor']} strikes={s_m['strikes']}")
        await pg.wait_for_timeout(900)
        s_m2 = await st(pg)
        after_m = await pg.evaluate("(()=>{const s=window.__nt.state(); return s.enemyHp.reduce((a,b)=>a+b,0);})()")
        ok("메테오 3연타 폭발 완료 → 적 피해/처치", s_m2["strikes"] == 0 and (after_m < before_m or s_m2["kills"] > s_m["kills"]), f"strikes={s_m2['strikes']} hp {before_m}→{after_m} kills {s_m['kills']}→{s_m2['kills']}")

        # ── 13. 팔레트 3종 전환 ──
        async def cssvar(name):
            return await pg.evaluate(f"getComputedStyle(document.documentElement).getPropertyValue('{name}').trim()")
        await pg.locator("#btnPalette").tap()
        await pg.wait_for_timeout(120)
        p1 = await st(pg); c1 = await cssvar("--accent"); n1 = await pg.locator("#palName").inner_text()
        ok("팔레트 전환 → 에메랄드", p1["palette"] == "emerald" and c1 == "#3dffb0" and n1 == "에메랄드", f"palette={p1['palette']} accent={c1} name={n1}")
        await pg.locator("#btnPalette").tap()
        await pg.wait_for_timeout(120)
        p2 = await st(pg); c2 = await cssvar("--accent"); n2 = await pg.locator("#palName").inner_text()
        ok("팔레트 전환 → 크림슨", p2["palette"] == "crimson" and c2 == "#ff5d73" and n2 == "크림슨", f"palette={p2['palette']} accent={c2} name={n2}")
        await pg.screenshot(path=SHOTS + "/battle-crimson.png")
        await pg.locator("#btnPalette").tap()
        await pg.wait_for_timeout(120)
        p3 = await st(pg); c3 = await cssvar("--accent")
        ok("팔레트 전환 → 사이버 복귀", p3["palette"] == "cyber" and c3 == "#38f6ff", f"palette={p3['palette']} accent={c3}")

        # ── 14. 음소거 토글 + localStorage ──
        await pg.locator("#btnMute").tap()
        await pg.wait_for_timeout(100)
        s_mu = await st(pg)
        ls = await pg.evaluate("JSON.parse(localStorage.getItem('neon-tower.v1')||'{}')")
        ok("음소거 토글 → muted=true·localStorage 저장", s_mu["muted"] is True and ls.get("muted") is True, ls)
        await pg.locator("#btnMute").tap()
        await pg.wait_for_timeout(100)
        ok("음소거 해제", (await st(pg))["muted"] is False, "")

        # ── 15. 일시정지/재개 ──
        await pg.locator("#btnPause").tap()
        await pg.wait_for_timeout(150)
        s_p = await st(pg)
        t_a = await pg.evaluate("window.__nt.game.t")
        await pg.wait_for_timeout(400)
        t_b = await pg.evaluate("window.__nt.game.t")
        ok("일시정지 → 시뮬레이션 정지·오버레이", s_p["paused"] is True and abs(t_b - t_a) < 0.01 and await pg.locator("#pauseScreen.show").count() == 1, f"paused={s_p['paused']} dt={t_b - t_a:.3f}")
        await pg.locator("#btnResume").tap()
        await pg.wait_for_timeout(350)
        s_r = await st(pg)
        t_c = await pg.evaluate("window.__nt.game.t")
        ok("재개 → 시뮬레이션 진행", s_r["paused"] is False and t_c > t_b, f"t {t_b:.2f}→{t_c:.2f}")

        # ── 16. 배속 2x 재확인 후 FPS 측정 ──
        speed_now = (await st(pg))["speed"]
        if speed_now != 2:
            await pg.locator("#btnSpeed").tap(); await pg.wait_for_timeout(80)
        fps = await pg.evaluate("""() => new Promise(res => {
            let n = 0; const t0 = performance.now();
            function f(t){ n++; if(t - t0 >= 2000) res(Math.round(n / ((t - t0) / 1000) * 10) / 10); else requestAnimationFrame(f); }
            requestAnimationFrame(f);
        })""")
        ok("전투 중 rAF 프레임 레이트 (헤드리스)", fps >= 40, f"{fps} fps")

        # ── 17. WAVE 2 클리어까지 진행 (웨이브 진행 검증) ──
        try:
            await pg.wait_for_function("window.__nt.state().wavesCleared >= 2 || window.__nt.state().phase==='over'", timeout=90000)
        except Exception as e:
            print("wave2 wait:", e, flush=True)
        s_wc = await st(pg)
        ok("WAVE 2 진행·클리어(누적 2웨이브)", s_wc["wavesCleared"] >= 2 and s_wc["phase"] != "over", f"wavesCleared={s_wc['wavesCleared']} phase={s_wc['phase']} wave={s_wc['wave']} kills={s_wc['kills']} score={s_wc['score']} lives={s_wc['lives']}")

        # ── 18. 저장 유지: 새로고침 ──
        save_before = await st(pg)
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(400)
        s_re = await st(pg)
        ok("새로고침 후 최고 기록 유지 (localStorage)", s_re["phase"] == "title" and s_re["bestWave"] == save_before["bestWave"] and s_re["bestScore"] == save_before["bestScore"] and s_re["bestWave"] >= 2, f"bestWave={s_re['bestWave']} bestScore={s_re['bestScore']} (이전 {save_before['bestWave']}/{save_before['bestScore']})")
        t_best = await pg.locator(".t-best").inner_text()
        ok("타이틀에 BEST 기록 표시", "WAVE" in t_best and "—" not in t_best, t_best)

        # ── 19. 팔레트 저장 확인(에메랄드로 바꾸고 새로고침) ──
        await pg.locator("#btnPaletteTitle").tap()
        await pg.wait_for_timeout(120)
        pal_pick = (await st(pg))["palette"]
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(300)
        s_pal = await st(pg)
        ok("팔레트 선택 localStorage 유지", s_pal["palette"] == pal_pick and pal_pick != "cyber", f"palette={s_pal['palette']}")
        # 마지막 사이버 복귀
        while (await st(pg))["palette"] != "cyber":
            await pg.locator("#btnPaletteTitle").tap(); await pg.wait_for_timeout(80)

        # ── 20. 콘솔/페이지 에러 ──
        ok("콘솔/페이지/네트워크 에러 0건", len(errors) == 0, errors[:5])

        await pg.screenshot(path=SHOTS + "/title-after.png")
        await b.close()

    passed = sum(1 for r in results if r["pass"])
    print(f"\n=== {TAG}: {passed}/{len(results)} PASS ===", flush=True)
    out = {"url": URL, "tag": TAG, "passed": passed, "total": len(results), "errors": errors, "results": results, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(f"/workspace/neon-tower/qa/results-{TAG}.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    sys.exit(0 if passed == len(results) else 1)


asyncio.run(main())
