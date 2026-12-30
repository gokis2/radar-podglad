lucide.createIcons()
const $=q=>document.querySelector(q), dialog=$('dialog'), map=L.map('map',{zoomControl:false,attributionControl:false})
map.createPane('driver').style.zIndex=625
const layer=L.layerGroup().addTo(map)
let watch=null,pos,me,accuracy,follow=true,feed={events:[],failed:[]},loaded=false,offline=false,ranked=[],generation=0
const now=()=>Date.now()/1000
const fmt=t=>new Date(t*1000).toLocaleString('pl-PL',{timeZone:'Europe/London',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})
const el=(tag,text,parent)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n}
const dataURL='https://raw.githubusercontent.com/gokis2/radar-podglad/main/events.json'
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19}).addTo(map)
map.on('dragstart',()=>follow=false)
function render(){
 layer.clearLayers()
 const next=$('#next')
 ranked=feed.events.filter(x=>x.end>now()-1200&&now()-x.checked<86400).map(x=>{
 const km=pos?pos.distanceTo([x.lat,x.lon])/1000:null
 const left=(x.end-now())/60, travel=km*3
 return {...x,km,left,score:Math.abs(left-travel)+travel*1.6+(x.estimate?5:0)}
 }).sort((a,b)=>a.score-b.score)
 const local=ranked.filter(x=>pos&&x.km<=30)
 const picks=local.filter(x=>x.left<=180&&x.left+20>=x.km*3)
 const best=picks[0]
 for(const x of [...local].reverse()){
 if(x.left>180)continue
 const hot=x.left<=30, color=hot?'#ff5038':'#ffc43a'
 const weight=Math.max(.16,1-Math.abs(x.left)/180)*(x.estimate?.72:1)
 for(let i=1;i<=9;i++)L.circle([x.lat,x.lon],{radius:45*i,stroke:false,fillColor:color,fillOpacity:weight*.115,interactive:false}).addTo(layer)
 const m=L.circleMarker([x.lat,x.lon],{radius:x===best?11:7,color:'#fff',weight:2,fillColor:color,fillOpacity:1}).addTo(layer).on('click',()=>show([x]))
 if(x===best)m.bindTooltip((x.estimate?'≈ ':'')+fmt(x.end).slice(-5),{permanent:true,direction:'top',offset:[0,-10]})
 }
 next.textContent=!pos?'Potrzebna lokalizacja':!loaded?'Pobieram wydarzenia…':!ranked.length?'Brak świeżych danych':!local.length?'Brak danych w promieniu 30 km':!best?'Brak bliskich zakończeń':best.venue
 el('em',best?details(best):!pos?'Dotknij, aby włączyć GPS':offline?'Sprawdź połączenie':local.length?'Zobacz kalendarz':'Źródła obejmują okolice Belfastu',next)
 next.parentNode.onclick=()=>!pos?start():show(best?picks:ranked)
}
function details(x){return (x.estimate?'≈ ':'')+fmt(x.end)+(x.km==null?'':' • '+x.km.toFixed(1)+' km')+(x.left<=0?' • po końcu':'')}
function panel(title){
 const c=$('#content');c.replaceChildren();el('h3',title,c)
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0;return c
}
function show(rows){
 const c=panel('Wydarzenia')
 el('p','Godziny zakończeń w czasie Belfastu. ≈ oznacza szacunek. Odległość w linii prostej.',c)
 if(!rows.length)el('p','Brak aktualnych wydarzeń.',c)
 for(const x of rows){
 const r=el('div','',c);r.className='row'
 el('span',x.venue,r);el('div',x.title,r)
 el('p',details(x)+' · '+x.source+' · sprawdzono '+fmt(x.checked),r)
 const a=el('a','Trasa',r);a.className='go';a.href='https://maps.apple.com/?daddr='+x.lat+','+x.lon+'&dirflg=d'
 if(x.url.startsWith('https://'))el('a','Źródło',r).href=x.url
 }
}
function stop(msg){
 generation++
 if(watch!==null)navigator.geolocation.clearWatch(watch)
 watch=null;pos=null;me?.remove();accuracy?.remove()
 $('#trip').className='off';$('#trip').setAttribute('aria-checked','false');$('#gps').textContent=msg
 if(!map.getZoom())map.fitWorld()
 render()
}
function retry(id){
 if(id!==generation)return
 pos=null;me?.remove();accuracy?.remove()
 $('#gps').textContent='Szukam GPS�'
 render()
 setTimeout(()=>{if(id===generation&&!pos)start()},4500)
}
function start(){
 if(!navigator.geolocation)return stop('Brak GPS')
 if(watch!==null)stop('GPS')
 const id=++generation
 follow=true;$('#gps').textContent='Szukam GPS…'
 $('#trip').className='';$('#trip').setAttribute('aria-checked','true')
 watch=navigator.geolocation.watchPosition(p=>{
 if(id!==generation)return
 if(Date.now()-p.timestamp>60000||p.coords.accuracy>1000)return stop('Słaby GPS · ponów')
 const first=!pos
 pos=L.latLng(p.coords.latitude,p.coords.longitude)
 $('#gps').textContent='GPS ±'+Math.round(p.coords.accuracy)+' m'
 me?.remove();accuracy?.remove()
 if(follow)map.setView(pos,first?14:map.getZoom(),{animate:false})
 accuracy=L.circle(pos,{radius:p.coords.accuracy,weight:1,interactive:false}).addTo(map)
 me=L.circleMarker(pos,{pane:'driver',interactive:false,radius:9,weight:3,color:'white',fillColor:'#1687ff',fillOpacity:1}).addTo(map)
 render();me.bringToFront()
 },e=>{if(id===generation)stop(e.code===1?'Zezwól na GPS':'Brak GPS · ponów')},{enableHighAccuracy:true,maximumAge:10000,timeout:20000})
}
async function refresh(){
 try{
 const r=await fetch(dataURL,{cache:'no-store',signal:AbortSignal.timeout(15000)})
 if(!r.ok)throw Error()
 const data=await r.json()
 if(!Array.isArray(data.events))throw Error()
 feed=data;offline=false
 }catch{offline=true}
 loaded=true;render()
}
$('#trip').onclick=()=>watch===null?start():stop('GPS wyłączony')
$('#trip').onkeydown=e=>{if(e.key==='Enter'||e.key===' ')$('#trip').click()}
$('#loc').onclick=$('#city').onclick=$('#radar').onclick=()=>{follow=true;if(pos)map.setView(pos,14);else start()}
$('#all').onclick=$('#list').onclick=()=>show([...ranked].sort((a,b)=>a.end-b.end))
$('#close').onclick=()=>dialog.close()
$('#info').onclick=()=>{
 const c=panel('Radar')
 el('p','GPS działa przy otwartej stronie. W trasie wyłącza śledzenie. Współrzędne służą do obliczeń lokalnych. OpenStreetMap otrzymuje zapytania o widoczny obszar.',c)
 el('p','Kolory pokazują kończące się wydarzenia, nie liczbę klientów. Czerwony do 30 min, złoty do 3 h. Szacujemy dojazd jako 3 min/km bez ruchu drogowego. SHINE: przyjęto 3 h od startu. Teatry: czas trwania spektaklu.',c)
 el('p','Źródła: Skiddle, SHINE, Cabaret, GOH, Lyric, MAC. '+(offline?'Offline. ':'')+'Problemy: '+(feed.failed.join(', ')||'brak'),c)
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden){if(watch!==null)start();refresh()}})
setInterval(refresh,600000);setInterval(render,30000);start();refresh()
