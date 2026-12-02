# -*- coding: utf-8 -*-
"""
Google Gemini API 로 글 원고(JSON)를 쓰는 도우미 (키: GEMINI_API_KEY · 무료 키로 충분)
키가 없거나 실패하면 None 을 돌려주고, 호출한 쪽에서 예전 방식(직접 쓴 원고·템플릿)으로 넘어갑니다.
"""
import json, os, re, time, urllib.request

KEY = os.environ.get("GEMINI_API_KEY", "").strip()
API = "https://generativelanguage.googleapis.com/v1beta/"
_MODELS = None

def enabled():
    return bool(KEY)

def _req(url, body=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=timeout).read())

def _ver(name):
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else 0.0

def models():
    """쓸 수 있는 Flash 계열 모델을 최신 순으로 (이름이 바뀌어도 알아서 고름)"""
    global _MODELS
    if _MODELS is not None:
        return _MODELS
    names = []
    try:
        d = _req(API + "models?pageSize=200&key=" + KEY, timeout=30)
        names = [m["name"] for m in d.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception as e:
        print(f"  (Gemini 모델 목록 실패: {e})")
    bad = ("image", "tts", "live", "audio", "embedding", "vision", "learnlm", "gemma", "robotics", "computer")
    flash = [n for n in names if "flash" in n and not any(b in n for b in bad)]
    stable = [n for n in flash if not any(x in n for x in ("preview", "exp", "lite"))]
    lite = [n for n in flash if "lite" in n and not any(x in n for x in ("preview", "exp"))]
    pre = [n for n in flash if n not in stable and n not in lite]
    order = sorted(stable, key=_ver, reverse=True) + sorted(pre, key=_ver, reverse=True) + sorted(lite, key=_ver, reverse=True)
    _MODELS = order or ["models/gemini-2.5-flash", "models/gemini-2.0-flash"]
    print(f"  Gemini 모델 후보: {', '.join(m.split('/')[-1] for m in _MODELS[:4])}")
    return _MODELS

def _parse(txt):
    txt = txt.strip()
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    try:
        return json.loads(txt)
    except Exception:
        m = re.search(r"\{.*\}", txt, re.S)
        return json.loads(m.group(0)) if m else None

def gen_json(prompt, temperature=0.85, tries=2):
    """프롬프트 → JSON(dict). 실패하면 None"""
    if not KEY:
        return None
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json", "maxOutputTokens": 12000}}
    for m in models()[:3]:
        for k in range(tries):
            try:
                d = _req(API + m + ":generateContent?key=" + KEY, body)
                parts = d["candidates"][0]["content"]["parts"]
                out = _parse("".join(p.get("text", "") for p in parts))
                if isinstance(out, dict):
                    print(f"  Gemini 원고 완료 ({m.split('/')[-1]})")
                    return out
            except Exception as e:
                print(f"  Gemini 실패 ({m.split('/')[-1]}, {k + 1}회): {str(e)[:160]}")
                time.sleep(4 + 6 * k)
    return None
