"""Additional Belfast calendar, transport and service feeds. All clock times are UK local."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from urllib.parse import urljoin, urlparse,parse_qs
from pathlib import Path
import json,re,subprocess,os,html
from bs4 import BeautifulSoup
from dateutil.parser import parse
import xml.etree.ElementTree as ET

UK=ZoneInfo('Europe/London')
now=datetime.now(UK)
today=now.date()
root=Path(__file__).parent
def shell(url,body=None):
    p=subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',str(root/'request.ps1')],
        input=json.dumps(dict(url=url,body=body)),capture_output=True,encoding='utf8',timeout=32)
    if p.returncode: raise ValueError('HTTP '+p.stderr[:8])
    return p.stdout.lstrip('\ufeff')

def text(n):
    return ' '.join(n.get_text(' ',strip=True).split()) if n else ''
def doc(url):
    return BeautifulSoup(get(url,True),'html.parser')
def psdoc(url):
    return BeautifulSoup(shell(url),'html.parser')
def ts(s):
    d=parse(str(s),default=datetime(today.year,1,1))
    if not re.search(r'\b20\d\d\b',str(s)) and re.search(r'[A-Za-z]{3}',str(s)) and d.date()<today-timedelta(days=120):
        d=d.replace(year=d.year+1)
    return int((d if d.tzinfo else d.replace(tzinfo=UK)).timestamp())
def row(title,venue,t,url,kind='Wydarzenie',timed=True,until=None,group='agenda'):
    if not title or not venue or not url.startswith('https://'):return
    return dict(title=html.unescape(title).strip()[:130],venue=venue.strip()[:105],start=int(t),url=url,
                kind=kind,timed=timed,until=int(until or t),group=group)
def board(name,place,t,url,kind):
    return row(name,place,t,url,kind,group='transport')
def ld(d):
    for script in d.select('script[type="application/ld+json"]'):
        try:a=json.loads(script.text)
        except ValueError:continue
        yield from (a if isinstance(a,list) else [a])

def timed(name,place,pos,t,end,url,kind,estimate=True):
    x=event(name,place,pos,t,end,url,estimate)
    if x:x['kind']=kind
    return x

def theatre_times(url,place,pos):
    block=None
    for p in doc(url).select('.content-block p'):
        s=text(p)
        if '|' in s:
            block=None
            fields=s.split('|')
            if len(fields)==3 and re.fullmatch(r'\d{1,2} [A-Za-z]+ 20\d\d',fields[1].strip()):
                block=fields
                begin=None
        elif block:
            for h,m,ap,what in re.findall(r'(\d{1,2})[.:]?(\d\d)\s*(pm|am)?\s*(?:show )?(start|finish)',s.lower()):
                t=ts(f'{block[1]} {h}:{m}{ap}')
                if what=='start':begin=t
                elif begin:
                    yield timed(block[0].strip(),place,pos,begin,t if t>begin else t+86400,url,'Koncert')
                    block=None
                    break

def lavery(url):
    for x in ld(doc(url)):
        if x.get('@type')=='Event' and x.get('endDate') and 'cancel' not in str(x.get('eventStatus')).lower():
            yield timed(x['name'],"Lavery’s",(54.5895,-5.9346),ts(x['startDate']),ts(x['endDate']),x['url'],'Klub',False)

def giants(url):
    for month in doc(url).select('.matchMonth'):
        year=text(month.h3)[-4:]
        for game in month.select('.matchMonth__game'):
            if not re.search('O2 Belfast|SSE Arena',text(game.p),re.I):continue
            if re.search('postponed|cancelled',text(game),re.I):continue
            m=re.search(r'(\d+)(?:st|nd|rd|th) (\w+), (\d+:\d\d[ap]m)',text(game.strong),re.I)
            if m:
                t=ts(f'{m[1]} {m[2]} {year} {m[3]}')
                yield timed(' '.join(map(text,game.select('h4'))),'The O2 Belfast',(54.6036,-5.9142),t,t+9000,url,'Hokej')

def rugby(url):
    games=psdoc(url).select('.m-fixture.home')
    if not games:games=doc(url).select('.m-fixture.home')
    for a in games:
        s=text(a)
        m=re.search(r'(.+?) (\d\d/\d\d/\d{4}) (?:Affidea Stadium|Kingspan Stadium).*?(\d\d:\d\d)',s)
        if m and not re.search('cancel|postpon|TBC',s,re.I):
            t=int(datetime.strptime(m[2]+m[3],'%d/%m/%Y%H:%M').replace(tzinfo=UK).timestamp())
            yield timed(m[1].replace('Rugbyvs','Rugby vs '),'Affidea Stadium',(54.5765,-5.9047),t,t+7200,url,'Rugby')

stadiums={'Seaview':(54.6245,-5.9222),'Windsor Park':(54.5825,-5.9552),'Solitude':(54.619,-5.947),'The Oval':(54.603,-5.89),'BetMcLean Oval':(54.603,-5.89)}
def crues(url):
    s=text(psdoc(url)).split('Upcoming Results')[-1]
    for m in re.finditer(r'\| (\d+ [A-Za-z]+ \d\d) Crusaders (\d+:\d\d[AP]M) VS Seaview (.+?)(?= Boylesports| Clearer Water| Sports Direct| \d+ | Playr| Previous)',s):
        if len(m[3])>55:continue
        t=ts(m[1][:-2]+'20'+m[1][-2:]+' '+m[2])
        yield timed('Crusaders vs '+m[3],'Seaview',stadiums['Seaview'],t,t+6900,url,'Piłka nożna')

def cinema(url):
    for x in ld(doc(url)):
        for a in x.get('event',[]):
            if a.get('@type')=='ScreeningEvent' and 'Cancelled' not in a.get('eventStatus',''):
                yield row(a['name'],a['location']['name'],ts(a['startDate']),url,'Kino')

def arena(url):
    for i in range(1,9):
        data=get('https://theo2belfast.com/events.json?page='+str(i))
        for a in data['data']:
            if a['eventType']=='belfastGiants':continue
            genre='Koncert' if any(g['slug']=='music' for g in a['genre']) else 'Arena'
            yield row(a['title'],'The O2 Belfast',ts(a['eventStartDate']['date']),a['url'],genre,False,ts(a['eventEndDate']['date']))
        if i>=data['meta']['pagination']['total_pages']:break

def bored(url):
    for day in range(4):
        date=today+timedelta(days=day)
        for a in doc(url+'day/'+date.isoformat()).select('article.card'):
            name=text(a.select_one('h3 a'))
            v=text(a.select_one('.meta a[href^="/venue/"]')) or text(a.select_one('.meta')).split(' · ')[0]
            clock=text(a.select_one('.when span'))
            if not name or not re.fullmatch(r'\d\d:\d\d',clock) or not v:continue
            if v in ['Lyric Theatre','Cabaret Supper Club','Grand Opera House','The MAC'] or a.get('data-kind')=='film':continue
            link=urljoin(url,a.select_one('h3 a')['href'])
            for b in a.select('a[href*="glistrr"]'):
                dest=parse_qs(urlparse(b['href']).query).get('u',[''])[0]
                if dest.startswith('https://www.glistrr.com/events/'):link=dest
            genre='Koncert' if 'Music' in text(a.select_one('.meta')) else 'Wydarzenie'
            yield row(name,v,ts(f'{date} {clock}'),link,genre)

def blackbox(url):
    for a in doc(url).select('article.card-event'):
        m=re.search(r'(\d+ [A-Za-z]+, 20\d\d)\s*@\s*(\d+:\d+[ap]m)',text(a),re.I)
        if m:yield row(text(a.select_one('.h4')),'Black Box',ts(' '.join(m.groups())),a.a['href'],'Klub')

def crescent(url):
    for a in doc(url).select('article'):
        m=re.search(r'(\d+ [A-Za-z]+ 20\d\d) (\d\d\.\d\d) - (\d\d\.\d\d)',text(a))
        if m and 'Venue: Crescent Arts Centre' in text(a):
            t,e=[ts(m[1]+' '+s.replace('.',':')) for s in [m[2],m[3]]]
            yield timed(text(a.select_one('h2,h3,h4')),'Crescent Arts Centre',(54.5882,-5.9351),t,e,url,'Kultura',False)

def mandela(url):
    names=[text(h) for h in doc(url).select('h2')]
    for i,s in enumerate(names[:-1]):
        if re.fullmatch(r'\w+, \d+ \w+ 20\d\d',s):
            yield row(names[i+1],'Mandela Hall',ts(s),url,'Scena',False)

def uni(url):
    for a in psdoc(url).select('a.event'):
        m=re.search(r'(\d\d:\d\d) - (\d\d:\d\d)',text(a))
        if m and a.h6:
            date=text(a.select_one('.event-date'))
            if re.fullmatch(r'\d+ \w+',date):
                yield row(text(a.h6),"Queen’s University",ts(date+' '+m[1]),urljoin(url,a['href']),'Uczelnia')
def uusu(url):
    for d in doc(url).select('.eventlist_day'):
        day=re.sub(r'(?<=\d)(st|nd|rd|th)','',text(d.h4))
        for a in d.select('.event_item'):
            title=a.select_one('.msl_event_name')
            start=text(a.select_one('.msl_event_time')).split(' - ')[0]
            if title and re.fullmatch(r'\d+(?::\d\d)?[ap]m',start):
                yield row(text(title),text(a.select_one('.msl_event_location')) or 'UUSU Belfast',ts(day+' '+start),urljoin(url,title['href']),'Uczelnia')

def icc(url):
    for a in doc(url).select('.event-row'):
        m=re.search(r'Date (\d+)(?: - (\d+))? (\w+) (\d\d)\b',text(a))
        if m:
            s=f' {m[3]} 20{m[4]}'
            yield row(text(a.select_one('.event-row__title span')),'ICC Belfast',ts(m[1]+s),url,'Konferencja',False,ts((m[2] or m[1])+s))
def dates(url):
    d=doc(url)
    if 'titanic' in url:
        for a in d.select('.c-signpost-item-link'):
            m=re.search(r'(\d+ \w+ 20\d\d) - (\d+ \w+ 20\d\d)',text(a.parent.parent))
            if m and text(a)=='Event':yield row(a.img['alt'],'Titanic Belfast',ts(m[1]),urljoin(url,a['href']),'Wystawa',False,ts(m[2]))
    elif 'eikon' in url:
        for p in d.select('.eventDates'):
            days=text(p).split(' » ')
            yield row(text(p.parent.h2),'Eikon Exhibition Centre',ts(days[0]),url,'Targi',False,ts(days[-1]))
    elif 'downroyal' in url:
        for m in re.finditer(r'(\d+ \w+, 20\d\d) (.{2,100}?) (?:Gates Open:|Buy Tickets)',text(d)):
            yield row(m[2],'Down Royal',ts(m[1]),url,'Wyścigi',False)
    elif 'marathon' in url:
        m=re.search(r'(\d+ [A-Za-z]+ 20\d\d) »',text(d))
        if m:
            half='half' in url
            yield row('Belfast City Half Marathon' if half else 'Belfast City Marathon','Ormeau Embankment' if half else 'Ormeau Park',ts(m[1]),url,'Sport',False)
    elif 'athleticsni' in url:
        for a in d.select('a'):
            m=re.match(r'(\d+ [A-Za-z]+ 20\d\d) (.*Belfast.*)',text(a),re.I)
            if m:yield row(m[2],'Belfast',ts(m[1]),urljoin(url,a['href']),'Sport',False)
    else:
        for a in d.select('.content'):
            m=re.search(r'(\d+ [A-Za-z]+ 20\d\d)(?: to \w+ (\d+ [A-Za-z]+ 20\d\d))?',text(a))
            if m and a.h2:yield row(text(a.h2),'Belfast',ts(m[1]),urljoin(url,a.h2.a['href']),'Miasto',False,ts(m[2] or m[1]))

def flights(url):
    code=url.split('/')[-2]
    found=set()
    for tr in doc(url).select('tr.tt-row'):
        cells=list(map(text,tr.select('td')))
        a=tr.select_one('.flight-ts[data-ts]')
        if len(cells)<7 or not a:continue
        # The anchor timestamp refers to departure. Read the displayed arrival column.
        if not re.fullmatch(r'\d{2}:\d{2}',cells[0]) or not re.fullmatch(r'\d{1,2} [A-Za-z]+',cells[1]):continue
        t=ts(cells[1]+' '+cells[0])
        if abs(t-now.timestamp())>48*3600:continue
        key=t,cells[2]
        if key in found:continue
        found.add(key)
        status=cells[-1]
        if re.search('cancel|divert',status,re.I):continue
        yield board(cells[3]+' · '+cells[4],code+' · '+status,t,url,'Lot')

def ferry(url):
    for day in doc(url).select('[id^=DayInfo-]'):
        date=datetime.strptime(day['id'][-8:],'%Y%m%d').date()
        for name,depart,arrive,status in re.findall(r'Vessel: (.*?) Departure: (\d+:\d+) Arrival: (\d+:\d+) Status: (.*?)(?= Vessel:|$)',text(day)):
            if 'cancel' in status.lower():continue
            target=date+timedelta(days=int(arrive<depart))
            yield board(name+' · Cairnryan','Belfast · '+status,ts(f'{target} {arrive}'),url,'Prom')
def translink(url,origin,label,rail):
    payload=dict(OriginId=origin,DestinationId='10000055',
        DepartureOrArrivalDate=(now+timedelta(minutes=65)).strftime('%Y-%m-%dT%H:%M:%S'),
        isSearchByDepartureDate=False,FindBusDepartures=not rail,FindTrainDepartures=rail)
    data=json.loads(shell('https://www.translink.co.uk/JourneyPlannerApi/GetJourneyResults',payload))
    for trip in data['Result']['TripResults']:
        for leg in trip['Legs']:
            dest=leg.get('ArrivalLocation') or {}
            info=leg.get('TripTransportInformation') or {}
            if 'grand central' not in dest.get('Name','').lower() or not info or any(leg.get(k) is True for k in ('Cancelled','IsCancelled','IsServiceCancelled')):continue
            t=leg.get('PlannedArrivalDateOriginal')
            if not t:continue
            typ='Pociąg' if leg.get('TransportMode') in ['Train','Rail'] else 'Autobus'
            if info.get('IsBusSubstitution'):typ='Zastępczy'
            line=info.get('Name') or info.get('Number') or ''
            if not rail and not re.search(r'\b(212|X1|X2|X2A)\b',line,re.I):continue
            name=(info.get('Route') or label)+' · '+line
            place=dest.get('PlatformName') or 'Grand Central'
            actual=leg.get('ActualArrivalDateOriginal')
            if actual and actual!=t:place+=' · prognoza '+actual[11:16]
            yield board(name,place,ts(t),url,typ)

def coaches(url,service):
    base='https://bustimes.org/api/trips/'
    data=get(f'{base}?service={service}&date={today}&format=json')
    for x in data['results']:
        if not re.search('grand central|belfast',x['headsign'] or '',re.I):continue
        if 'Grand Central' in x['headsign']:
            day=today+timedelta(days=int(' ' in x['end']))
            t=ts(f"{day} {x['end'].split()[-1]}")
        else:
            stops=get(base+str(x['id'])+'/?format=json')['times']
            dest=next((a for a in stops if a['stop']['atco_code']=='700000017120'),None)
            if not dest:continue
            t=ts(f"{today} {dest['aimed_arrival_time'] or dest['aimed_departure_time']}")
        yield board(x['operator']['name']+' '+x['service']['line_name'],'Grand Central'+(' · czas postoju' if service==87068 and 'Grand Central' not in x['headsign'] else ''),t,'https://bustimes.org/services/'+x['service']['slug'],'Autobus')

def aircoach(url,direction):
    for trip in get('https://www.aircoach.ie/api/track-my-coach-service-timetables?operator=ACAH&service=705X&direction='+direction):
        for a in trip['stops']:
            if a['atcocode']=='700000017125':
                arr=a['aimed']['arrival']
                if arr['time']:yield board('705X · '+trip['stops'][0]['name'],'Grand Central',ts(arr['date']+' '+arr['time']),url,'Autobus')
def cruise(url,offset):
    month=(today.month-1+offset)%12+1
    year=today.year+(today.month-1+offset)//12
    for tr in psdoc(url+f'?month={year}-{month:02}').select('tr'):
        fields=list(map(text,tr.select('td')))
        if len(fields)!=4 or not re.search('20[0-9]{2}',fields[0]):continue
        clock=fields[2] if re.fullmatch(r'\d+:\d+',fields[2]) else ''
        day=ts(fields[0]+' '+clock)
        if datetime.fromtimestamp(day,UK).month==month:
            yield row(fields[1],'Belfast Harbour',day,url,'Statek',bool(clock),group='transport')
def traffic(url):
    for item in ET.fromstring(get(url,True)).findall('.//item'):
        yield row(item.findtext('title'),'TrafficWatch NI',now.timestamp(),url,'Drogi',False,group='transport')
def parade(url):
    # Only aggregate the public feed. Do not republish participants or route details.
    days={}
    for item in ET.fromstring(shell(url)).findall('.//item'):
        if 'belfast' not in item.findtext('description','').split('<')[0].lower():continue
        d=datetime.strptime(item.findtext('paradedate')[:10],'%d/%m/%Y').date()
        days[d]=days.get(d,0)+1
    for d,count in days.items():
        yield row(f'Zgłoszone parady: {count}','Belfast',ts(d),url,'Parady',False)
def ticketmaster(url):
    key=os.getenv('TICKETMASTER_KEY')
    if not key:raise ValueError('API key')
    for x in get('https://app.ticketmaster.com/discovery/v2/events.json?city=Belfast&countryCode=GB&size=150&apikey='+key).get('_embedded',{}).get('events',[]):
        if x['dates']['status']['code'] in ['cancelled','postponed']:continue
        t=x['dates']['start']
        yield row(x['name'],x['_embedded']['venues'][0]['name'],ts(t.get('dateTime') or t['localDate']),x['url'],'Scena','dateTime' in t)

def register(fetch,make,convert):
    global get,event,stamp
    get,event,stamp=fetch,make,convert
    sources={}
    def add(name,fn,url,*args):
        sources[name]=(url,lambda:fn(url,*args))
    add('Waterfront',theatre_times,'https://www.waterfront.co.uk/visit/upcoming-show-times/','Waterfront Hall',(54.5971,-5.9211))
    add('Ulster Hall',theatre_times,'https://www.ulsterhall.co.uk/visit/upcoming-show-times/','Ulster Hall',(54.5949,-5.9312))
    add('Lavery’s',lavery,'https://laverys.com/events/')
    add('Belfast Giants',giants,'https://www.belfastgiants.com/game-centre')
    add('Ulster Rugby',rugby,'https://ulster.rugby/fixture/list/2')
    add('Crusaders',crues,'https://www.crusadersfootballclub.com/fixtures/first-team')
    add('The O2 Belfast',arena,'https://theo2belfast.com/events/')
    add('Bored in Belfast',bored,'https://boredinbelfast.com/')
    add('Black Box',blackbox,'https://www.blackboxbelfast.com/event/')
    add('Crescent',crescent,'https://crescentarts.org/events')
    add('Mandela Hall',mandela,'https://www.mandelahall.com/')
    add('QUB',uni,'https://www.qub.ac.uk/events/')
    add('UUSU',uusu,'https://www.uusu.org/ents/eventlist/belfast/')
    add('ICC Belfast',icc,'https://iccbelfast.com/whats-on')
    if os.getenv('TICKETMASTER_KEY'):
        add('Ticketmaster Discovery',ticketmaster,'https://www.ticketmaster.co.uk/')
    for code,venue in TM_VENUES.items():
        add('Ticketmaster · '+venue,public_tickets,'https://www.ticketmaster.co.uk/venue/'+code,venue)
    for name,u in {'Titanic Belfast':'www.titanicbelfast.com/visitor-information/offers-events','Down Royal':'downroyal.com/fixtures/','Eikon':'eikonexhibitioncentre.co.uk/events','City Council':'www.belfastcity.gov.uk/events','Marathon':'belfastcitymarathon.com/events/2027-phoenix-energy-belfast-city-marathon','Half Marathon':'belfastcitymarathon.com/events/2027-phoenix-energy-belfast-city-half-marathon','Athletics NI':'athleticsni.org/Fixtures'}.items():
        add(name,dates,'https://'+u)
    for slug in ['omniplex-lisburn','omniplex-belfast','omniplex-dundonald','the-avenue-cinema-belfast','odeon-belfast','movie-house-cityside-yorkgate','odyssey-belfast','queen-s-film-theatre-belfast']:
        add(slug.replace('-',' ').title(),cinema,'https://www.movienco.co.uk/listings/'+slug+'/')
    for code in ['BHD','BFS']:add(code,flights,'https://www.avionio.com/en/airport/'+code+'/arrivals')
    add('Stena Line',ferry,'https://stenalineferrycheck.azurewebsites.net/RouteInfo/details?id=2')
    for origin,label in [('10000571','Derry 212'),('10006813','Busáras'),('10006812','Dublin T1'),('10012519','Dublin T2'),('10000005','Bangor'),('10000045','Portadown'),('10000037','Derry'),('10000093','Enterprise'),('10000011','Lanyon Place')]:
        add('Translink '+label,translink,'https://www.translink.co.uk/',origin,label,origin.startswith('100000'))
    for service,name in [(72276,'Dublin Express'),(87068,'Hannon'),(86127,'Citylink 923')]:
        add(name,coaches,'https://bustimes.org/services/'+str(service),service)
    for direction in ['inbound','outbound']:add('Aircoach '+direction,aircoach,'https://www.aircoach.ie/',direction)
    for offset in range(6):
        add('CruiseMapper +'+str(offset),cruise,'https://www.cruisemapper.com/ports/belfast-port-114',offset)
    add('Parades Commission',parade,'https://www.paradescommission.org/Home.aspx?rss=UpcomingParades')
    for kind in ['roadworks','incidents','events']:
        add('TrafficWatch '+kind,traffic,'https://rss.trafficwatchni.com/trafficwatchni_'+kind+'_belfast_rss.xml')
    add('Visit Belfast · ostatnie wpisy',visit,'https://visitbelfast.com/whats-on/all-events/')
    add('Belfast Empire',empire,'https://www.thebelfastempire.com/')
    add('Shine Tickets',night,'https://shine.tickets/events/list?genre=Shine')
    add('Irish FA',irishfa,'https://www.irishfa.com/ifa-international/fixtures-and-results')
    add('Lisburn Half Marathon',lisburn,'https://www.theleisureplex.com/lisburn-half-marathon/')
    add('The National',pub,'https://thenationalbelfast.com/whats-on/')
    add('Dirty Onion',pub,'https://thedirtyonion.com/whats-on')
    add('NI Direct · buspasy',lanes,'https://www.nidirect.gov.uk/articles/bus-lanes-and-bus-priority-measures-locations')
    add('NI Direct · A&E',hospital,'https://www.nidirect.gov.uk/articles/emergency-department-waiting-times')
    add('HSCNI · pacjenci A&E',hospital_pressure,'https://online.hscni.net/our-work/service-pressures/')
    add('LowFuel',fuel,'https://lowfuel.co.uk/fuel/belfast')
    add('Titanic Quarter',titanic_news,'https://titanicquarter.com/category/events/feed/')
    add('Tourism NI',advisory,'https://www.tourismni.com/business-guidance/events-webinars/')
    add('Glentoran',glens,'https://www.glentoran.com/matches/fixtures/')
    add('BBC · Linfield i Cliftonville',premiership,'https://www.bbc.com/sport/football/irish-premiership/scores-fixtures')
    add('Irish FA · EURO 2028',windsor,'https://www.irishfa.com/news/2026/december/fixtures-revealed-for-northern-ireland-uefa-euro-2028-qualifiers')
    add('Maxol Auto24',station,'https://www.maxol.ie/open-24-7-store')
    add('Nicholl Auto 365',station,'https://www.nicholloils.com/general-content-example/nicholl-auto-365-locations')
    add('Belfast City Airport',airport,'https://www.belfastcityairport.com/flight-info/arrivals')
    add('QFT',qft,'https://queensfilmtheatre.com/Whats-On/at-a-glance')
    for key,uri in {
        'Custom House Square':'www.customhousesquare.com/',
        'Comic Con NI':'www.comicconnorthernireland.co.uk/',
        'ATMS':'atmsbelfast.com/',
        'QUB Graduation':'www.qub.ac.uk/Graduation/BeforeGraduation/graduation-dates/',
        'Visit Belfast Business':'www.visitbelfastbusiness.events/',
        'Cruise Belfast':'www.cruise-belfast.co.uk/schedule/',
        'Belfast Harbour':'www.belfast-harbour.co.uk/port/cruise-schedule/'
    }.items():add(key,specials,'https://'+uri)
    return sources

def visit(url):
    xml=shell('https://visitbelfast.com/sitemap.xml')
    pairs=re.findall(r'<loc>(https://visitbelfast.com/event/[^<]+)</loc><lastmod>([^<]+)',xml)
    for link,_ in sorted(pairs,key=lambda pair:pair[1],reverse=True)[:12]:
        try: detail=psdoc(link)
        except ValueError as err:
            if '404' in str(err):continue
            raise
        for obj in ld(detail):
            for x in obj.get('@graph',[]):
                if 'startDate' not in x or 'cancel' in x.get('eventStatus','').lower():continue
                place=x.get('location',{}).get('name') or 'Belfast'
                yield row(x['name'],place,ts(x['startDate']),link,'Miasto','T' in x['startDate'],ts(x.get('endDate') or x['startDate']))

def empire(url):
    for n in doc(url).select('.esg-entry-cover'):
        m=re.search(r'(\d{1,2} [A-Z][a-z]{2})$',text(n))
        if m and n.a:yield row(text(n).split(' Tickets')[0],'Belfast Empire',ts(m[1]),urljoin(url,n.a['href']),'Scena',False)

def night(url):
    for n in doc(url).select('a.event-card'):
        place,sep,date=text(n.select_one('.evt-venue')).rpartition(' / ')
        if not sep or not re.fullmatch(r'\d+ \w+ 20\d\d',date):continue
        if not any(k in place.lower() for k in ['belfast','limelight','telegraph building','mandela hall','ulster hall','waterfront','custom house square']):continue
        yield row(text(n.h4),place,ts(date),urljoin(url,n.get('href') or url),'Klub',False)

def lisburn(url):
    s=text(psdoc(url))
    m=re.search(r'(20\d\d) .*?Half Marathon.{0,150}?Returning on \w+ (\d+ \w+),',s)
    if m:yield row('Lisburn Half Marathon','Lisburn',ts(m[2]+' '+m[1]),url,'Sport',False)
def irishfa(url):
    for n in doc(url).select('.fixture-row'):
        s=text(n)
        m=re.search(r'(\d+ \w+ 20\d\d), (\d\d:\d\d).*Windsor Park',s)
        if m and '00:00'!=m[2]:
            t=ts(m[1]+' '+m[2])
            yield timed(s[:m.start()].strip(),'Windsor Park',stadiums['Windsor Park'],t,t+6900,url,'Piłka nożna')

def service(name,info,url,kind):
    return row(name,info,now.timestamp(),url,kind,False,group='services')
def fuel(url):
    for n in doc(url).select('li.station'):
        prices=[]
        for selector,label in [('.tile-unleaded','E10'),('.tile-diesel','Diesel')]:
            m=re.search(r'(\d{3}) (\d) (.*)',text(n.select_one(selector)))
            if m:prices.append(f'{label} {m[1]}.{m[2]}p ({m[3]})')
        if prices:
            flag=' · Pay at pump wg LowFuel' if 'pay at pump' in text(n).lower() else ''
            item=service(text(n.select_one('.station-id')),' · '.join(prices)+flag,url,'Paliwo')
            from urllib.parse import urlparse, parse_qs
            for link in n.select('a[href]'):
                try:
                    destination=parse_qs(urlparse(link['href']).query).get('destination',[''])[0]
                    lat,lon=map(float,destination.split(','))
                    if 54.2<lat<55.0 and -6.6<lon<-5.2:
                        item.update(lat=lat,lon=lon)
                        break
                except (ValueError,TypeError):
                    continue
            yield item
def lanes(url):
    for n in doc(url).select('table')[0].select('tr'):
        a=list(map(text,n.select('td,th')))
        if len(a)==2 and a[1]!='Direction':yield service(*a,url,'Buspasy')
HOSPITALS=[
    ('Mater Hospital',54.609,-5.939,('mater',)),
    ('Royal Victoria Hospital',54.589,-5.953,('royal victoria','rvh')),
    ('Ulster Hospital',54.597,-5.813,('ulster',)),
    ('Craigavon Area Hospital',54.437,-6.394,('craigavon','cah')),
    ('Antrim Area Hospital',54.729,-6.218,('antrim','aah')),
    ('Causeway Hospital',55.131,-6.650,('causeway',)),
    ('Altnagelvin Hospital',54.985,-7.295,('altnagelvin','alt')),
    ('South West Acute Hospital',54.371,-7.631,('south west acute','swah')),
    ('Daisy Hill Hospital',54.181,-6.345,('daisy hill','dhh')),
    ('South Tyrone Hospital',54.503,-6.766,('south tyrone',)),
    ('Lagan Valley Hospital',54.509,-6.047,('lagan valley',)),
    ('Downe Hospital',54.316,-5.703,('downe',)),
    ('Royal Children’s Hospital',54.589,-5.953,('royal children','rbhsc')),
]
def hospital_match(name):
    name=name.lower().strip()
    for h in HOSPITALS:
        if any(name==alias or (len(alias)>4 and name.startswith(alias)) for alias in h[3]):return h
def hospital_pressure(url):
    page=doc(url)
    for table in page.select('table'):
        if 'Total Waiting in Emergency Department' not in text(table):continue
        date=''
        for p in table.find_all_previous(['p','h4'],limit=15):
            if 'Date:' in text(p):
                date=text(p).split('Date:',1)[1].strip()
                break
        for tr in table.select('tr'):
            cells=[text(td) for td in tr.select('td')]
            if len(cells)<6:continue
            h=hospital_match(cells[1])
            if h and cells[3].isdigit():
                yield service(h[0],cells[3]+' · '+(date or 'data nieznana')+' · 12:00',url,'Obciążenie A&E')
def hospital(url):
    for n in doc(url).select('tr'):
        cells=[text(td) for td in n.select('td')]
        if not cells:continue
        h=hospital_match(cells[0])
        m=re.search(r'(\d+ mins?)$',text(n))
        if h and m:
            x=service(h[0],'A&E · '+m[1]+' · odczyt z NI Direct',url,'Szpitale')
            x.update(lat=h[1],lon=h[2])
            yield x

def pub(url):
    if 'dirtyonion' in url:
        for item in doc(url).select('.weekly-item'):
            day=text(item.h3)
            target=today+timedelta(days=(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].index(day)-today.weekday())%7)
            for name,clock in re.findall(r'(.+?)\s*[–-]\s*(\d+:\d\d[ap]m)',text(item)[len(day):]):
                yield row(name.strip(),'Dirty Onion · plan tygodniowy',ts(f'{target} {clock}'),url,'Koncert')
        return
    if 'thenational' in url:
        page=doc(url)
        for p in page.select('p'):
            m=re.search(r'NYE.*?([0-9]+pm) to ([0-9]+am)',text(p))
            year=re.search('party of (20[0-9]{2})',text(p.find_next('p')))
            if m and year:
                t=ts(year[1]+'-12-31 '+m[1])
                yield timed(text(p).split('|')[0],'The National',(54.601,-5.926),t,ts(str(int(year[1])+1)+'-01-01 '+m[2]),url,'Klub',False)
        return
    for a in ld(doc(url)):
        for x in a.get('@graph',[a]):
            if x.get('@type')=='Event' and x.get('startDate'):
                yield row(x['name'],x.get('location',{}).get('name','Belfast'),ts(x['startDate']),x.get('url',url),'Klub')
def titanic_news(url):
    for item in ET.fromstring(shell(url)).findall('.//item')[:6]:
        yield service(item.findtext('title'),'Titanic Quarter · '+item.findtext('pubDate','')[:16],item.findtext('link'),'Aktualności')
def advisory(url):
    for a in doc(url).select('a[href*="/events/"]'):
        if not 8<len(text(a))<125:continue
        if 'belfast' in text(a).lower():yield service(text(a),'Tourism NI',urljoin(url,a['href']),'Aktualności')

def glens(url):
    for n in psdoc(url).select('.match'):
        s=text(n)
        match=re.search(r'^(\w+ \d+ \w+) .*? Glentoran (\d+:\d+) (.*?) Venue: BetMclean Oval',s,re.I)
        if match and not re.search(r'postponed|cancelled',s,re.I):
            t=ts(match[1]+' '+match[2])
            yield timed('Glentoran vs '+match[3],'BetMcLean Oval',stadiums['BetMcLean Oval'],t,t+6900,url,'Piłka nożna')

def premiership(url):
    for offset in range(3):
        year=today.year+(today.month-1+offset)//12
        month=(today.month-1+offset)%12+1
        page=url+f'/{year}-{month:02}'
        for a in psdoc(page).select('li span'):
            match=re.fullmatch(r'(Linfield|Cliftonville) versus (.*?) kick off (\d+:\d+)',text(a))
            if not match:continue
            date=text(a.find_previous(['h2','h3','h4']))
            day=re.search(r'(\d+)(?:st|nd|rd|th) [A-Za-z]+',date)
            if not day:continue
            t=ts(f'{year}-{month:02}-{int(day[1]):02} {match[3]}')
            yield row(match[1]+' vs '+match[2],'Stadion do potwierdzenia',t,page,'Piłka nożna')

def windsor(url):
    s=text(psdoc(url))
    m=re.search(r'take on (.*?) at the Clearer Twist National Stadium at Windsor Park on \w+ (\d+ \w+) \((\d+\.\d+pm)',s)
    if m and len(m[1])<65:
        yield row('Northern Ireland vs '+m[1],'Windsor Park',ts(m[2]+' 2027 '+m[3].replace('.',':')),url,'Piłka nożna')

def station(url):
    d=psdoc(url)
    if 'maxol' in url:
        for n in d.select('.open-locations__card'):
            if 'Belfast' in text(n) and n.a:
                yield service(text(n.a),'Maxol · Auto24',urljoin(url,n.a['href']),'Paliwo')
    else:
        for p in d.select('p'):
            if re.search('Carryduff|Belfast[.,]|Lisburn[.,]',text(p),re.I) and 'Nicholl' in text(p):
                yield service(text(p),'Nicholl Auto 365',url,'Paliwo')

def glistrr(rows):
    seen=set()
    for x in rows:
        link=x['url']
        if not re.fullmatch(r'https://www\.glistrr\.com/events/e/[a-zA-Z0-9-]+',link) or link in seen:continue
        seen.add(link)
        if len(seen)>16:break
        try:page=psdoc(link)
        except (ValueError,subprocess.TimeoutExpired):continue
        for graph in ld(page):
            for item in graph.get('@graph',[graph]):
                if item.get('@type')!='Event' or not item.get('endDate') or re.search('cancel|postpon',item.get('eventStatus',''),re.I):continue
                loc=item['location']
                if isinstance(loc,list):loc=loc[0]
                geo=loc.get('geo') or {}
                if geo.get('latitude') and geo.get('longitude'):
                    yield timed(item['name'],loc['name'],(geo['latitude'],geo['longitude']),ts(item['startDate']),ts(item['endDate']),link,'Klub',False)

def qft(url):
    for day in psdoc(url).select('.dateRow'):
        for item in day.select('.row'):
            title=item.select_one('strong a')
            if not title:continue
            for time in item.select('.showTimesContainer a'):
                if re.fullmatch(r'\d\d:\d\d',text(time)):
                    yield row(text(title),"Queen's Film Theatre",ts(text(day.h3)+' '+text(time)),urljoin(url,title['href']),'Kino')

def specials(url):
    d=psdoc(url)
    s=text(d)
    if 'customhousesquare' in url:
        year=re.search(r'CHSq (20\d\d)',s)
        if year:
            for a in d.select('a.item'):
                date=re.match(r'\w+ (\d+ \w+)',text(a))
                if date and a.h2:yield row(text(a.h2),'Custom House Square',ts(date[1]+' '+year[1]),url,'Koncert',False)
    elif 'comiccon' in url:
        date=re.search(r'(\d+)(?:st|nd|rd|th) - (\d+)(?:st|nd|rd|th) (\w+), (20\d\d) Eikon',s)
        if date:
            tail=' '+date[3]+' '+date[4]
            yield row('Comic Con Northern Ireland','Eikon Centre',ts(date[1]+tail),url,'Targi',False,ts(date[2]+tail))
    elif 'atmsbelfast' in url:
        m=re.search(r'Belfast (\d+)\s*[–-]\s*(\d+) (\w+ 20\d\d)',s)
        if m:yield row('Advanced Technology and Manufacturing Summit','ICC Belfast',ts(m[1]+' '+m[3]),url,'Konferencja',False,ts(m[2]+' '+m[3]))
    elif 'qub.ac.uk' in url:
        for p in d.select('p'):
            m=re.search(r'\d{4}/\d+ \w+ (\d+) (\w+ )?[–-] \w+ (\d+) (\w+) (20\d\d)',text(p))
            if m:
                first=m[2] or m[4]+' '
                yield row("Queen’s University · Graduation","Queen’s University Belfast",ts(m[1]+' '+first+m[5]),url,'Uczelnia',False,ts(m[3]+' '+m[4]+' '+m[5]))
    elif 'visitbelfastbusiness' in url:
        for a in d.select('a[href*="/articles/post/"]'):
            if 12<len(text(a))<120:yield service(text(a),'Visit Belfast Business',urljoin(url,a['href']),'Aktualności')
    elif 'cruise-belfast' in url:
        m=re.search(r'The (20\d\d) Schedule will be live (\w+ 20\d\d)',s)
        if m:yield service('Cruise Belfast · '+m[1],'Zapowiedź publikacji · '+m[2],url,'Aktualności')
    elif 'belfast-harbour' in url:
        for a in d.select('a[href]'):
            if 'CRUISE SCHEDULE 20' in text(a):yield service(text(a),'Belfast Harbour · PDF',urljoin(url,a['href']),'Aktualności')

def airport(url):
    d=doc(url)
    for table in d.select('table'):
        if 'Arriving from' not in text(table):continue
        for tr in table.select('tr'):
            flight=tr.select_one('[data-flight]')
            if not flight:continue
            m=re.match(r'(\d{4}/\d\d/\d\d \d\d:\d\d)',flight['data-flight'])
            if not m:continue
            start=int(datetime.strptime(m[1],'%Y/%m/%d %H:%M').replace(tzinfo=UK).timestamp())
            cells=[text(c).partition(':')[2].strip() for c in tr.select('td')]
            if len(cells)<5 or re.search(r'cancel|divert',cells[4],re.I):continue
            yield board(cells[2]+' · '+cells[1],'BHD · '+cells[4],start,url,'Lot')

TM_VENUES={'460339':'Mandela Hall','460013':'The O2 Belfast','459343':'Ulster Hall',
           '459370':'Waterfront Hall','459772':'Limelight 1','461484':'Limelight 2',
           '461708':'The Telegraph Building'}

def public_tickets(url,venue):
    """Public venue listings. The schema endDate is often a calendar day only."""
    seen=set()
    for index in range(15):
        page=psdoc(url+(f'?page={index}' if index else ''))
        if not page.select_one('script[type="application/ld+json"]'):
            raise ValueError('No public listing markup')
        for x in ld(page):
            if not isinstance(x,dict) or not x.get('startDate') or not x.get('name'):continue
            if re.search(r'cancel|postpon',str(x.get('eventStatus','')),re.I):continue
            name=x['name']
            if re.search(r'\b(share a suite|shared lounge|vip package|hospitality package|parking|car park|cloakroom|fast track|ticket upgrade|add-on|pre-show dining)\b',name,re.I):continue
            date=x['startDate']
            timed='T' in date
            if not timed:
                match=re.search(r',\s*([01]?\d|2[0-3]):([0-5]\d)\s*\|',x.get('description') or '')
                if match:
                    date+=' '+match[1]+':'+match[2]
                    timed=True
            t=ts(date)
            if (name,t) in seen:continue
            seen.add((name,t))
            kind={'MusicEvent':'Koncert','SportsEvent':'Sport','TheaterEvent':'Spektakl'}.get(x.get('@type'),'Scena')
            link=urljoin(url,x.get('url') or url)
            yield row(name,venue,t,link,kind,timed)
        next_page=url+f'?page={index+1}'
        if not any(urljoin(url,a['href'])==next_page for a in page.select('a[href*="?page="]')):break
