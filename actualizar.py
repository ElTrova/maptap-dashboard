import json, urllib.request, time, datetime as dt, pathlib, sys, unicodedata
from zoneinfo import ZoneInfo
ROOT=pathlib.Path(__file__).resolve().parent
PLAYERS={'Pedro':'Pepini11','Manu':'ManuPidaPida','Andru':'Andy_G_9'}
def read(n): return json.loads((ROOT/n).read_text(encoding='utf-8'))
def save(n,x): (ROOT/n).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
s=read('datos.json'); d=s['data']; coords=s['coords']; guesses=s.setdefault('guesses',{}); countries=read('paises.json'); alerts=[]; now=dt.datetime.now(dt.timezone.utc); today=now.date(); histories={}; failed=set()
def country_key(value):
 return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold().strip()) if not unicodedata.combining(c))
country_lookup={country_key(k):v for k,v in countries.items()}
country_lookup.update({country_key(v[0]):v for v in countries.values()})
def classify(country): return country_lookup.get(country_key(country),(country,'Sin clasificar'))
if len(sys.argv)>1: histories=json.loads(pathlib.Path(sys.argv[1]).read_text())
else:
 for p,n in PLAYERS.items():
  try:
   req=urllib.request.Request('https://us-central1-jjexperiment-12af6.cloudfunctions.net/getPublicProfile',data=json.dumps({'data':{'nickname':n}}).encode(),headers={'Content-Type':'application/json'},method='POST')
   with urllib.request.urlopen(req,timeout=30) as response: histories[p]=json.load(response)['result']['user']['gameHistory']
   if not isinstance(histories[p],dict) or not histories[p]: raise ValueError('historial vacío o inválido')
  except Exception as e: failed.add(p); histories.pop(p,None); alerts.append(f'{p}: consulta fallida ({type(e).__name__}); datos anteriores conservados')
  time.sleep(3)
matches={(m['dateKey'],m['playerKey']):m for m in d['matches']}; rounds={(r['dateKey'],r['playerKey'],r['round']):r for r in d['rounds']}; locs={l['key']:l for l in d['locations']}; dates={x['key']:x for x in d['dates']}; seen=set(); observed={}; valid=set()
for p,h in histories.items():
 pk=list(PLAYERS).index(p)+1
 for day,g in sorted(h.items()):
  if day<'2026-10-23' or (g.get('gameType','daily')!='daily'): continue
  try:
   date=dt.date.fromisoformat(day); key=int(day.replace('-','')); rr=g['roundData']; score=g['finalScore']; assert type(score) is int and 0<=score<=1000; assert sorted(r['round'] for r in rr)==[1,2,3,4,5]; assert all(type(r['score']) is int and 0<=r['score']<=100 and -90<=r['cityLat']<=90 and -180<=r['cityLng']<=180 and bool(r['cityName']) for r in rr)
  except Exception: alerts.append(f'{p} {day}: partida incompleta o inválida'); continue
  seen.add((key,pk)); valid.add(key); old=matches.get((key,pk)); played=any((key,pk,i) in rounds for i in range(1,6))
  if old and played and (old['score']!=score or any(rounds.get((key,pk,r['round']),{}).get('score')!=r['score'] for r in rr)):
   alerts.append(f'{p} {day}: diferencia con historial; se conserva puntaje anterior'); continue
  dates[key]={'key':key,'date':day,'weekday':date.strftime('%A')}; matches[key,pk]={'dateKey':key,'playerKey':pk,'score':score}
  for r in rr:
   i=r['round']; lk=key*10+i; rounds[key,pk,i]={'dateKey':key,'playerKey':pk,'round':i,'locationKey':lk,'score':r['score']}; city,_,country=r['cityName'].rpartition(','); city=city.strip() or country.strip(); country=country.strip(); label,continent=classify(country); signature=(r['cityName'],r['cityLat'],r['cityLng'])
   if lk in observed and observed[lk]!=signature: alerts.append(f'{day} ronda {i}: ubicaciones discrepantes'); continue
   observed[lk]=signature;
   if isinstance(r.get('guessLat'),(int,float)) and isinstance(r.get('guessLng'),(int,float)) and -90<=r['guessLat']<=90 and -180<=r['guessLng']<=180: guesses.setdefault(str(lk),{})[str(pk)]=[r['guessLat'],r['guessLng']]
   locs[lk]={'key':lk,'dateKey':key,'round':i,'city':city,'country':label,'continent':continent}; coords[str(lk)]=[r['cityLat'],r['cityLng']]
for l in locs.values():
 l['country'],l['continent']=classify(l['country']) if country_key(l['country']) in country_lookup else (l['country'],l['continent'])
 if l['continent']=='Sin clasificar': alerts.append(f"{l['country']}: continente pendiente de clasificar")
for key in sorted(dates):
 for pk,p in enumerate(PLAYERS,1):
  if p in failed or (key,pk) in seen: continue
  old=matches.get((key,pk)); day=dates[key]['date']; played=any((key,pk,i) in rounds for i in range(1,6))
  if played: alerts.append(f'{p} {day}: no aparece en MapTap; historial conservado')
  elif old is None: alerts.append(f'{p} {day}: sin registro; confirmar ausencia antes de asignar 600')
for p,fixes in read('correcciones.json').items():
 for day,score in fixes.items():
  key=int(day.replace('-','')); pk=list(PLAYERS).index(p)+1
  if key in dates and (key,pk) not in seen and not any((key,pk,i) in rounds for i in range(1,6)) and score==600: matches[key,pk]={'dateKey':key,'playerKey':pk,'score':600}
d.update(dates=[dates[k] for k in sorted(dates)],locations=[locs[k] for k in sorted(locs)],rounds=[rounds[k] for k in sorted(rounds)],matches=[matches[k] for k in sorted(matches)])
s['status']={'stamp':('Importación inicial' if len(sys.argv)>1 else 'Consulta parcial' if failed else 'Última consulta exitosa')+' · '+now.astimezone(ZoneInfo('America/Argentina/Buenos_Aires')).strftime('%d/%m/%Y %H:%M ART'),'alerts':sorted(set(alerts)), 'updatedAt':now.isoformat(), 'complete':not failed}; save('datos.json',s); save('estado.json',s['status']); (ROOT/'index.html').write_text((ROOT/'plantilla.html').read_text(encoding='utf-8').replace('__SNAPSHOT__',json.dumps(s,ensure_ascii=False).replace('<','\\u003c')),encoding='utf-8')
