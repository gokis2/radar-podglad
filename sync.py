from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
import re, json, time, catalog

uk = ZoneInfo("Europe/London")
now = datetime.now(uk)
start = (now - timedelta(days=1)).date()
stop = (now + timedelta(days=45)).date()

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
    for x in json.loads(catalog.shell(url))["events"]:
        if not x.get("all_day") and not x.get("is_virtual") and not x.get("is_cancelled"):
            yield event(x["title"],"Cabaret Supper Club",(54.5959,-5.9279),stamp(x["utc_start_date"],timezone.utc),stamp(x["utc_end_date"],timezone.utc),x["url"])

def skiddle():
    s=catalog.shell("https://www.skiddle.com/whats-on/events/Belfast/")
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
    for show in fetch(f"{base}?instanceStart_from={start}&instanceStart_to={stop}"):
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
sources['Island Arts']=lambda:theatre('laganvalleyisland','Island Arts Centre',(54.5114,-6.0381),'https://islandartscentre.com/whats-on')
links=dict(Cabaret='https://cabaretbelfast.com/events/list/',Skiddle='https://www.skiddle.com/whats-on/events/Belfast/',SHINE='https://www.shine.net/',GOH='https://www.goh.co.uk/',Lyric='https://lyrictheatre.co.uk/',MAC='https://themaclive.com/')
links['Island Arts']='https://islandartscentre.com/whats-on'
for k,(url,fn) in catalog.register(fetch,event,stamp).items():
    sources[k]=fn
    links[k]=url
file=Path("events.json")
old=json.loads(file.read_text(encoding="utf8")) if file.exists() else {}
epoch=int(now.timestamp())
def relevant(x):
    if x.get('group')=='services':return True
    if 'end' in x:return epoch-1200<x['end']<epoch+45*86400
    if x['timed']:return epoch-(1200 if x['group']=='transport' else 3600)<x['start']<epoch+365*86400
    return datetime.fromtimestamp(x['until'],uk).date()>=now.date()
def lifetime(key,group):
    if group=='agenda' and key.startswith('Ticketmaster · '):return 7*86400
    return 10800 if group=='transport' else 86400

def collect(key):
    if catalog.os.getenv('BOARD_ONLY')=='true' and key not in ['BHD','BFS','Belfast City Airport','Stena Line','Citylink 923','Hannon','Dublin Express','NI Direct · A&E','HSCNI · pacjenci A&E'] and not key.startswith(('Translink','TrafficWatch','Aircoach')):
        previous=next((x for x in old.get('providers',[]) if x['name']==key),None)
        if previous:
            return [x for group in ['events','agenda','transport','services'] for x in old.get(group,[]) if x['source']==key and relevant(x) and epoch-x['checked']<lifetime(key,group)],previous['status']
    rows=[]
    status='ok'
    try:
        for x in sources[key]():
            if x and relevant(x):rows.append(dict(x,source=key,checked=epoch))
        if not rows:status='empty'
    except Exception as e:
        status='key' if str(e)=='API key' else 'error'
        print(key,type(e).__name__,str(e)[:110] if key!='Ticketmaster' else status,flush=True)
    if status!='ok':
        for group in ['events','agenda','transport','services']:
            for x in old.get(group,[]):
                if x['source']==key and relevant(x) and epoch-x['checked']<lifetime(key,group):
                    rows.append(x)
                    if status in ('empty','error'):status='cached'
    print(key,status,len(rows),flush=True)
    return rows,status
with ThreadPoolExecutor(5) as pool:
    results=list(pool.map(collect,sources))
boredRows=results[list(sources).index('Bored in Belfast')][0]
sources['Glistrr']=lambda:catalog.glistrr(boredRows)
links['Glistrr']='https://www.glistrr.com/events'
results.append(collect('Glistrr'))
report=[]
out={'events':{},'agenda':{},'transport':{},'services':{}}
for key,(rows,status) in zip(sources,results):
    report.append(dict(name=key,url=links[key],status=status,count=len(rows)))
    for x in rows:
        group=x.get('group','events')
        identity=(re.sub(r'\W','',x['title'].lower()),x['start'],x['venue'].lower())
        if key.startswith('Translink'):
            identity=(x['kind'],x['start'],x['venue'].split(' · ')[0],x['title'].split(' · ')[-1])
        if x['venue'].lower().replace('’',"'").startswith("queen's film theatre"):
            identity=('QFT',x['start'],re.sub(r'[^a-z0-9]','',x['title'].lower())[:9])
        oldrow=out[group].get(identity)
        if not oldrow or key=="QFT" or (oldrow.get('estimate') and not x.get('estimate')):out[group][identity]=x
if not out['events']:raise SystemExit("No usable events")
# Prefer the airport timetable for each day it covers. Avionio is the fallback.
official={datetime.fromtimestamp(x['start'],uk).date() for x in out['transport'].values() if x['source']=='Belfast City Airport' and epoch-x['checked']<3600}
out['transport']={k:x for k,x in out['transport'].items() if x['source']!='BHD' or datetime.fromtimestamp(x['start'],uk).date() not in official}
confirmed={x['url'] for x in out['events'].values() if x['source']=='Glistrr'}
out['agenda']={k:x for k,x in out['agenda'].items() if x['url'] not in confirmed}
# Prefer the record with an end time. Preserve separate sessions on the same day.
def show_key(x):
    title=re.sub(r'\bv(?:s)?\b','vs',x['title'].casefold())
    title=re.sub(r'[^a-z0-9]','',title)
    return x['venue'].casefold(),datetime.fromtimestamp(x['start'],uk).date(),title
def same_show(x,y):
    if x['timed'] and x['start']!=y['start']:return False
    venue,date,title=show_key(x)
    other,day,artist=show_key(y)
    return (venue,date)==(other,day) and (title==artist or (min(len(title),len(artist))>=9 and (title.startswith(artist) or artist.startswith(title))))
tm=[x for x in out['agenda'].values() if x['source'].startswith('Ticketmaster · ')]
for k,x in list(out['agenda'].items()):
    if x['source'].startswith('Ticketmaster · '):
        if any(same_show(x,y) for y in out['events'].values()):del out['agenda'][k]
    elif not x['timed'] and any(y['timed'] and same_show(x,y) for y in tm):
        del out['agenda'][k]
payload={k:sorted(v.values(),key=lambda x:x.get('end',x['start'])) for k,v in out.items()}
for title,url in {
    'NIFL Premiership':'https://www.nifootballleague.com/premiership/2026-2027/fixtures/',
    'NIFL Championship':'https://www.nifootballleague.com/championship/2026-2027/fixtures/',
    'Glentoran':'https://www.glentoran.com/', 'Cliftonville':'https://www.cliftonvillefc.net/',
    'Linfield':'https://linfieldfc.com/fixtures','Glistrr':'https://www.glistrr.com/events',
    'Ulster University':'https://www.ulster.ac.uk/student/events/belfast','QUB Graduation':'https://www.qub.ac.uk/Graduation/graduation-schedule/',
    'Custom House Square':'https://www.customhousesquare.com/information.php','Resident Advisor':'https://ra.co/events/uk/belfast',
    'Belfast Harbour':'https://www.belfast-harbour.co.uk/port/cruise-schedule/',
    'Cruise Belfast':'https://www.cruise-belfast.co.uk/schedule/',
    'Belfast City Airport':'https://www.belfastcityairport.com/flight-info/arrivals',
    'Belfast International':'https://www.belfastairport.com/flights/arrivals',
    'QFT':'https://queensfilmtheatre.com/Whats-On/at-a-glance',
    'Visit Belfast Business':'https://www.visitbelfastbusiness.events/',
    'Comic Con NI':'https://www.comicconnorthernireland.co.uk/getting-here',
    'Fuel Finder':'https://www.fuel-finder.service.gov.uk/',
    'Maxol Auto24':'https://www.maxol.ie/open-24-7-store',
    'Nicholl Auto 365':'https://www.nicholloils.com/general-content-example/nicholl-auto-365-locations'
}.items():
    if title not in sources:report.append(dict(name=title,url=url,count=0,status='link'))
payload.update(providers=report,failed=[r['name'] for r in report if r['status'] in ('error','cached')],generated=epoch)
file.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf8')
