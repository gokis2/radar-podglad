const screen=$('main'),cards=$('#cards'),filters=['Dziś','Teraz +2h','Weekend','Koncerty','Wszystkie','Sport','Kino','Uczelnie','Targi','Parady','Bez końca']
let filter=0,limit=40
const london=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',day:'2-digit',month:'2-digit',year:'numeric'})
function day(t){return Date.parse(london.format(new Date(t*1000)).split('/').reverse().join('-'))/86400000}
function kind(x){
 if(x.kind)return x.kind
 if(/concert|tribute|live music|koncert/i.test(x.title))return 'Koncert'
 if(['GOH','Lyric','MAC'].includes(x.source))return 'Spektakl'
 return x.source==='Cabaret'?'Kabaret':'Wydarzenie'
}
function icon(parent,name){
 const svg=lucide.createElement(lucide.icons[name])
 parent.prepend(svg)
}
function drawEvents(){
 if(!screen.classList.contains('eventsMode'))return
 const t=now(),today=day(t),weekday=new Date(today*86400000).getUTCDay()
 const saturday=today+(weekday===0?-1:6-weekday)
 const sport=x=>["Hokej","Rugby","Piłka nożna","Sport","Wyścigi"].includes(x.kind)
 const rows=ranked.filter(x=>{
 if(x.end<=t)return false
 const d=day(x.end)
 return [d===today,x.end<=t+7200,d===saturday||d===saturday+1,kind(x)==='Koncert',true,sport(x),false,false,false,false,false,x.end<=t+1800][filter]
 }).sort((a,b)=>a.end-b.end)
 const extras=freshAgenda().filter(x=>{
 const d=day(x.start),last=day(x.until)
 return [d<=today&&last>=today,false,d<=saturday+1&&last>=saturday,x.kind==='Koncert',true,sport(x),x.kind==='Kino',x.kind==='Uczelnia',['Targi','Konferencja'].includes(x.kind),x.kind==='Parady',true,false][filter]
 })
 const offset=cards.scrollTop
 cards.replaceChildren()
 if(!rows.length&&!extras.length)el('p',!loaded?'Pobieram wydarzenia…':offline?'Nie udało się pobrać kalendarza.':filter===11?'Brak zakończeń w ciągu 30 minut.':'Brak wydarzeń dla tego filtra.',cards)
 for(const x of rows){
 const card=el('div','',cards);card.className='gig'
 el('h2',kind(x)+': '+x.title,card)
 const place=el('div',x.venue,card);place.className='place';icon(place,'MapPin')
 const mins=Math.ceil((x.end-t)/60)
 const time=day(x.end)===today?fmt(x.end).slice(-5):fmt(x.end)
 el('div','KONIEC: '+(x.estimate?'≈ ':'')+time+(mins<=120?' (za '+mins+' min)':''),card).className='end'
 const meta=el('a',(x.km==null?'':x.km.toFixed(1)+' km  ·  ')+x.source+(x.estimate?'  ·  szacunek':''),card)
 meta.className='meta';icon(meta,mins<=30?'Flame':'Clock')
 if(x.url.startsWith('https://'))meta.href=x.url
 const a=el('a','Nawiguj do obiektu',card);a.className='drive';icon(a,'Navigation')
 a.href='https://maps.apple.com/?daddr='+x.lat+','+x.lon+'&dirflg=d'
 }
 if(extras.length){
 el('p','Bez potwierdzonego końca · '+extras.length,cards)
 let i=0
 function more(){
 for(const x of extras.slice(i,limit))extraCard(x,cards)
 i=limit
 if(i<extras.length){const b=el('button','Pokaż kolejne',cards);b.onclick=()=>{b.remove();limit+=40;more()}}
 }
 more()
 }
 cards.scrollTop=offset
}
function choose(i){
 limit=40;filter=i
 Array.from($('#filters').children).forEach((b,j)=>b.classList.toggle('active',i===j))
 $('#bell').classList.toggle('active',i===11)
 cards.scrollTop=0;drawEvents()
}
filters.forEach((name,i)=>el('button',name,$('#filters')).onclick=()=>choose(i))
$('#bell').onclick=()=>choose(filter===11?0:11)
$('#list').onclick=()=>{screen.classList.remove('homeMode','boardMode');screen.classList.add('eventsMode');choose(filter)}
$('#home').onclick=()=>{screen.classList.remove('eventsMode','boardMode');screen.classList.add('homeMode');drawHome()}
const centerRadar=$('#radar').onclick
$('#radar').onclick=()=>{
 if(!screen.matches('.eventsMode,.homeMode,.boardMode'))return centerRadar()
 screen.classList.remove('eventsMode','homeMode','boardMode');map.invalidateSize()
 if(pos&&follow)map.setView(pos,map.getZoom())
}
setInterval(drawEvents,30000)
function freshAgenda(){
 return (feed.agenda||[]).filter(x=>now()-x.checked<(x.source.startsWith("Ticketmaster · ")?604800:86400)&&(x.timed?x.start>=now():day(x.until)>=day(now())))
}
function when(x){
 const f=london.format(new Date(x.start*1000)),end=london.format(new Date(x.until*1000))
 return x.timed?fmt(x.start):f+(f===end?'':' – '+end)
}
function extraCard(x,parent,transport=false){
 const item=el('div','',parent);item.className='gig'
 el('h2',x.kind+' · '+x.title,item)
 el('div',x.venue,item).className='place'
 const prefix=transport?(x.kind==='Drogi'?'Aktualizacja':'Plan'):x.timed?'Start':'Termin'
 el('div',prefix+' · '+when(x),item).className='end'
 const a=el('a',(feed.failed.includes(x.source)||now()-x.checked>86400?'Kopia · ':'')+x.source+' ↗  ·  '+fmt(x.checked),item);a.className='meta'
 if(x.url.startsWith('https://'))a.href=x.url
}
function providers(){
 const c=panel('Źródła')
 if(feed.generated)el('p','Ostatnia synchronizacja · '+fmt(feed.generated)+'. Liczby są podane przed usunięciem duplikatów.',c)
 for(const x of feed.providers||[]){
 const item=el('div','',c);item.className='row'
 const a=el('a',x.name+' ↗',item)
 if(x.url.startsWith('https://'))a.href=x.url
 el('p',({ok:'Pobrano',direct:'Bezpośrednio',cached:'Kopia',empty:'Brak wpisów',error:'Błąd odczytu',key:'Wymaga klucza',link:'Tylko link'})[x.status]+' · '+x.count,item)
 }
}

function services(){
 const c=panel('Dla kierowcy')
 el('p','Odczyty ze źródeł, bez wpływu na mapę popytu. Informacje o buspasach nie określają prawa wjazdu.',c)
 for(const name of ['Paliwo','Buspasy','Szpitale','Aktualności']){
 const group=el('details','',c)
 const rows=(feed.services||[]).filter(x=>x.kind===name&&now()-x.checked<(name==='Szpitale'?10800:86400))
 el('summary',name+' · '+rows.length,group)
 for(const x of rows){
 const item=el('div','',group);item.className='row'
 el('span',x.title,item);el('p',x.venue,item)
 if(x.url.startsWith('https://'))el('a',x.source+' · '+fmt(x.checked),item).href=x.url
 }
 }
}
const modes=['Autobusy i kolej','Lotniska','Statki']
const groups=[
 [['Grand Central','TrainFront',['Autobus','Pociąg','Zastępczy']]],
 [['Belfast City · BHD','PlaneLanding',['BHD']],['Belfast International · BFS','PlaneLanding',['BFS']]],
 [['Promy · Belfast','Ship',['Prom']],['Statki wycieczkowe','ShipWheel',['Statek']]]
]
let mode=0
const closedAlerts=new Set()
function routeName(x){
 return x.kind==='Zastępczy'?x.title.split(' · ')[0].replace(/ - Shuttle Bus$/,'').replace(/ Bus Sub$/,''):x.title
}
function boardStatus(x){
 const s=x.venue.split(' · ')[1]||''
 const m=s.match(/(?:estimated|prognoza) (\d\d):(\d\d)/i)
 if(m){
 const plan=fmt(x.start).slice(-5)
 const diff=((Number(m[1])-Number(plan.slice(0,2)))*60+Number(m[2])-Number(plan.slice(-2))+2160)%1440-720
 if(diff>0)return ['+'+diff+' min','late']
 if(diff<0)return ['≈ '+m[1]+':'+m[2],'']
 }
 if(/landed|arrived|bags delivered/i.test(s))return ['Wylądował','ok']
 if(/on time/i.test(s))return ['Planowo','ok']
 if(/delay/i.test(s))return ['Opóźnienie','late']
 if(/departed/i.test(s))return ['Wypłynął','']
 return [x.timed?'Plan':'','']
}
function liveTrips(){
 return (feed.transport||[]).filter(x=>now()-x.checked<(x.kind==='Statek'?86400:10800)&&(x.timed?x.start>=now()-(x.kind==='Lot'?600:0):day(x.until)>=day(now())))
}
function warnings(){
 return liveTrips().filter(x=>x.kind==='Drogi'||boardStatus(x)[1]==='late'||x.kind==='Zastępczy')
}
function drawBoard(reset=false){
 if(!screen.classList.contains('boardMode'))return
 const routes=$('#routes'), prior=reset?0:routes.scrollTop
 routes.replaceChildren()
 Array.from($('#modes').children).forEach((b,i)=>b.classList.toggle('on',i===mode))
 const rows=liveTrips()
 const matches=(x,keys)=>keys.includes(x.kind==='Lot'?x.venue.slice(0,3):x.kind)
 const alert=warnings().find(x=>x.kind==='Drogi'||groups[mode].some(g=>matches(x,g[2])))
 const msg=alert?routeName(alert)+(alert.kind==='Zastępczy'?' · autobus zastępczy':alert.kind==='Drogi'?'':' · '+boardStatus(alert)[0]):''
 if(msg&&!closedAlerts.has(msg)){
 const n=el('div','',routes);n.className='notice';icon(n,'TriangleAlert')
 const line=el('div','',n);el('span','Utrudnienia: ',line);line.append(msg)
 const close=el('button','×',n);close.setAttribute('aria-label','Zamknij komunikat')
 close.onclick=()=>{closedAlerts.add(msg);n.remove()}
 }
 for(const [title,symbol,keys] of groups[mode]){
 const card=el('div','',routes);card.className='gig'
 icon(el('h2',title,card),symbol)
 const trips=rows.filter(x=>matches(x,keys))
 if(!trips.length)el('p',loaded?'Brak aktualnych przyjazdów':'Pobieram rozkład…',card)
 function append(start){
 for(const x of trips.slice(start,start+5)){
 const link=el('a','',card);link.className='tripline'
 if(x.url.startsWith('https://'))link.href=x.url
 const desc=el('div',routeName(x),link)
 const stop=x.venue.split(' · ')[0].replace('Grand Central Station Stand ','Stan. ').replace('Platform ','Peron ')
 const dayLabel=day(x.start)===day(now())?'':fmt(x.start).slice(0,5)+' · '
 el('em',dayLabel+(mode===0?x.kind+' · '+stop:x.source),desc)
 const due=el('div',x.timed?fmt(x.start).slice(-5):london.format(new Date(x.start*1000)),link);due.className='due'
 const [label,style]=boardStatus(x);el('em',label,due).className=style
 }
 if(start+5<trips.length){
 const more=el('button','Pokaż kolejne ('+(trips.length-start-5)+')',card)
 more.style.cssText='width:100%;margin-bottom:12px;font-size:13px'
 more.onclick=()=>{more.remove();append(start+5)}
 }
 }
 append(0)
 }
 const latest=Math.max(0,...rows.filter(x=>groups[mode].some(g=>matches(x,g[2]))).map(x=>x.checked))
 if(latest)el('p','Czas Belfastu · ostatni odczyt '+fmt(latest),routes)
 routes.scrollTop=prior
}
modes.forEach((name,i)=>el('button',name,$('#modes')).onclick=()=>{mode=i;drawBoard(true)})
$('#transport').onclick=()=>{screen.classList.remove('eventsMode','homeMode');screen.classList.add('boardMode');drawBoard(true)}
$('#alerts').onclick=()=>{
 const c=panel('Utrudnienia')
 const a=warnings()
 if(!a.length)el('p','Brak zgłoszonych utrudnień.',c)
 for(const x of a)el('p',fmt(x.start)+' · '+routeName(x)+' · '+(x.kind==='Zastępczy'?'Autobus zastępczy':x.kind==='Drogi'?x.venue:boardStatus(x)[0]),c)
}

function drawHome(){
 if(!screen.classList.contains('homeMode'))return
 drawHospital()
 const c=$('#homeAlert');c.replaceChildren();icon(el('div','LIVE ALERT FEED',c),'Radio');c.firstChild.className='liveLabel'
 const rows=warnings().filter(x=>x.kind==='Drogi')
 if(!rows.length)el('p',!loaded?'Pobieram alerty…':offline?'Brak połączenia ze źródłem alertów.':'Brak aktualnych zgłoszeń drogowych w dostępnych danych.',c)
 for(const x of rows){el('p',x.title+' · '+x.venue,c);const a=el('a',x.source+' · '+fmt(x.checked),c);if(x.url.startsWith('https://'))a.href=x.url}
}
$('#homeBell').onclick=()=>$('#alerts').click()
setInterval(drawHome,15000)

function drawHospital(){
 const c=$('#homeHospital');if(!c)return;c.replaceChildren();el('h3','Szpital · A&E',c)
 if(!pos||now()-fixTime>60){el('p','Potrzebna aktualna lokalizacja GPS',c);return}
 const rows=(feed.services||[]).filter(x=>x.kind==='Szpitale'&&!/children|lagan valley|downe|south tyrone/i.test(x.title)&&now()-x.checked<10800&&Number.isFinite(x.lat)&&Number.isFinite(x.lon)).map(x=>({x,minutes:Number((x.venue.match(/(\d+)\s*mins?/i)||[])[1]),km:pos.distanceTo(L.latLng(x.lat,x.lon))/1000})).filter(y=>Number.isFinite(y.minutes)&&y.km<=30).sort((a,b)=>a.minutes-b.minutes||a.km-b.km)
 if(!rows.length){el('p','Brak świeżych danych A&E w promieniu 30 km',c);return}
 const {x,minutes,km}=rows[0];el('p',x.title,c);const wait=el('strong',minutes+' min',c);wait.style.cssText='position:static;transform:none;display:block;box-shadow:none;background:none;padding:0'
 el('p',km.toFixed(1)+' km w linii prostej',c)
 const pressure=(feed.services||[]).find(y=>y.kind==='Obciążenie A&E'&&y.title===x.title&&now()-y.checked<86400);el('p',pressure?'Pacjenci: '+pressure.venue.split(' · ')[0]:'Pacjenci: brak danych',c);if(pressure)el('small','Stan: '+pressure.venue.split(' · ').slice(1).join(' · '),c)
 el('small','Najkrótsza mediana A&E dla dorosłych w promieniu 30 km · odczyt '+fmt(x.checked),c)
 el('a','Nawiguj ↗',c).href='https://maps.apple.com/?daddr='+x.lat+','+x.lon+'&dirflg=d'
 el('small','W nagłym zagrożeniu życia dzwoń 999.',c)
}
