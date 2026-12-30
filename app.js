const hidden=new Set()
try{for(const key of JSON.parse(localStorage.getItem("layers")||"[]"))hidden.add(key)}catch{}
lucide.createIcons()
const $=q=>document.querySelector(q), dialog=$('dialog'), map=L.map('map',{zoomControl:false,attributionControl:false})
map.createPane('driver').style.zIndex=625
const layer=L.layerGroup().addTo(map)
const fuelLayer=L.layerGroup().addTo(map)
let fuelType='Petrol',fuelSignature=''
try{if(localStorage.getItem('fuelType')==='Diesel')fuelType='Diesel'}catch{}
let fuelFeed={stations:[]},fuelStatus='Pobieranie…'
async function refreshFuel(){
 try{
  let r
  try{r=await fetch('./fuel.json?t='+Date.now(),{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status)}catch{r=await fetch('https://raw.githubusercontent.com/gokis2/radar-podglad/main/fuel.json?t='+Date.now(),{cache:'no-store'})}
  if(!r.ok)throw Error()
  const d=await r.json();if(!Array.isArray(d.stations))throw Error()
  fuelFeed=d;fuelSignature='';drawFuel();fuelStatus='Dane pobrane: '+d.stations.length+' stacji'
 }catch(e){fuelStatus='Błąd paliwa: '+e.message;console.error(e)}
}
function drawFuel(){
 if(!map._loaded)return
 const rows=fuelFeed.stations
 const signature=JSON.stringify([fuelType,rows]);if(signature===fuelSignature)return;fuelLayer.clearLayers()
 for(const x of rows){
  const value=x.prices?.[fuelType];if(!Number.isFinite(value)||!Number.isFinite(x.lat)||!Number.isFinite(x.lon))continue
  const price=value.toFixed(1)+'p'
  const icon=L.divIcon({className:'fuel-marker',html:'⛽ '+price,iconSize:[72,25],iconAnchor:[36,12]})
  const popup=document.createElement('div');el('h3',x.name,popup);el('p',x.address||'',popup);el('p',fuelType+' '+price+'/l',popup);el('p','Aktualizacja ceny: '+(x.lastUpdated||'nieznana'),popup);el('p','Pobrano: '+fmt(fuelFeed.checked),popup)
  el('a','Pokaż trasę',popup).href='https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(x.lat+','+x.lon)
  L.marker([x.lat,x.lon],{icon}).addTo(fuelLayer).bindPopup(popup)
 }
 fuelSignature=signature
}

let watch=null,pos,me,accuracy,follow=true,feed={events:[],failed:[]},loaded=false,offline=false,ranked=[],generation=0
const now=()=>Date.now()/1000
const fmt=t=>new Date(t*1000).toLocaleString('pl-PL',{timeZone:'Europe/London',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})
const el=(tag,text,parent)=>{const n=document.createElement(tag);n.textContent=text;parent.append(n);return n}
const dataURL='https://raw.githubusercontent.com/gokis2/radar-podglad/main/events.json'
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19}).addTo(map)
map.on('dragstart',()=>follow=false)
function render(){
 layer.clearLayers()
 drawFuel()
 const next=$('#next')
 ranked=feed.events.filter(x=>x.end>now()-1200&&now()-x.checked<86400)
 const valid=pos&&fixError<=200&&now()-fixTime<=60
 const picks=valid?recommend(ranked,feed.transport||[],pos,now()):[]
 const best=picks[0]
 for(const x of [...picks].reverse()){
 const hot=x.left<=30, color=hot?'#ff5038':'#ffc43a'
 const weight=Math.max(.16,1-Math.abs(x.left)/90)*(x.estimate?.72:1)
 if(!hidden.has('heat'))for(let i=1;i<=9;i++)L.circle([x.lat,x.lon],{radius:45*i,stroke:false,fillColor:color,fillOpacity:weight*.115,interactive:false}).addTo(layer)
 if(hidden.has('pins'))continue
 const m=L.circleMarker([x.lat,x.lon],{radius:x===best?11:7,color:'#fff',weight:2,fillColor:color,fillOpacity:1}).addTo(layer).on('click',()=>plan([x]))
 if(x===best)m.bindTooltip((x.estimate?'≈ ':'')+fmt(x.end).slice(-5),{permanent:true,direction:'top',offset:[0,-10]})
 }
 next.textContent=!pos?'Potrzebna lokalizacja':!valid?'Sprawdź sygnał GPS':!loaded?'Pobieram dane…':best?best.venue:'Brak propozycji do '+radius+' km'
 el('em',best?summary(best):!pos?'Dotknij, aby włączyć GPS':offline?'Sprawdź połączenie':'Zmień zasięg w Warstwach',next)
 next.parentNode.onclick=()=>!valid?start():best?plan(picks):settings()
}
function panel(title){
 const c=$('#content');c.replaceChildren();el('h3',title,c)
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0;return c
}
function stop(msg){
 generation++
 if(watch!==null)navigator.geolocation.clearWatch(watch)
 watch=null;updateZone();pos=null;me?.remove();accuracy?.remove()
 $('#trip').className='off';$('#trip').setAttribute('aria-checked','false');$('#gps').textContent=msg
 if(!map.getZoom())map.fitWorld()
 render()
}
function retry(id){
 if(id!==generation)return
 updateZone();pos=null;me?.remove();accuracy?.remove()
 $('#gps').textContent='Szukam GPS…'
 render()
 setTimeout(()=>{if(id===generation&&!pos)start()},4500)
}
function start(){
 updateZone();if(!navigator.geolocation)return stop('Brak GPS')
 if(watch!==null)stop('GPS')
 const id=++generation
 follow=true;$('#gps').textContent='Szukam GPS…'
 $('#trip').className='';$('#trip').setAttribute('aria-checked','true')
 watch=navigator.geolocation.watchPosition(p=>{
 if(id!==generation)return
 if(Date.now()-p.timestamp>60000||p.coords.accuracy>1000)return retry(id)
 const first=!pos
 fixTime=p.timestamp/1000;fixError=p.coords.accuracy
 updateZone(p)
 pos=L.latLng(p.coords.latitude,p.coords.longitude)
 $('#gps').textContent='GPS ±'+Math.round(p.coords.accuracy)+' m'
 me?.remove();accuracy?.remove()
 if(follow)map.setView(pos,first?14:map.getZoom(),{animate:false})
 accuracy=L.circle(pos,{radius:p.coords.accuracy,weight:1,interactive:false}).addTo(map)
 me=L.circleMarker(pos,{pane:'driver',interactive:false,radius:9,weight:3,color:'white',fillColor:'#1687ff',fillOpacity:1}).addTo(map)
 render();me.bringToFront();window.drawEvents?.()
 },e=>{if(id===generation){if(e.code===1)stop('Zezwól na GPS');else retry(id)}},{enableHighAccuracy:true,maximumAge:10000,timeout:20000})
}
async function refresh(){
 try{
 const r=await fetch(dataURL,{cache:'no-store',signal:AbortSignal.timeout(15000)})
 if(!r.ok)throw Error()
 const data=await r.json()
 if(!Array.isArray(data.events))throw Error()
 feed=data;offline=false;recoverCabaret(data)
 }catch{offline=true}
 loaded=true;render();window.drawEvents?.();window.drawBoard?.()
}
$('#trip').onclick=()=>watch===null?start():stop('GPS wyłączony')
$('#trip').onkeydown=e=>{if(e.key==='Enter'||e.key===' ')$('#trip').click()}
$('#loc').onclick=$('#city').onclick=$('#radar').onclick=()=>{follow=true;if(pos)map.setView(pos,14);else start()}
$('#close').onclick=()=>dialog.close()
$('#profile').onclick=()=>{
 const c=panel('Profil')
 el('span',$('#gps').textContent,c)
 el('p','Belfast Zone • czerwony: w strefie, zielony: poza, pomarańczowy: granica, dodatkowa droga lub niepewny GPS, szary: brak świeżej pozycji. Orientacyjny margines 200 m + dokładność GPS. Wskaźnik nie określa uprawnień do odbioru.',c)
 el('a','Mapa DVA, s. 195 · OSNI © Crown copyright',c).href='https://www.northernireland.gov.uk/sites/default/files/2025-08/taxi-manual-august-2025.pdf#page=195'
 el('p',(ranked.length+freshAgenda().length)+' wydarzeń w kalendarzu',c)
 el('button','Warstwy',c).onclick=settings
 el('button','Źródła',c).onclick=providers
 el('button','Dla kierowcy',c).onclick=services
 el('h3','Paliwo na mapie',c)
 el('p',fuelStatus+' · znaczniki: '+fuelLayer.getLayers().length,c)
 el('button','Odśwież ceny',c).onclick=async()=>{await refreshFuel();$('#profile').click()}
 const fuelSelect=el('select','',c);fuelSelect.setAttribute('aria-label','Rodzaj paliwa')
 for(const [value,label] of [['Petrol','Petrol (E10)'],['Diesel','Diesel']]){const option=el('option',label,fuelSelect);option.value=value}
 fuelSelect.value=fuelType;fuelSelect.onchange=()=>{fuelType=fuelSelect.value;try{localStorage.setItem('fuelType',fuelType)}catch{}drawFuel()}
 el('p','Ceny w pensach za litr · źródło FuelPriceUK. Cena może różnić się od ceny na dystrybutorze.',c)
 el('h3','Ustawienia i dane',c)
 el('p','GPS działa przy otwartej stronie. W trasie wyłącza śledzenie. Współrzędne służą do obliczeń lokalnych. OpenStreetMap otrzymuje zapytania o widoczny obszar.',c)
 el('p','Kolory pokazują kończące się wydarzenia, nie liczbę klientów. Czerwony do 30 min, złoty do 90 min. Szacujemy dojazd jako 2 min + 3 min/km bez korków, z 3 min zapasu. Wyjście po przyjeździe: dworzec 5 min, lotnisko 20 min, prom 12 min. SHINE: przyjęto 3 h od startu. Teatry: czas trwania spektaklu.',c)
 el('p','Sport: hokej 150 min, rugby 120 min, piłka 115 min. '+(offline?'Offline. ':'')+'Problemy: '+(feed.failed.join(', ')||'brak'),c)
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden){if(watch!==null)start();refresh()}})
setInterval(refreshFuel,600000);refreshFuel();setInterval(refresh,600000);setInterval(()=>{if(!document.hidden&&watch!==null&&pos&&now()-fixTime>60)start();else render()},30000);start();refresh()

const sourceNames={MAC:'The MAC',GOH:'Grand Opera House',Lyric:'Lyric Theatre',SHINE:'SHINE',Cabaret:'Cabaret Supper Club',Skiddle:'Skiddle'}
function settings(){
 const c=panel('Warstwy')
 function toggle(key,name){
 const l=el('label',name,c),box=el('input','',l)
 box.type='checkbox';box.checked=!hidden.has(key)
 box.onchange=()=>{
 if(box.checked)hidden.delete(key);else hidden.add(key)
 try{localStorage.setItem('layers',JSON.stringify([...hidden]))}catch{}
 render();drawBuses();if(!hidden.has('liveBus'))refreshBuses()
 }
 }
 el('h3','Zasięg radaru',c);rangeControl(c)
 for(const [id,v] of Object.entries(hubs))toggle(id,v[0])
 toggle('liveBus','Autobusy live')
 el('p',busStatus,c)
 toggle('heat','Mapa cieplna')
 toggle('pins','Znaczniki wydarzeń')
 el('h3','Źródła podpowiedzi',c)
 for(const key of new Set(feed.events.map(x=>x.source)))toggle(key,sourceNames[key]||key)
 el('p','Filtry zmieniają mapę i podpowiedzi. Kalendarz pokazuje wszystkie wydarzenia.',c)
}
$('#all').onclick=settings
async function recoverCabaret(data){
 if(!data.failed.includes('Cabaret'))return
 try{
 const r=await fetch('https://cabaretbelfast.com/wp-json/tribe/events/v1/events?per_page=50',{signal:AbortSignal.timeout(8000),credentials:'omit'})
 if(!r.ok)return
 const date=s=>Date.parse(s.replace(' ','T')+'Z')/1000
 const rows=(await r.json()).events.filter(x=>!x.is_virtual&&!x.is_cancelled&&!x.all_day&&x.url.startsWith('https://cabaretbelfast.com/')).map(x=>({
 title:x.title,venue:'Cabaret Supper Club',source:'Cabaret',url:x.url,
 lat:54.5959,lon:-5.9279,start:date(x.utc_start_date),end:date(x.utc_end_date),estimate:false,checked:Math.floor(now())
 })).filter(x=>x.end>x.start&&x.end>now()-1200&&x.end<now()+45*86400)
 if(!rows.length||feed!==data)return
 data.events=data.events.filter(x=>x.source!=='Cabaret').concat(rows)
 data.failed=data.failed.filter(x=>x!=='Cabaret')
 const source=data.providers.find(x=>x.name==='Cabaret')
 if(source)Object.assign(source,{status:'direct',count:rows.length})
 render();window.drawEvents?.()
 }catch{}
}

const busLayer=L.layerGroup().addTo(map)
let busRows=[],busStatus='Pobieram GPS autobusów…',busBusy=false
function busTime(v){
 if(typeof v==='number'||/^\d+$/.test(String(v)))return Number(v)*(Number(v)<1e12?1000:1)
 const net=String(v).match(/\/Date\((\d+)/);if(net)return Number(net[1])
 return Date.parse(v)
}
function drawBuses(){
 busLayer.clearLayers()
 if(hidden.has('liveBus')||!map._loaded)return
 for(const x of busRows){
 if(Date.now()-x.time>120000)continue
 const label=document.createElement('span');label.textContent='🚌 '+x.line;label.style.cssText='background:#1764bb;color:white;border-radius:12px;padding:4px 7px;font:bold 12px system-ui;white-space:nowrap;box-shadow:0 1px 4px #0008'
 const popup=document.createElement('div');popup.textContent=x.line+' · '+x.direction+' · GPS '+new Date(x.time).toLocaleTimeString()
 L.marker([x.lat,x.lon],{icon:L.divIcon({html:label, className:'live-bus-marker',iconSize:[0,0]})}).addTo(busLayer).bindPopup(popup)
 }
}
async function refreshBuses(){
 if(busBusy||document.hidden||hidden.has('liveBus'))return
 busBusy=true
 try{
 const r=await fetch('https://vpos.translinkniplanner.co.uk/velocmap/vmi/VMI',{cache:'no-store',signal:AbortSignal.timeout(9000)})
 if(!r.ok)throw Error('HTTP '+r.status)
 const rows=await r.json();if(!Array.isArray(rows))throw Error('Nieznany format')
 busRows=rows.filter(x=>Number(x.RealtimeAvailable)===1).map(x=>({lat:Number(x.Y),lon:Number(x.X),line:String(x.LineText||''),direction:String(x.DirectionText||''),time:busTime(x.Timestamp)})).filter(x=>x.lat>=51&&x.lat<=56&&x.lon>=-11&&x.lon<=-5&&x.line&&Number.isFinite(x.time)&&Date.now()-x.time<=120000&&x.time-Date.now()<30000)
 busStatus='GPS: '+busRows.length+' / '+rows.length+' pojazdów'
 }catch(e){busStatus='Błąd GPS autobusów: '+e.message}
 finally{busBusy=false;drawBuses()}
}
map.whenReady(drawBuses)
setInterval(refreshBuses,10000);refreshBuses()
