import os, re, json, time
import feedparser

FEEDS = [
 "https://news.google.com/rss/search?q=AI+stocks+when:1d&hl=en-US&gl=US&ceid=US:en",
 "https://news.google.com/rss/search?q=Nvidia+OR+OpenAI+market+when:1d&hl=en-US&gl=US&ceid=US:en",
 "https://www.cnbc.com/id/19854910/device/rss/rss.html",
 "https://www.cnbc.com/id/20910258/device/rss/rss.html",
 "https://feeds.content.dowjones.io/public/rss/mw_topstories",
]
KW = ["ai","artificial intelligence","nvidia","openai","chip","semiconductor","data center","anthropic","gemini","oracle","amd","broadcom"]
OUT = "docs/data.json"
MODEL = "claude-sonnet-5-5"
state = {"items": [], "seen": [], "updated": ""}
if os.path.exists(OUT):
    state = json.load(open(OUT, encoding="utf-8"))

def fetch_new():
    seen, out = set(state["seen"]), []
    for url in FEEDS:
        try:
            for e in feedparser.parse(url).entries:
                link, title = e.get("link"), e.get("title", "")
                if not link or link in seen: continue
                seen.add(link)
                s = re.sub("<[^>]+>", "", e.get("summary", ""))[:400]
                b = (title + " " + s).lower()
                if any(re.search(r"\b" + re.escape(k) + r"\b", b) for k in KW):
                    out.append({"title": title, "summary": s, "link": link})
        except Exception as ex:
            print("feed error", url, ex)
    state["seen"] = list(seen)[-3000:]
    return out[:30]

def by_keyword(entries):
    rules = [("ลบ", "fall|drop|slump|plunge|sell-?off|miss|fear|bubble|doubt|probe|lawsuit|cut|slide|tumble"),
             ("ต้องการ", "power|electric|memory|shortage|capacity|data center|energy|grid"),
             ("ผลงาน", "launch|unveil|release|introduc|model|agent|announce"),
             ("บวก", "rise|surge|rally|beat|record|jump|gain|soar|growth|upgrade")]
    res = []
    for e in entries:
        t = e["title"].lower(); cat = "ทิศทาง"
        for c, p in rules:
            if re.search(p, t): cat = c; break
        res.append({"cat": cat, "headline": e["title"], "summary": "", "importance": 3, "link": e["link"]})
    return res

def by_claude(entries):
    from anthropic import Anthropic
    text = "\n\n".join(f"[{i}] {e['title']}\n{e['summary']}" for i, e in enumerate(entries))
    p = """คุณคือ agent คัดแยกข่าว เก็บเฉพาะข่าวหุ้น/ตลาดที่โยงกับ AI ตัดข่าวอื่นทิ้ง ตอบภาษาไทย ห้ามเดา สรุปไม่เกิน 2 ประโยค เฉพาะข้อเท็จจริง/ตัวเลข
หมวด: "ลบ" "บวก" "ผลงาน"(สิ่งที่ AI สร้าง/เปิดตัว) "ต้องการ"(ชิป ไฟฟ้า เงินทุน) "ทิศทาง"
ตอบ JSON array เท่านั้น: [{"id":เลข,"cat":"...","headline":"หัวข้อสั้น","summary":"...","importance":1-5}] ข่าวไม่เกี่ยวข้องไม่ต้องใส่
ข่าว:
""" + text
    m = Anthropic().messages.create(model=MODEL, max_tokens=4000, messages=[{"role": "user", "content": p}])
    raw = re.sub(r"^```(?:json)?|```$", "", m.content[0].text.strip(), flags=re.M).strip()
    res = []
    for r in json.loads(raw):
        i = r.get("id")
        if isinstance(i, int) and 0 <= i < len(entries):
            res.append({"cat": r.get("cat", "ทิศทาง"), "headline": r.get("headline", ""), "summary": r.get("summary", ""),
                        "importance": r.get("importance", 3), "link": entries[i]["link"]})
    return res

entries = fetch_new()
if entries:
    try:
        new = by_claude(entries) if os.getenv("ANTHROPIC_API_KEY") else by_keyword(entries)
    except Exception as ex:
        print("claude error, fallback:", ex); new = by_keyword(entries)
    stamp = time.strftime("%Y-%m-%d %H:%M UTC")
    for n in new: n["added"] = stamp
    state["items"] = (new + state["items"])[:200]
state["updated"] = time.strftime("%Y-%m-%d %H:%M UTC")
os.makedirs("docs", exist_ok=True)
json.dump(state, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("new:", len(entries), "total:", len(state["items"]))
