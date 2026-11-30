"""밤샘 조사(2026-12-01): 이 맥이 Shopify 429라 이탈리아 Shopify 후보 2곳의 products.json을 GitHub 서버에서 받는다.
우회하지 않음 — 쪽마다 한 번씩, 2초 간격. site-test 브랜치에서만."""
import json, time, requests
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
SHOPS = {"camistry": "https://camistry.eu", "puntofoto": "https://puntofotonline.com"}
for name, base in SHOPS.items():
    allp, info = [], {}
    for path in ("/robots.txt",):
        try:
            r = requests.get(base + path, headers={"User-Agent": UA}, timeout=25)
            info["robots"] = r.text[:3000]
        except Exception as e:
            info["robots"] = repr(e)
    for page in range(1, 30):
        try:
            r = requests.get(f"{base}/products.json?limit=250&page={page}", headers={"User-Agent": UA}, timeout=30)
        except Exception as e:
            info["error"] = repr(e); break
        info.setdefault("status", []).append(r.status_code)
        if r.status_code != 200:
            break
        ps = r.json().get("products", [])
        if not ps:
            break
        allp += ps
        time.sleep(2)
    json.dump({"info": info, "products": allp}, open(f"probe_{name}.json", "w"), ensure_ascii=False)
    print(name, info.get("status"), len(allp), sum(1 for p in allp if "leica" in (p["title"] + p["vendor"]).lower()))
