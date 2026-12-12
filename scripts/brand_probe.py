import os; os.makedirs('out', exist_ok=True)
import json,re,time,sys,requests,collections
from concurrent.futures import ThreadPoolExecutor
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
BR={'Hasselblad':r'hasselblad','Contax':r'contax','Fujifilm':r'fuji(?:film)?\b','Ricoh':r'ricoh','Mamiya':r'mamiya','Rollei':r'rollei','Pentax':r'pentax','Konica':r'konica|hexar','Minolta':r'minolta','Zeiss':r'zeiss'}
RX={k:re.compile(v,re.I) for k,v in BR.items()}
USED=re.compile(r'used|occasion|gebraucht|pre-?owned|usato|gebruikt|second|vintage|ex-?demo|使用|中古',re.I)
ds=json.load(open('scripts/brand_domains.json'))
def probe(d):
    out={'domain':d,'status':None,'products':0,'brands':{},'used':{}}
    s=requests.Session(); s.headers['User-Agent']=UA
    allp=[]
    try:
        for pg in range(1,9):
            r=s.get(f'https://{d}/products.json',params={'limit':250,'page':pg},timeout=25)
            out['status']=r.status_code
            if r.status_code!=200: break
            try: ps=r.json().get('products')
            except Exception: out['status']='notjson'; break
            if ps is None: out['status']='nokey'; break
            if not ps: break
            allp+=ps; time.sleep(2)
            if len(ps)<250: break
    except Exception as e:
        out['status']='err:'+type(e).__name__
    out['products']=len(allp)
    for p in allp:
        t=(p.get('title') or '')+' '+(p.get('vendor') or '')
        if re.search(r'leica|leitz',t,re.I): continue
        avail=any(v.get('available') for v in p.get('variants',[]))
        if not avail: continue
        meta=t+' '+(p.get('product_type') or '')+' '+' '.join(p.get('tags') if isinstance(p.get('tags'),list) else [p.get('tags') or ''])
        for k,rx in RX.items():
            if rx.search(t):
                out['brands'][k]=out['brands'].get(k,0)+1
                if USED.search(meta): out['used'][k]=out['used'].get(k,0)+1
    return out
res=[]
with ThreadPoolExecutor(4) as ex:
    for o in ex.map(probe,ds):
        res.append(o)
        json.dump(res,open('out/brand_probe.json','w'),ensure_ascii=False)
print('done',len(res))
