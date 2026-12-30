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
$('#list').onclick=()=>{screen.classList.remove('homeMode');screen.classList.add('eventsMode');choose(filter)}
$('#home').onclick=()=>{screen.classList.remove('eventsMode');screen.classList.add('homeMode')}
const centerRadar=$('#radar').onclick
$('#radar').onclick=()=>{
 if(!screen.matches('.eventsMode,.homeMode'))return centerRadar()
 screen.classList.remove('eventsMode','homeMode');map.invalidateSize()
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
function arrivals(group='Wszystkie'){
 const c=panel('Transport')
 el('p','Rozkład w czasie Belfastu. Stan odczytu przy źródle. Prognozy mogą się zmienić.',c)
 const rows=(feed.transport||[]).filter(x=>now()-x.checked<(x.kind==='Statek'?86400:10800)&&(x.timed?x.start>=now()-600:day(x.until)>=day(now())))
 const bar=el('div','',c);bar.className='options'
 for(const name of ['Wszystkie','Grand Central','Loty','Promy','Statki','Drogi']){
 const b=el('button',name,bar);b.onclick=()=>arrivals(name)
 if(group===name)b.className='go'
 }
 const picked=rows.filter(x=>group==='Wszystkie'||({'Lot':'Loty','Prom':'Promy','Statek':'Statki','Drogi':'Drogi'}[x.kind]||'Grand Central')===group)
 if(!picked.length)el('p','Brak aktualnych wpisów. Sprawdź źródła w Profilu.',c)
 for(const x of picked)extraCard(x,c,true)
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
$('#transport').onclick=()=>arrivals()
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
