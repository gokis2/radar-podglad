// Approximate terminal areas, not designated taxi ranks (OSM / Mapcarta).
const hubs={
 station:['Grand Central',54.59392,-5.94005,5],
 BHD:['Belfast City',54.61461,-5.87078,20],
 BFS:['Belfast International',54.66242,-6.21786,20],
 ferry:['Stena Line · Terminal 4',54.6356,-5.88161,12]
}
let radius=5,fixTime=0,fixError=Infinity
try{const v=Number(localStorage.getItem('rangeKm'));if([2,5,10,30].includes(v))radius=v}catch{}
function transportTargets(rows,t){
 const out=[]
 for(const x of rows){
 if(!x.timed||t-x.checked>3600||/cancel|divert|bags delivered/i.test(x.venue))continue
 const id=x.kind==='Lot'?x.venue.slice(0,3):x.kind==='Prom'?'ferry':['Autobus','Pociąg','Zastępczy'].includes(x.kind)?'station':''
 if(!hubs[id]||hidden.has(id))continue
 const [venue,lat,lon,buffer]=hubs[id]
 let arrival=x.start
 const match=x.venue.match(/(?:prognoza|estimated|landed|arrived) (\d\d):(\d\d)/i)
 if(match){
 const [h,m]=fmt(x.start).slice(-5).split(':').map(Number)
 arrival+=60*(((Number(match[1])-h)*60+Number(match[2])-m+2160)%1440-720)
 }else if(/landed|arrived/i.test(x.venue))arrival=Math.min(x.checked,arrival)
 out.push({...x,venue,lat,lon,buffer,arrival,hub:id,end:arrival+60*buffer,estimate:true})
 }
 return out
}
function recommend(events,rows,location,t){
 const targets=events.concat(transportTargets(rows,t)).map(x=>{
 const km=location.distanceTo([x.lat,x.lon])/1000
 const travel=km<.18?0:Math.ceil(2+km*3)
 const left=(x.end-t)/60,wait=left-travel,leave=Math.floor(wait-3)
 const score=travel*1.4+Math.max(0,wait)+Math.max(0,-wait)*3+(x.estimate?3:0)
 return {...x,km,travel,left,leave,score}
 }).filter(x=>x.km<=radius&&x.left<=90&&x.left-x.travel>=-8&&!hidden.has(x.source)).sort((a,b)=>a.end-b.end)
 const places=[]
 for(const x of targets){
 const peer=places.find(y=>y.venue===x.venue&&Math.abs(y.end-x.end)<=720)
 if(peer){peer.also.push(x);peer.score-=peer.also.length<=3?3:0}
 else places.push({...x,also:[]})
 }
 const seen=new Set()
 return places.sort((a,b)=>a.score-b.score).filter(x=>{if(seen.has(x.venue))return false;seen.add(x.venue);return true})
}
function depart(x){
 if(x.travel===0)return 'Jesteś w pobliżu'
 return x.leave<=0?'Rusz teraz':'Wyjazd ≈ '+fmt(now()+x.leave*60).slice(-5)
}
function summary(x){
 return depart(x)+' · '+x.km.toFixed(1)+' km · ~'+x.travel+' min'
}
function plan(rows){
 const c=panel('Dokąd podjechać?')
 el('p','Do '+radius+' km w linii prostej. Dojazd orientacyjny, bez korków. Sprawdź trasę w Mapach. To prognozy, nie zamówienia.',c)
 for(const x of rows.slice(0,3)){
 const r=el('div','',c);r.className='row'
 el('span',x.venue,r)
 el('div',summary(x),r)
 el('p',x.hub?'Przewidywane wyjście ≈ '+fmt(x.end).slice(-5)+' · '+x.buffer+' min po przyjeździe':'Koniec '+(x.estimate?'≈ ':'')+fmt(x.end).slice(-5),r)
 for(const y of [x,...x.also].slice(0,5)){
 const a=el('a',fmt(y.arrival??y.end).slice(-5)+' · '+y.title,r)
 a.style.cssText='display:block;font-size:14px;margin:8px 0'
 if(y.url.startsWith('https://'))a.href=y.url
 }
 const a=el('a','Sprawdź trasę',r);a.className='go';a.href='https://maps.apple.com/?daddr='+x.lat+','+x.lon+'&dirflg=d'
 const b=el('button','Mapa',r);b.onclick=()=>{dialog.close();if(!pos)return;follow=false;map.fitBounds([pos,[x.lat,x.lon]],{padding:[55,165],maxZoom:16})}
 }
}
function rangeControl(c){
 const box=el('div','',c);box.className='options'
 for(const n of [2,5,10,30]){
 const b=el('button',n+' km',box);if(n===radius)b.className='go'
 b.onclick=()=>{radius=n;try{localStorage.setItem('rangeKm',n)}catch{}render();settings()}
 }
}
