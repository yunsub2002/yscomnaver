# -*- coding: utf-8 -*-
"""
심층 분석 글 (요일별 분야 · 직접 쓴 장문 원고 + 자체 제작 디자인 이미지 4~6장)
  월 재테크·경제 · 화 IT·디지털 · 수 육아·교육 · 목 건강·생활 · 금 음식·요리 · 토 여행 · 일 영화·책·음악
본문에는 '[📷 사진 N]' 자리 표시가 들어가서 네이버 블로그에 사진을 어디에 넣을지 바로 알 수 있습니다.
"""
import html, json, os, random, re
import render

HERE = os.path.dirname(os.path.abspath(__file__))
WEEK = ["money", "it", "parenting", "health", "food", "travel", "culture"]
# 2026.12: 하루 2편, 분야를 순서대로 돌아가며 (경제·영화·세금·지식·앨범·정치·문화 + 생활 정보)
_MAIN = ["economy", "movie", "tax", "knowledge", "album", "politics", "culture"]       # 주력 분야 (매 바퀴 한 번씩)
ROT = [c for info in ["money", "it", "health", "food", "travel", "parenting"] for c in _MAIN + [info]]   # 주력 7 + 생활 정보 1
CAT = {"economy": "경제", "tax": "세금", "politics": "정치·제도", "knowledge": "지식", "movie": "영화", "album": "앨범·음악",
       "money": "재테크·경제", "it": "IT·디지털", "parenting": "육아·교육", "health": "건강·생활",
       "food": "음식·요리", "travel": "여행", "culture": "영화·책·음악", "life": "살림·생활"}
NOTE = {"money": "※ 이 글은 일반적인 금융 상식을 정리한 것으로, 특정 상품의 가입이나 투자를 권유하지 않습니다. 세금·금리 등 세부 기준은 시기에 따라 바뀌니 해당 기관에서 최신 내용을 꼭 확인하세요.",
        "health": "※ 이 글은 일반적인 생활 건강 정보이며 의학적 진단이나 치료를 대신하지 않습니다. 증상이 있거나 지병이 있다면 전문의와 상담하세요.",
        "tax": "※ 이 글은 일반적인 세금 상식을 정리한 것입니다. 세법과 공제 기준은 해마다 바뀔 수 있으니 국세청·홈택스 등에서 최신 기준을 확인하고, 개인 상황은 세무 전문가와 상담하세요.",
        "economy": "※ 이 글은 경제 개념을 쉽게 풀어 쓴 일반 정보이며, 특정 자산의 매수·매도나 투자를 권유하지 않습니다.",
        "politics": "※ 이 글은 제도와 절차를 설명하는 일반 정보이며, 특정 정당이나 정치인을 지지하거나 반대하지 않습니다. 세부 규정은 법령과 공식 기관 안내를 확인하세요.",
        "parenting": "※ 아이마다 발달 속도와 성향이 다릅니다. 걱정되는 부분이 있다면 소아청소년과나 전문 기관에 상담해 보세요."}

def esc(s):
    return html.escape(str(s), quote=True)

def load_bank():
    bank = {}
    d = os.path.join(HERE, "articles")
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            for a in json.load(open(os.path.join(d, f), encoding="utf-8")):
                bank.setdefault(a["cat"], []).append(a)
    return bank

def pick(now, base):
    bank = load_bank()
    up = os.path.join(base, "deep_used.json")
    used = json.load(open(up, encoding="utf-8")) if os.path.exists(up) else []
    pri = [a for v in bank.values() for a in v if a.get("priority") and a["id"] not in used]   # 2026.12.04: 검색·고단가 우선 글 먼저 (id 순)
    if pri:
        a = sorted(pri, key=lambda x: x["id"])[0]; used.append(a["id"])
        json.dump(used, open(up, "w", encoding="utf-8")); return a
    rp = os.path.join(base, "deep_rot.json")
    ri = json.load(open(rp, encoding="utf-8")).get("i", 0) if os.path.exists(rp) else 0
    rot = ROT[ri % len(ROT):] + ROT[:ri % len(ROT)]            # 분야를 순서대로 돌아가며 (2026.12)
    order = [c for c in rot if any(a["id"] not in used for a in bank.get(c, []))] or rot
    json.dump({"i": ri + rot.index(order[0]) + 1}, open(rp, "w", encoding="utf-8"))
    for c in order:
        fresh = [a for a in bank.get(c, []) if a["id"] not in used]
        if fresh:
            a = fresh[0]
            break
    else:                                                       # 전부 썼으면 가장 오래된 것부터 다시
        allx = [a for v in bank.values() for a in v]
        a = sorted(allx, key=lambda x: used.index(x["id"]) if x["id"] in used else -1)[0]
        used.remove(a["id"])
    used.append(a["id"])
    json.dump(used, open(up, "w", encoding="utf-8"))
    return a

TOPIC_HINT = {"money": "재테크·경제·생활금융 (예: 세금, 연말정산, 청약, 보험, 대출, 소비 습관, 신용점수, 새 제도)",
              "it": "IT·디지털 (예: 스마트폰 기능, AI 도구 활용, 보안·사기 예방, 앱, 가전, 개인정보)",
              "parenting": "육아·교육 (예: 연령별 발달, 학습 습관, 학교생활, 놀이, 훈육, 교육 제도)",
              "health": "건강·생활 (예: 계절 질환, 수면, 운동, 식습관, 증상별 생활 관리, 검진)",
              "food": "음식·요리 (예: 제철 식재료, 보관법, 간단 레시피, 식품 안전, 외식 상식)",
              "travel": "여행 (예: 계절 여행지 유형, 준비물, 교통·숙소 요령, 해외여행 제도, 안전)",
              "culture": "문화·상식 (예: 영화·책·음악 이야기, 역사 상식, 과학 상식, 신조어·트렌드 해설)",
              "economy": "경제 개념 (예: 금리, 환율, 물가, 경기, 무역, 경제 지표 읽는 법) — 투자 권유 금지",
              "tax": "세금 상식 (예: 연말정산, 종합소득세, 부가세, 재산세, 상속·증여 기본, 절세 제도) — 최신 기준 확인 안내",
              "politics": "정치·제도 (예: 국회·정부 구조, 법이 만들어지는 과정, 선거 제도, 지방자치, 헌법 상식) — 중립적 설명, 특정 정당·인물 평가 금지",
              "knowledge": "지식·교양 (예: 과학, 역사, 인체, 우주, 언어, 생활 속 원리)",
              "movie": "영화 (예: 명작 영화 해설, 장르 이야기, 영화 용어, 감독·연출 기법) — 스포일러 최소화",
              "album": "앨범·음악 (예: 명반 소개, 장르의 역사, 음악 용어, 듣는 법) — 가사 인용 금지"}

def fresh_llm(now, base):
    """Gemini 로 지금까지 안 쓴 새 주제의 심층 원고 쓰기 (실패하면 None)"""
    import llm
    if not llm.enabled():
        return None
    tp = os.path.join(base, "deep_titles.json")
    titles = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else []
    for x in load_bank().values():
        titles += [a["title"] for a in x]
    rp = os.path.join(base, "deep_rot.json")
    ri = json.load(open(rp, encoding="utf-8")).get("i", 0) if os.path.exists(rp) else 0
    cat = ROT[ri % len(ROT)]
    json.dump({"i": ri + 1}, open(rp, "w", encoding="utf-8"))
    month = now.month
    prompt = f"""너는 네이버 블로그 상위 노출 '정보 공유' 글 작가야. 오늘은 {now.year}년 {month}월 {now.day}일이고 분야는 {TOPIC_HINT[cat]}야.
이 시기({month}월)에 사람들이 실제로 많이 검색할 만한, 아래 목록과 겹치지 않는 '완전히 새로운 주제' 하나를 골라 심층 정보 글을 써 줘.

[이미 쓴 글 제목 — 비슷한 주제도 피할 것]
{chr(10).join('- ' + t for t in titles[-150:])}

[규칙]
- 정확한 일반 상식만. 바뀔 수 있는 금액·기준·날짜는 단정하지 말고 '해당 기관에서 최신 기준 확인'을 덧붙여.
- 특정 상품·업체 광고 금지. 의료·투자는 일반 정보로만.
- 친근한 해요체, 본문 2,300~2,900자. 표 1개(항목 3~5행) 포함. 첫 문단은 공감 가는 후킹.
- 제목은 검색 키워드가 앞에 오는 30~40자.

[JSON 형식으로만]
{{"title": "...", "subtitle": "...", "emoji": "이모지 1개", "summary": ["핵심1","핵심2","핵심3"], "intro": ["...","..."],
"sections": [{{"h": "...", "paras": ["...","..."]}}, {{"h": "...", "paras": ["..."], "points": ["...","...","..."]}},
 {{"h": "...", "paras": ["..."], "table": {{"title": "...", "head": ["구분","...","..."], "rows": [["...","...","..."]]}}}}, {{"h": "...", "paras": ["...","..."]}}],
"checklist": {{"title": "...", "items": ["...","...","...","..."]}}, "faq": [{{"q": "...", "a": "..."}},{{"q": "...", "a": "..."}}],
"outro": ["..."], "tip": "40자 이내 한 줄 팁", "tags": ["띄어쓰기 없는 태그 10개"],
"image_queries": ["이 주제에 어울리는 무료 스톡사진 영어 검색어 4개 (사물·장소·분위기)"]}}"""
    a = llm.gen_json(prompt, temperature=.9)
    if not a or not a.get("title") or len(a.get("summary", [])) < 3 or not a.get("sections"):
        return None
    if any(a["title"].strip() == t.strip() for t in titles):
        return None
    a["cat"] = cat; a["id"] = "ai-" + now.strftime("%Y%m%d%H%M")
    titles.append(a["title"])
    json.dump(titles[-1000:], open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return a

DEFQ = {"economy": ["stock market chart", "city skyline business", "coins graph"], "tax": ["tax documents calculator", "receipts paperwork", "office desk documents"],
        "politics": ["parliament building", "voting ballot box", "courthouse columns"], "knowledge": ["science laboratory", "universe stars", "library books"],
        "movie": ["cinema theater", "film reel", "movie projector"], "album": ["vinyl record player", "music studio", "headphones music"],
        "money": ["money saving", "calculator finance", "coins"], "it": ["smartphone desk", "laptop technology", "digital security"],
        "parenting": ["child playing", "family home", "kids learning"], "health": ["healthy lifestyle", "morning walk", "healthy food"],
        "food": ["cooking kitchen", "fresh vegetables", "home meal"], "travel": ["travel suitcase", "airport", "scenic road trip"],
        "culture": ["library books", "cinema", "music headphones"]}

def build(now, base, out):
    import compose
    a = fresh_llm(now, base)
    if a:
        print(f"  새 주제 (Gemini): {a['title']}")
    else:
        a = pick(now, base)
    pid = now.strftime("%Y%m%d") + "-deep"
    n = 2
    while os.path.exists(os.path.join(base, "posts", pid + ".json")):
        pid = now.strftime("%Y%m%d") + f"-deep{n}"; n += 1
    cat = a["cat"]
    catname = CAT.get(cat, "생활")
    post = compose.build(a, now=now, base=base, out=out, pid=pid, kind="deep", label=f"심층 · {catname}", pal=cat, badge=catname,
                         note=NOTE.get(cat), photo_queries=a.get("image_queries") or DEFQ.get(cat), nphotos=3)
    post.update({"theme": catname, "keywords": [catname], "edition": "deep", "entry": a["id"], "_article": a})
    return post
