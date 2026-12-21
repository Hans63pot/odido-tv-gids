import datetime as dt
import gzip
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

URLS = [
    'https://broadcastatlas.com/guide.xml.gz',
    'https://broadcastatlas.com/guide.xml',
]
OUT = Path('gids.json')
NAMES = {'npo1':'NPO 1','npo2':'NPO 2','npo3':'NPO 3','rtl4':'RTL 4','rtl5':'RTL 5','rtl7':'RTL 7','rtl8':'RTL 8','rtlz':'RTL Z','sbs6':'SBS 6','sbs9':'SBS 9','net5':'NET 5','veronica':'Veronica','vrt1':'VRT 1','een':'VRT 1','vrtcanvas':'VRT Canvas','canvas':'VRT Canvas','ketnet':'Ketnet','vtm':'VTM','vtm2':'VTM 2','vtm3':'VTM 3','vtm4':'VTM 4','play4':'Play4','play5':'Play5','play6':'Play6','comedycentral':'Comedy Central','mtv':'MTV','tlc':'TLC','nickelodeon':'Nickelodeon','discovery':'Discovery','nationalgeographic':'National Geographic','history':'History'}
BE = {'VRT 1','VRT Canvas','Ketnet','VTM','VTM 2','VTM 3','VTM 4','Play4','Play5','Play6'}
def norm(s):
    return re.sub('[^a-z0-9]', '', s.lower())
def channel(s):
    parts = re.split(r'[.\s_-]+',s)
    for part in [s, parts[0]]:
        k = norm(part)
        if k in NAMES: return NAMES[k]
    return None

def date(s):
    m = re.match(r'^(\d{14}|\d{12})(?:\s*([+-]\d{4}))?',s)
    if not m: return None
    raw = m.group(1)
    if len(raw)==12: raw += '00'
    t = dt.datetime.strptime(raw,'%Y%m%d%H%M%S')
    zone = m.group(2)
    if zone:
        sign = 1 if zone[0]=='+' else -1
        offset = sign*(int(zone[1:3])*60+int(zone[3:]))
        t = t.replace(tzinfo=dt.timezone(dt.timedelta(minutes=offset)))
    else: t=t.replace(tzinfo=dt.timezone.utc)
    return t.isoformat()

def run():
    errors=[]
    for url in URLS:
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'OdidoGuide/1.0'})
            with urllib.request.urlopen(req,timeout=90) as r: raw=r.read(35_000_000)
            if raw[:2]==b'\x1f\x8b': raw=gzip.decompress(raw)
            root=ET.fromstring(raw)
            names={}
            for c in root.findall('channel'):
                cid=c.get('id','')
                display=[x.text or '' for x in c.findall('display-name')]
                name=next((v for x in display+[cid] if (v:=channel(x))),None)
                if name: names[cid]=name
            entries=[]
            for p in root.findall('programme'):
                name=names.get(p.get('channel','')) or channel(p.get('channel',''))
                if not name: continue
                title=p.findtext('title','').strip()
                start=date(p.get('start','')); stop=date(p.get('stop',''))
                if title and start and stop:
                    entries.append({'name':name,'country':'BE' if name in BE else 'NL','title':title,'start':start,'end':stop,'desc':p.findtext('desc','')[:400]})
            if not entries: raise ValueError('Geen herkenbare zenders in feed')
            OUT.write_text(json.dumps({'updated':dt.datetime.now(dt.timezone.utc).isoformat(),'source':url,'items':entries},ensure_ascii=False,separators=(',',':')),encoding='utf8')
            print('Saved',len(entries),'programmes from',url)
            return
        except Exception as e: errors.append(f'{url}: {e}')
    raise RuntimeError('Geen bron bereikbaar; oude gids.json blijft behouden. '+'; '.join(errors))
if __name__=='__main__': run()
