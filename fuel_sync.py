import json,re,time
from pathlib import Path
from urllib.request import Request,urlopen

url="https://www.fuelpriceuk.com/"
with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=45) as response:
    html=response.read().decode("utf-8")
chunks=[]
for m in re.finditer(r'self\.__next_f\.push\((\[1,\s*"(?:\\.|[^"\\])*"\])\)',html):
    chunks.append(json.loads(m.group(1))[1])
payload="".join(chunks)
decoder=json.JSONDecoder()
stations={}
for m in re.finditer(r'\{(?=\s*"(?:id|name|brand|stationId|nodeId|postcode|address|lat|lng|town|isNI)"\s*:)',payload):
    try:
        x,_=decoder.raw_decode(payload,m.start())
        if x.get("isNI") is not True: continue
        lat,lon=float(x["lat"]),float(x["lng"])
        if not (53.9<lat<55.5 and -8.3<lon<-5.3): continue
        prices={}
        for p in x.get("prices",[]):
            kind=str(p.get("fuelType","")).upper().strip()
            value=p.get("pricePerLitre")
            if not isinstance(value,(int,float)) or not 0<value<1000: continue
            if kind in ("E10","UNLEADED","PETROL","UNLEADED E10","E10 UNLEADED","UNLEADED_PETROL","STANDARD UNLEADED","STANDARD PETROL","UNLEADED (E10)","PETROL (E10)","E10 PETROL"): prices["Petrol"]=value
            if kind in ("DIESEL","B7","STANDARD DIESEL"): prices["Diesel"]=value
        if prices:
            stations[str(x["id"])]=dict(id=str(x["id"]),name=x["name"],address=x.get("address"),lat=lat,lon=lon,prices=prices,lastUpdated=x.get("lastUpdated"))
    except (ValueError,TypeError,KeyError,AttributeError): continue
if len(stations)<30 or sum("Petrol" in x["prices"] for x in stations.values())<30: raise SystemExit(f"Insufficient NI stations: {len(stations)}; retaining previous data")
Path("fuel.json").write_text(json.dumps(dict(checked=int(time.time()),stations=list(stations.values())),ensure_ascii=False),encoding="utf8")
print("NI stations:",len(stations))
