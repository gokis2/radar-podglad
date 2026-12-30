const screen=$('main'),cards=$('#cards'),filters=['Dziś','Teraz +2h','Weekend','Koncerty','Wszystkie']
let filter=0
const london=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',day:'2-digit',month:'2-digit',year:'numeric'})
function day(t){return Date.parse(london.format(new Date(t*1000)).split('/').reverse().join('-'))/86400000}
function kind(x){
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
 const rows=ranked.filter(x=>{
 if(x.end<=t)return false
 const d=day(x.end)
 return [d===today,x.end<=t+7200,d===saturday||d===saturday+1,kind(x)==='Koncert',true,x.end<=t+1800][filter]
 }).sort((a,b)=>a.end-b.end)
 const offset=cards.scrollTop
 cards.replaceChildren()
 if(!rows.length)el('p',!loaded?'Pobieram wydarzenia…':offline?'Nie udało się pobrać kalendarza.':filter===5?'Brak zakończeń w ciągu 30 minut.':'Brak wydarzeń dla tego filtra.',cards)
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
 cards.scrollTop=offset
}
function choose(i){
 filter=i
 Array.from($('#filters').children).forEach((b,j)=>b.classList.toggle('active',i===j))
 $('#bell').classList.toggle('active',i===5)
 cards.scrollTop=0;drawEvents()
}
filters.forEach((name,i)=>el('button',name,$('#filters')).onclick=()=>choose(i))
$('#bell').onclick=()=>choose(filter===5?0:5)
$('#list').onclick=()=>{screen.classList.remove('homeMode');screen.classList.add('eventsMode');choose(filter)}
$('#home').onclick=()=>{screen.classList.remove('eventsMode');screen.classList.add('homeMode')}
const centerRadar=$('#radar').onclick
$('#radar').onclick=()=>{
 if(!screen.matches('.eventsMode,.homeMode'))return centerRadar()
 screen.classList.remove('eventsMode','homeMode');map.invalidateSize()
 if(pos&&follow)map.setView(pos,map.getZoom())
}
setInterval(drawEvents,30000)
