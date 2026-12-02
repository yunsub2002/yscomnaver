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
CAT = {"money": "재테크·경제", "it": "IT·디지털", "parenting": "육아·교육", "health": "건강·생활",
       "food": "음식·요리", "travel": "여행", "culture": "영화·책·음악", "life": "살림·생활"}
NOTE = {"money": "※ 이 글은 일반적인 금융 상식을 정리한 것으로, 특정 상품의 가입이나 투자를 권유하지 않습니다. 세금·금리 등 세부 기준은 시기에 따라 바뀌니 해당 기관에서 최신 내용을 꼭 확인하세요.",
        "health": "※ 이 글은 일반적인 생활 건강 정보이며 의학적 진단이나 치료를 대신하지 않습니다. 증상이 있거나 지병이 있다면 전문의와 상담하세요.",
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
    want = WEEK[now.weekday()]
    order = [want] + [c for c in WEEK if c != want]           # 그 요일 분야가 다 떨어지면 다른 분야에서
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
              "culture": "문화·상식 (예: 영화·책·음악 이야기, 역사 상식, 과학 상식, 신조어·트렌드 해설)"}

def fresh_llm(now, base):
    """Gemini 로 지금까지 안 쓴 새 주제의 심층 원고 쓰기 (실패하면 None)"""
    import llm
    if not llm.enabled():
        return None
    tp = os.path.join(base, "deep_titles.json")
    titles = json.load(open(tp, encoding="utf-8")) if os.path.exists(tp) else []
    for x in load_bank().values():
        titles += [a["title"] for a in x]
    cat = WEEK[now.weekday()]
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

DEFQ = {"money": ["money saving", "calculator finance", "coins"], "it": ["smartphone desk", "laptop technology", "digital security"],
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
