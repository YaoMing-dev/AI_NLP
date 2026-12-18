"""
End-to-end smoke / regression check against a running backend.

Usage (backend on :8000, DB imported, admin seeded):
    python tests/smoke_api.py --save tests/baseline.json     # record behaviour
    python tests/smoke_api.py --compare tests/baseline.json  # diff after a change

Exit code 1 if any check fails or differs from the baseline.
"""
import argparse
import json
import os
import sys

import httpx

BASE = os.environ.get("SMOKE_BASE_URL", "http://127.0.0.1:8000")
ADMIN_USER = os.environ.get("SMOKE_ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("SMOKE_ADMIN_PASS", "admin123")

NER_SAMPLES = [
    "Bệnh nhân nam 45 tuổi bị viêm phổi, sốt cao và ho có đờm.",
    "Bác sĩ chỉ định chụp X-quang và dùng paracetamol, amoxicillin.",
    "Người bệnh tiểu đường type 2 cần xét nghiệm máu định kỳ và dùng insulin.",
    "Sau phẫu thuật tim, bệnh nhân được vật lý trị liệu và theo dõi huyết áp.",
]
URL_SAMPLE = "https://www.vinmec.com/vie/chuyen-khoa/suc-khoe-tong-quat/"


def _entities(sentences):
    """Order-independent, comparable view of NER output."""
    out = []
    for s in sentences:
        for e in s["entities"]:
            out.append([e["type"], e["text"], e["start"], e["end"], e["source"]])
    return sorted(out)


def collect(client: httpx.Client) -> dict:
    r = {}

    r["health"] = client.get("/api/health").json()

    bad = client.post("/api/auth/login", json={"username": ADMIN_USER, "password": "definitely-wrong"})
    r["login_wrong_password"] = bad.status_code

    login = client.post("/api/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
    r["login_ok"] = login.status_code
    token = login.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    r["no_token_me"] = client.get("/api/auth/me").status_code
    me = client.get("/api/auth/me", headers=h).json()
    r["me"] = {k: me[k] for k in ("username", "role", "roles")}

    paged = client.get("/api/labeling/articles/paged", params={"page": 1, "page_size": 5}, headers=h)
    pj = paged.json()
    r["articles_paged"] = {"status": paged.status_code, "total": pj.get("total"),
                           "ids": [a["article_id"] for a in pj.get("items", [])]}

    art = client.get("/api/labeling/articles/5", headers=h)
    aj = art.json()
    r["article_5"] = {"status": art.status_code, "url": aj.get("url"), "len": len(aj.get("clean_text") or "")}

    r["admin_stats"] = client.get("/api/admin/stats", headers=h).json()
    r["dashboard_summary"] = client.get("/api/admin/dashboard-summary", headers=h).json()
    r["users"] = sorted(u["username"] for u in client.get("/api/users", headers=h).json())
    r["feedback_stats"] = client.get("/api/feedback/stats", headers=h).json()
    r["review_queue_as_admin"] = client.get("/api/labeling/review/queue", headers=h).status_code

    r["ner_without_token"] = client.post("/api/ner/analyze-text", json={"text": NER_SAMPLES[0]}).status_code
    r["crawl_history_without_token"] = client.get("/api/crawl/history").status_code
    r["ner_url_internal_target"] = client.post(
        "/api/ner/analyze-url", json={"url": "http://127.0.0.1:8000/api/health"}, headers=h).status_code

    ner = []
    for text in NER_SAMPLES:
        resp = client.post("/api/ner/analyze-text", json={"text": text}, headers=h)
        ner.append({"status": resp.status_code, "entities": _entities(resp.json()["sentences"])})
    r["ner_text"] = ner

    url = client.post("/api/ner/analyze-url", json={"url": URL_SAMPLE}, headers=h, timeout=120)
    uj = url.json() if url.status_code == 200 else {}
    r["ner_url"] = {"status": url.status_code,
                    "has_sentences": bool(uj.get("sentences")),
                    "has_entities": bool(uj.get("stats", {}).get("total_entities"))}
    return r


def diff(old, new, path=""):
    if isinstance(old, dict) and isinstance(new, dict):
        for k in sorted(set(old) | set(new)):
            yield from diff(old.get(k), new.get(k), f"{path}.{k}")
    elif old != new:
        yield f"{path}: {json.dumps(old, ensure_ascii=False)[:300]}  ->  {json.dumps(new, ensure_ascii=False)[:300]}"


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--save")
    g.add_argument("--compare")
    args = ap.parse_args()

    with httpx.Client(base_url=BASE, timeout=60) as client:
        result = collect(client)

    hard_failures = []
    if result["login_wrong_password"] != 401:
        hard_failures.append("wrong password must return 401")
    if result["login_ok"] != 200:
        hard_failures.append("admin login failed")
    if result["no_token_me"] not in (401, 403):
        hard_failures.append("/me without token must be rejected")
    if result.get("ner_without_token") not in (401, 403):
        hard_failures.append("NER without token must be rejected")
    if result.get("crawl_history_without_token") not in (401, 403):
        hard_failures.append("crawler without token must be rejected")
    if result.get("ner_url_internal_target") != 400:
        hard_failures.append("analyze-url must refuse internal addresses")

    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        print(f"saved {args.save}")
    else:
        with open(args.compare, encoding="utf-8") as f:
            baseline = json.load(f)
        changes = list(diff(baseline, result))
        for c in changes:
            print("DIFF", c)
        print(f"{len(changes)} difference(s) vs baseline")
        hard_failures += [f"differs: {c}" for c in changes]

    for f in hard_failures:
        print("FAIL", f)
    sys.exit(1 if hard_failures else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
