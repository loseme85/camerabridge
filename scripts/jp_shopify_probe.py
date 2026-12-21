import json, os, time, requests
os.makedirs("out", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (compatible; CameraBridgeBot/1.0; +https://camerabridge.io)"}
SHOPS = ["https://www.enzo-shop.com", "https://fivestarcamera.net"]
report = {}
for base in SHOPS:
    rows, log = [], []
    for page in range(1, 6):
        r = requests.get(f"{base}/products.json", params={"limit": 250, "page": page}, headers=H, timeout=30)
        log.append([page, r.status_code, len(r.content)])
        if r.status_code != 200:
            break
        prods = r.json().get("products", [])
        if not prods:
            break
        for p in prods:
            text = (p.get("title", "") + " " + p.get("vendor", "") + " " + " ".join(p.get("tags", []) if isinstance(p.get("tags"), list) else [str(p.get("tags"))])).lower()
            if "leica" in text or "ライカ" in text or "leitz" in text:
                v = (p.get("variants") or [{}])[0]
                rows.append({"title": p.get("title"), "handle": p.get("handle"), "price": v.get("price"), "available": v.get("available"), "type": p.get("product_type"), "tags": p.get("tags"), "img": (p.get("images") or [{}])[0].get("src"), "body": (p.get("body_html") or "")[:600]})
        time.sleep(3)
    rb = requests.get(base + "/robots.txt", headers=H, timeout=30)
    report[base] = {"log": log, "leica": len(rows), "available": sum(1 for x in rows if x["available"]), "robots": rb.text[:1500]}
    json.dump(rows, open("out/" + base.split("//")[1].replace(".", "_") + ".json", "w"), ensure_ascii=False, indent=1)
json.dump(report, open("out/report.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "robots"} for k, v in report.items()}, ensure_ascii=False))
