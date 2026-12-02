# -*- coding: utf-8 -*-
"""
📰 사건·사고·이슈 정리 글 (2026.12 · 매일 2편, 매번 새 주제)
  1) Google 뉴스(대한민국) 주요·사회 기사 + '사건/사고/논란' 검색 결과를 모아 같은 이야기끼리 묶음
  2) 가장 많은 언론사가 다룬 이야기 중, 지금까지 다룬 적 없는 주제를 고름 (data/issue_used.json 에 영구 기록)
  3) GEMINI_API_KEY 가 있으면 기사 제목들을 바탕으로 해설 원고를 쓰고, 없으면 기사 정리형 템플릿으로 씀
  4) 실제 사진(Pixabay·Openverse CC0) + 매번 다른 디자인 카드
안전: 자살·자해 보도, 미성년자 성범죄, 특정 정당·선거 이슈는 고르지 않음 · 일반인 실명 대신 'A씨' · 수사 중 사건은 단정하지 않음
"""
import datetime as dt, email.utils, html, json, os, random, re, urllib.parse, urllib.request
import compose, llm

UA = {"User-Agent": "Mozilla/5.0 (trend-blog-bot)"}
FEEDS = ["https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko",
         "https://news.google.com/rss/headlines/section/topic/NATION?hl=ko&gl=KR&ceid=KR:ko"]
QUERIES = ["사건 when:1d", "사고 when:1d", "논란 when:1d", "화제 when:1d", "피해 when:1d", "경찰 수사 when:1d"]
BLOCK = ["극단적 선택", "극단 선택", "스스로 목숨", "투신", "자살", "자해", "숨진 채", "유서", "아동 성", "미성년자 성", "아동성", "성착취",
         "국회", "내란", "계엄", "특검", "검찰총장", "법무부", "여당", "야당", "의원", "선거", "대통령", "탄핵", "총리", "장관", "정당", "민주당", "국민의힘", "대선", "총선", "지방선거", "공천", "북한",
         "주가", "코스피", "환율", "프로야구", "축구", "농구", "배구", "골프", "e스포츠", "부고", "별세", "운세", "날씨"]
STOP = set("""속보 단독 종합 오늘 어제 내일 사진 영상 뉴스 기자 이유 결국 무슨 관련 대해 위해 통해 이번 지난 올해 최근 현장 공개 발표 확인 사실 논란 사건 사고 경찰 수사
그리고 하지만 또는 이후 이전 가운데 오전 오후 당시 발생 진행 예정 전망 전국 지역 한국 국내 정부 당국 업계 시민 주민 남성 여성 대한 있다 없다 했다 한다 밝혀 밝혔다 말했다 일부 모두 전체
피해 의혹 착수 수사 속보 논란 첫날 하루 이틀 사흘 만에 끝내 결과 상황 문제 우려 가능성 계획 방침 조사 입건 송치 체포 구속 검거 혐의 피해자 가해자 피의자 용의자 숨져 사망 부상 중상 경상""".split())
JOSA = ("에서는", "으로는", "에게서", "까지는", "에서", "으로", "에게", "까지", "부터", "보다", "처럼", "이라", "라고", "하는", "했던", "이다", "은", "는", "이", "가", "을", "를", "에", "의", "로", "와", "과", "도", "만")
NOTE = ("※ 이 글은 공개된 언론 보도를 바탕으로 정리한 것이며, 수사·재판 중인 사안은 결과에 따라 사실관계가 달라질 수 있습니다. "
        "개인을 특정하거나 비방하는 댓글은 삼가 주세요. 정확한 내용은 아래 기사 원문을 확인하세요.")
PALS = ["issue", "issue2", "issue3", "issue4"]

def _get(u, timeout=25):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()

def fetch():
    urls = FEEDS + ["https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "ko", "gl": "KR", "ceid": "KR:ko"}) for q in QUERIES]
    items, seen = [], set()
    for u in urls:
        try:
            x = _get(u).decode("utf-8", "ignore")
        except Exception as e:
            print(f"  뉴스 피드 실패: {e}")
            continue
        for it in re.findall(r"<item>(.*?)</item>", x, re.S):
            g = lambda t: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{t}[^>]*>(.*?)</{t}>", it, re.S) or [None, ""])[1])).strip()
            title, link, src = g("title"), g("link"), g("source")
            if " - " in title:
                t2, s2 = title.rsplit(" - ", 1)
                title, src = t2.strip(), src or s2.strip()
            try:
                when = email.utils.parsedate_to_datetime(g("pubDate"))
            except Exception:
                when = None
            k = re.sub(r"\W", "", title)[:40]
            if not title or k in seen:
                continue
            seen.add(k)
            items.append({"title": title, "link": link, "source": src, "when": when})
    return items

def tokens(t):
    out = set()
    for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t)):
        for j in JOSA:
            if len(w) > len(j) + 1 and w.endswith(j):
                w = w[: -len(j)]; break
        if len(w) >= 2 and w not in STOP and not w.isdigit():
            out.add(w)
    return out

def cluster(items, now):
    fresh = [i for i in items if not i["when"] or (now - i["when"]).total_seconds() < 36 * 3600]
    fresh = [i for i in fresh if not any(b in i["title"] for b in BLOCK)]
    cl = []
    for it in fresh:
        tk = tokens(it["title"])
        if len(tk) < 2:
            continue
        best = None
        for c in cl:                                   # 첫 기사(seed)와 핵심 단어 2개 이상 겹칠 때만 같은 이야기로
            if len(tk & c["seed"]) >= 2:
                best = c; break
        if best:
            best["items"].append(it); best["tk"] |= tk
            best["cnt"].update({w: best["cnt"].get(w, 0) + 1 for w in tk})
        else:
            cl.append({"items": [it], "tk": set(tk), "seed": set(tk), "cnt": {w: 1 for w in tk}})
    for c in cl:
        c["srcs"] = len({i["source"] for i in c["items"]})
        c["core"] = [w for w, n in sorted(c["cnt"].items(), key=lambda x: -x[1])[:6]]
    return sorted(cl, key=lambda c: (-c["srcs"], -len(c["items"])))

def is_used(core, used):
    cs = set(core[:5])
    for u in used:
        us = set(u.get("core", [])[:5])
        if len(cs & us) >= 3 or (cs and len(cs & us) / min(len(cs), len(us) or 1) >= .6):
            return True
    return False

def write_llm(c, now):
    heads = "\n".join(f"- {i['title']} ({i['source']}, {i['when'].astimezone(dt.timezone(dt.timedelta(hours=9))).strftime('%m/%d %H:%M') if i['when'] else ''})" for i in c["items"][:14])
    prompt = f"""너는 조회수 높은 한국 네이버 블로그의 '오늘의 이슈 정리' 작가야. 오늘은 {now.year}년 {now.month}월 {now.day}일이야.
아래는 같은 이슈를 다룬 여러 언론사의 기사 제목이야. 이 이슈를 처음 듣는 사람도 이해하도록 블로그 해설 글을 써 줘.

[기사 제목]
{heads}

[반드시 지킬 것]
- 사실관계는 위 기사 제목에서 확인되는 것만 써. 모르는 숫자·날짜·이름·원인은 지어내지 말고 "아직 확인되지 않았다", "~로 알려졌다"처럼 써.
- 일반인(피해자·가해자·목격자)은 실명을 쓰지 말고 A씨, B씨로. 수사·재판 중이면 범인이라고 단정하지 말고 '혐의', '경찰은 ~라고 밝혔다'처럼 써.
- 피해자를 탓하거나 자극적으로 묘사하지 마. 잔인한 장면 묘사 금지. 정치적 편들기 금지.
- 배경지식(관련 제도·법·안전 수칙·비슷한 과거 사례의 일반적인 경향)은 상식 수준에서 덧붙여도 되지만, 이번 사건의 사실처럼 섞지 마.
- 말투는 친근한 해요체. 본문 전체 2,200~2,800자. 첫 문단은 궁금해서 계속 읽게 만드는 후킹으로.
- 제목은 과장·거짓 없이 궁금증을 주는 30~40자. 낚시성 단정 금지.

[JSON 형식으로만 답해]
{{"title": "...", "subtitle": "한 줄 부제", "emoji": "이모지 1개", "category": "사건|사고|재난|생활|사회|연예|IT|건강|교육|환경 중 하나",
"intro": ["후킹 문단", "무슨 일인지 짧게"], "summary": ["핵심1", "핵심2", "핵심3"],
"timeline": [{{"t": "언제(보도 기준)", "d": "무슨 일"}}, ...3~5개],
"sections": [{{"h": "무슨 일이 있었나", "paras": ["...", "..."]}}, {{"h": "왜 이렇게 화제일까", "paras": ["..."], "points": ["...", "..."]}},
 {{"h": "알아 두면 좋은 배경지식", "paras": ["..."]}}, {{"h": "앞으로 지켜볼 점", "paras": ["..."], "points": ["...", "..."]}}],
"checklist": {{"title": "나라면 이렇게 대비해요 (해당 없으면 빈 items)", "items": ["...", "..."]}},
"faq": [{{"q": "...", "a": "..."}}, {{"q": "...", "a": "..."}}],
"outro": ["마무리 문단 (댓글로 의견 묻기)"], "tip": "한 줄 정리 (40자 이내)",
"tags": ["태그 10개, 띄어쓰기 없이"], "image_queries": ["이 이슈의 분위기에 맞는 무료 스톡사진 검색어(영어, 실제 인물·로고 말고 장소·사물 위주) 4개"]}}"""
    a = llm.gen_json(prompt, temperature=.7)
    if not a or not a.get("title") or not a.get("sections") or len(a.get("summary", [])) < 3:
        return None
    return a

def write_template(c, now):
    core = c["core"]
    kw = " ".join(core[:2])
    its = c["items"][:8]
    top = its[0]["title"]
    tl = sorted([i for i in its if i["when"]], key=lambda i: i["when"])[:5]
    k9 = dt.timezone(dt.timedelta(hours=9))
    return {
        "title": f"'{kw}' 지금 무슨 일? 보도 {len(c['items'])}건으로 정리한 핵심",
        "subtitle": top, "emoji": "📰", "category": "사회",
        "intro": [f"오늘 여러 언론사가 한꺼번에 다룬 이슈가 있어요. 바로 '{kw}' 관련 소식인데요, {c['srcs']}곳이 넘는 언론사에서 보도가 이어지고 있어요.",
                  "아직 확인되지 않은 부분도 많아서, 지금까지 나온 보도 제목을 중심으로 흐름만 차분하게 정리해 볼게요."],
        "summary": [its[0]["title"], its[1]["title"] if len(its) > 1 else f"'{kw}' 관련 후속 보도가 이어지고 있어요", "정확한 사실관계는 공식 발표와 기사 원문으로 확인하세요"],
        "timeline": [{"t": i["when"].astimezone(k9).strftime("%m월 %d일 %H:%M"), "d": i["title"]} for i in tl],
        "sections": [{"h": "무슨 일이 있었나 (주요 보도)", "paras": ["언론 보도 제목으로 본 주요 내용이에요."], "points": [f"{i['title']} ({i['source']})" for i in its[:5]]},
                     {"h": "앞으로 지켜볼 점", "paras": ["수사나 조사가 진행 중인 사안은 결과에 따라 내용이 달라질 수 있어요. 추측보다는 공식 발표를 기다리는 게 좋아요."],
                      "points": ["관계 기관의 공식 발표", "후속 보도로 바뀌는 사실관계", "비슷한 일을 막기 위한 대책"]}],
        "checklist": {"title": "이슈 볼 때 체크할 것", "items": ["기사 원문과 날짜 확인하기", "확인 안 된 소문은 퍼뜨리지 않기", "당사자 신상 추측 댓글 삼가기"]},
        "faq": [], "outro": ["새로운 내용이 나오면 다시 정리해 볼게요. 여러분은 이 소식 어떻게 보셨나요?"],
        "tip": "확인된 사실과 추측은 꼭 나눠서 보기", "tags": [w for w in core[:6]] + ["오늘의이슈", "이슈정리", "사건사고", "뉴스정리"],
        "image_queries": guess_queries(c)}

QMAP = [(("화재", "산불", "불길", "불이"), ["forest fire smoke", "firefighter", "fire truck"]),
        (("해킹", "유출", "개인정보", "보안", "랜섬"), ["cyber security laptop", "hacker keyboard", "data security"]),
        (("흉기", "살인", "폭행", "피습", "난동", "범행", "구속", "체포"), ["police tape", "police car night", "crime scene tape"]),
        (("충돌", "추돌", "역주행", "교통", "고속도", "버스", "택시"), ["highway night traffic", "car accident road", "ambulance"]),
        (("마약", "밀수"), ["police investigation", "customs inspection", "handcuffs"]),
        (("세금", "기업", "회장", "갑질", "횡령", "배임", "공정위"), ["office documents business", "corporate building", "meeting room"]),
        (("바이러스", "농가", "가축", "작물", "축산"), ["farm field", "greenhouse farm", "countryside farm"]),
        (("지진", "폭우", "태풍", "폭설", "한파", "침수"), ["storm weather", "heavy rain city", "snow storm road"]),
        (("학교", "학생", "교사", "교육"), ["school classroom", "school hallway", "students desk"]),
        (("병원", "의료", "의사", "환자", "감염"), ["hospital corridor", "medical staff", "ambulance"]),
        (("드라마", "배우", "가수", "아이돌", "방송", "예능", "화제성"), ["tv studio lights", "concert stage", "film set"])]

def guess_queries(c):
    t = " ".join(i["title"] for i in c["items"][:8])
    for keys, q in QMAP:
        if any(k in t for k in keys):
            return q + ["city skyline dusk"]
    return ["city skyline dusk", "city street people", "korea seoul city"]

def build(now, base, out):
    up = os.path.join(base, "issue_used.json")
    used = json.load(open(up, encoding="utf-8")) if os.path.exists(up) else []
    items = fetch()
    print(f"  뉴스 {len(items)}건 수집")
    cl = cluster(items, now)
    pick = next((c for c in cl if c["srcs"] >= 2 and not is_used(c["core"], used)), None)
    if not pick:
        print("  새로 다룰 이슈가 없어 이번 회차는 건너뜁니다."); return None, None
    print(f"  고른 이슈: {' · '.join(pick['core'][:4])} (언론사 {pick['srcs']}곳, 기사 {len(pick['items'])}건)")
    a = write_llm(pick, now) if llm.enabled() else None
    if not a:
        print("  (Gemini 키 없음/실패 → 기사 정리형 템플릿으로 작성)")
        a = write_template(pick, now)
    pid = now.strftime("%Y%m%d-%H%M") + "-issue"
    a["cat"] = "hot"; a["id"] = pid
    cat = a.get("category", "사회")
    srcs = [{"title": i["title"], "link": i["link"], "source": i["source"]} for i in pick["items"][:8]]
    post = compose.build(a, now=now, base=base, out=out, pid=pid, kind="issue", label=f"이슈 · {cat}",
                         pal=random.Random(pid).choice(PALS), badge=f"오늘의 이슈 · {cat}", note=NOTE, sources=srcs,
                         timeline=(a.get("timeline") or [])[:5], photo_queries=(a.get("image_queries") or [])[:4], nphotos=3)
    post["keywords"] = pick["core"][:5]
    used.append({"core": pick["core"], "title": a["title"], "d": now.strftime("%Y-%m-%d")})
    json.dump(used[-2000:], open(up, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return post, a
