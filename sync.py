from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
import re, json, time

uk = ZoneInfo("Europe/London")
now = datetime.now(uk)
start = (now - timedelta(days=1)).date()
stop = (now + timedelta(days=14)).date()

def fetch(url, raw=False):
    with urlopen(Request(url, headers={"User-Agent":"BelfastRadar/1.0 (+https://github.com/gokis2/radar-podglad)"}), timeout=18) as r:
        s = r.read(8000000).decode("utf-8-sig")
    return s if raw else json.loads(s)

def stamp(s, zone=uk):
    d = datetime.fromisoformat(s)
    return int((d if d.tzinfo else d.replace(tzinfo=zone)).timestamp())

def event(name, venue, pos, begins, ends, url, estimate=False):
    lat, lon = map(float,pos)
    if not (54.42 < lat < 54.77 and -6.2 < lon < -5.7 and begins < ends <= begins+16*3600 and url.startswith("https://")):
        return None
    return dict(title=unescape(name).strip()[:120],venue=unescape(venue)[:80],lat=lat,lon=lon,
                start=begins,end=ends,url=url,estimate=estimate)

def cabaret():
    url=f"https://cabaretbelfast.com/wp-json/tribe/events/v1/events?start_date={start}&end_date={stop}&per_page=50"
    for x in fetch(url)["events"]:
        if not x.get("all_day") and not x.get("is_virtual") and not x.get("is_cancelled"):
            yield event(x["title"],"Cabaret Supper Club",(54.5959,-5.9279),stamp(x["utc_start_date"],timezone.utc),stamp(x["utc_end_date"],timezone.utc),x["url"])

def skiddle():
    s=fetch("https://www.skiddle.com/whats-on/events/Belfast/",True)
    for script in re.findall(r'<script[^>]*ld[+]json[^>]*>(.*?)</script>',s,re.S|re.I):
        data=json.loads(script)
        for x in data if isinstance(data,list) else data.get("@graph",[data]):
            if x.get("@type")!="Event" or not x.get("endDate") or re.search("cancel|postpon",str(x.get("eventStatus")),re.I): continue
            v=x["location"]
            if v.get("geo"):
                yield event(x["name"],v["name"],(v["geo"]["latitude"],v["geo"]["longitude"]),stamp(x["startDate"]),stamp(x["endDate"]),x["url"])

venues={"the telegraph building":(54.602,-5.934),"limelight":(54.5938,-5.9299),
"ulster hall":(54.5949,-5.9312),"mandela hall":(54.5847,-5.9359),
"waterfront hall":(54.5971,-5.9211),"oh yeah music centre":(54.6026,-5.9273),
"custom house square":(54.6017,-5.924),"ormeau park":(54.585,-5.912),
"ulster sports club":(54.601,-5.927),"voodoo belfast":(54.599,-5.932)}
def shine():
    for x in fetch("https://www.shine.net/events_json.php")["events"]:
        v=x["venue"]
        pos=next((p for k,p in venues.items() if v.lower().startswith(k)),None)
        if pos and not re.search("cancel|postpon",x["title"],re.I):
            t=stamp(x["startDate"]["date"])
            yield event(x["title"],v,pos,t,t+3*3600,x.get("ticketsUrl") or "https://www.shine.net/",True)

def theatre(client,name,pos,url):
    base=f"https://system.spektrix.com/{client}/api/v3/events"
    for show in fetch(f"{base}?instanceStart_from={start}&instanceStart_to={stop}")[:24]:
        duration=int(show.get("duration") or 0)
        if duration<10: continue
        for i in fetch(f"{base}/{show['id']}/instances?start_from={start}&start_to={stop}"):
            if i.get("cancelled"): continue
            t=stamp(i["startUtc"],timezone.utc)
            yield event(show["name"],name,pos,t,t+duration*60,url,True)

sources={"Cabaret":cabaret,"Skiddle":skiddle,"SHINE":shine,
"GOH":lambda:theatre("grandoperahousebelfast","Grand Opera House",(54.5954,-5.9351),"https://www.goh.co.uk/"),
"Lyric":lambda:theatre("lyricbelfast","Lyric Theatre",(54.5788,-5.9308),"https://lyrictheatre.co.uk/"),
"MAC":lambda:theatre("themac","The MAC",(54.6033,-5.9277),"https://themaclive.com/")}
file=Path("events.json")
old=json.loads(file.read_text(encoding="utf8")) if file.exists() else {"events":[]}
def collect(key):
    try:
        rows=[dict(x,source=key) for x in sources[key]() if x and now.timestamp()-1200<x["end"]<(now+timedelta(days=14)).timestamp()]
        if key=="Skiddle" and not rows: raise ValueError("Empty listing")
        print(key,len(rows))
        return rows,True
    except Exception as e:
        print(key,str(e)[:160])
        return [x for x in old["events"] if x["source"]==key and x["end"]>now.timestamp() and now.timestamp()-x["checked"]<86400],False

with ThreadPoolExecutor(5) as pool:
    results=list(pool.map(collect,sources))
events=[]
for rows,ok in results:
    for row in rows:
        if ok: row["checked"]=int(time.time())
        events.append(row)
unique={}
for x in sorted(events,key=lambda x:x["estimate"]):
    unique.setdefault((re.sub(r'\W','',x["title"].lower()),x["start"],round(x["lat"],2)),x)
if not unique: raise SystemExit("No usable events")
file.write_text(json.dumps(dict(failed=[k for k,(_,ok) in zip(sources,results) if not ok],events=sorted(unique.values(),key=lambda x:x["end"])),ensure_ascii=False,indent=1),encoding="utf8")

