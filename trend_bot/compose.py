# -*- coding: utf-8 -*-
"""
원고(dict) → 블로그 글 + 이미지 (심층 글 · 사건·이슈 글 공용) — 2026.12
  · 이미지 순서 = 본문 [📷 사진 N] 순서 (1번부터 차례대로)
  · 실제 사진(Pixabay / Openverse CC0) 2~3장 + 디자인 카드(레이아웃·색을 글마다 무작위)
  · 사진 출처는 본문 맨 끝에 표기
"""
import base64, html, io, json, os, random
import render, photos

def esc(s):
    return html.escape(str(s), quote=True)

def _data_uri(path):
    with open(path, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()

def get_photos(queries, n, base, seed, out, pid):
    """사진 n장 → [(rel_path, credit, page)] (실패하면 있는 만큼)"""
    if not queries or n <= 0:
        return []
    up = os.path.join(base, "photo_used.json")
    used = json.load(open(up, encoding="utf-8")) if os.path.exists(up) else []
    got = []
    try:
        for ph in photos.find(list(queries), n, set(used), seed):
            rel = f"data/img/{pid}-ph{len(got) + 1}.jpg"
            try:
                photos.download(ph, os.path.join(out, rel))
                got.append((rel, ph["credit"], ph.get("page", "")))
                used.append(ph["id"])
            except Exception as ex:
                print(f"  사진 내려받기 실패: {ex}")
    except Exception as ex:
        print(f"  사진 검색 실패: {ex}")
    json.dump(used[-3000:], open(up, "w", encoding="utf-8"))
    return got

def build(a, *, now, base, out, pid, kind, label, pal, badge, note=None, sources=None, timeline=None, photo_queries=None, nphotos=3):
    rnd = random.Random(pid)
    date = f"{now.year}. {now.month}. {now.day}."
    ph = get_photos(photo_queries or a.get("image_queries") or [], nphotos, base, pid, out, pid)
    ph_iter = iter(ph)

    # ---------- 이미지 계획 (본문 순서대로) ----------
    plan, marks = [], {}       # plan: (type, kind_or_None, data, rel)
    def add(where, label_, kind_=None, data=None, photo=None):
        n = len(plan) + 1
        if photo:                                         # 실제 사진 그대로
            plan.append(("photo", None, None, photo[0], photo[1]))
        else:
            plan.append(("card", kind_, data, f"data/img/{pid}-{n}.jpg", ""))
        marks.setdefault(where, []).append((n, label_))

    cover_ph = next(ph_iter, None)
    if cover_ph:
        add("top", "대표 이미지", "photo_cover", {"img": _data_uri(os.path.join(out, cover_ph[0])), "title": a["title"], "subtitle": a.get("subtitle", ""),
            "badge": badge, "foot": date, "credit": cover_ph[1], "layout": rnd.randint(0, 2)})
    else:
        add("top", "대표 이미지", "news_cover" if kind == "issue" else "cover",
            {"title": a["title"], "subtitle": a.get("subtitle", ""), "badge": badge, "emoji": a.get("emoji"), "foot": date})
    add("summary", "핵심 요약", "summary", {"title": a.get("summary_title", "이 글의 핵심 3가지"), "items": a["summary"][:3],
        "kicker": "3줄 요약" if kind == "issue" else "핵심 요약"})
    if timeline:
        add("timeline", "흐름 정리", "timeline", {"title": "한눈에 보는 흐름", "items": timeline, "kicker": "TIMELINE", "foot": "※ 보도 시점 기준 정리"})
    pt = tb = False
    secs = a.get("sections", [])
    for i, s in enumerate(secs):
        if s.get("table") and not tb:
            t = s["table"]; add(f"s{i}", "비교표", "table", {"title": t.get("title", s["h"]), "head": t["head"], "rows": t["rows"]}); tb = True
        elif s.get("points") and not pt:
            add(f"s{i}", s["h"], "points", {"title": s["h"], "items": s["points"][:5], "no": f"{i + 1:02d}", "kicker": f"POINT {i + 1}"}); pt = True
        if i in (0, 2) or (i == len(secs) - 1 and i > 0 and i not in (0, 2)):
            p_ = next(ph_iter, None)
            if p_:
                add(f"s{i}", "참고 사진", photo=p_)
    if a.get("checklist") and a["checklist"].get("items"):
        add("check", "체크리스트", "checklist", {"title": a["checklist"]["title"], "items": a["checklist"]["items"][:6]})
    if a.get("tip"):
        if cover_ph and rnd.random() < .6:
            add("end", "한 줄 정리", "photo_quote", {"img": _data_uri(os.path.join(out, cover_ph[0])), "text": a["tip"],
                "kicker": "기억해 둘 한 가지", "credit": cover_ph[1]})
        else:
            add("end", "팁 카드", "tip", {"text": a["tip"], "kicker": "기억해 둘 한 가지"})

    # ---------- 본문 ----------
    H, T = [], []
    def mark(where):
        for n, l in marks.get(where, []):
            H.append(f'<p class="ph-mark">📷 사진 {n} · {esc(l)}</p>'); T.append(f"[📷 사진 {n} · {l}]")
    def p(t):
        H.append(f"<p>{esc(t)}</p>"); T.append(t)
    def blank():
        H.append("<p></p>"); T.append("")
    def h3(t, tt=None):
        H.append(f"<h3>{esc(t)}</h3>"); T.append("━━━━━━━━━━━━\n" + (tt or t))

    mark("top"); blank()
    for x in a.get("intro", []):
        p(x); blank()
    h3("📌 3줄 요약" if kind == "issue" else "📌 이 글의 핵심")
    for i, x in enumerate(a["summary"][:3], 1):
        p(f"{i}. {x}")
    mark("summary"); blank()
    if timeline:
        h3("🕒 지금까지의 흐름")
        for x in timeline:
            p(f"· {x.get('t', '')} — {x.get('d', '')}")
        mark("timeline"); blank()
    for i, s in enumerate(secs):
        h3(f"{i + 1}. {s['h']}", f"■ {i + 1}. {s['h']}")
        for x in s.get("paras", []):
            p(x); blank()
        if s.get("points"):
            H.append("<ul>" + "".join(f"<li>{esc(x)}</li>" for x in s["points"]) + "</ul>")
            T.extend(f"▶ {x}" for x in s["points"]); blank()
        if s.get("table"):
            t = s["table"]
            H.append("<table border='1' cellpadding='6' style='border-collapse:collapse'><tr>" + "".join(f"<th>{esc(h)}</th>" for h in t["head"]) + "</tr>"
                     + "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in t["rows"]) + "</table>")
            T.append(" | ".join(t["head"])); T.extend("· " + " | ".join(r) for r in t["rows"]); blank()
        if s.get("tip"):
            p(f"✔ 포인트: {s['tip']}"); blank()
        mark(f"s{i}")
        if marks.get(f"s{i}"):
            blank()
    if a.get("checklist") and a["checklist"].get("items"):
        h3(f"✅ {a['checklist']['title']}")
        for x in a["checklist"]["items"]:
            p(f"☑ {x}")
        mark("check"); blank()
    if a.get("faq"):
        h3("❓ 자주 묻는 질문")
        for q in a["faq"]:
            p(f"Q. {q['q']}"); p(f"A. {q['a']}"); blank()
    h3("✍️ 마무리")
    for x in (a["outro"] if isinstance(a.get("outro"), list) else [a.get("outro", "")]):
        if x:
            p(x)
    mark("end"); blank()
    if sources:
        h3("📰 참고한 기사")
        for s in sources[:8]:
            H.append(f'<p>· <a href="{esc(s["link"])}">{esc(s["title"])}</a> ({esc(s.get("source", ""))})</p>'); T.append(f"· {s['title']} ({s.get('source', '')}) {s['link']}")
        blank()
    if note:
        H.append(f"<p><i>{esc(note)}</i></p>"); T.append(note); blank()
    if ph:
        cr = " / ".join(sorted({c for _, c, _ in ph}))
        H.append(f"<p><small>사진 출처: {esc(cr)}</small></p>"); T.append(f"사진 출처: {cr}")
    tags = [t.replace(" ", "").replace("#", "") for t in a.get("tags", [])][:10]
    p(" ".join("#" + t for t in tags if t))

    # ---------- 이미지 만들기 ----------
    cards = [(k, d, pal, rel) for typ, k, d, rel, _ in plan if typ == "card"]
    ok = set(render.render_all(cards, out))
    imgs = [rel for typ, k, d, rel, _ in plan if typ == "photo" or rel in ok]
    return {"id": pid, "kind": kind, "label": label, "theme": badge, "title": a["title"],
            "html": "\n".join(H), "text": "\n".join(T), "tags": tags, "keywords": [badge], "edition": kind,
            "created": now.isoformat(), "images": imgs, "chars": len("".join(T))}
