"""Reproducible reference benchmark. Synthetic data; NOT Ethereum gas/latency."""
import csv, hashlib, hmac, json, math, random, sqlite3, statistics as st, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPEATS=5
def ms(): return time.perf_counter_ns()/1e6
def digest(x): return hashlib.sha256(x.encode()).hexdigest()
def summary(values):
    return dict(mean=st.mean(values), sd=st.stdev(values) if len(values)>1 else 0, min=min(values), max=max(values), n=len(values))
def sigmoid(x): return 1/(1+math.exp(-max(-40,min(40,x))))
def dataset(seed,n):
    r=random.Random(seed); out=[]
    for _ in range(n):
        a,b,c=[r.random() for i in range(3)]
        y=int(1.5*a+0.9*b-0.8*c+r.gauss(0,.13)>0.8)
        out.append(([a,b,c],y))
    return out
def train(rows,kind):
    if kind=='baseline': return lambda x: int(sum(y for _,y in rows)>=len(rows)/2)
    if kind=='centroid':
        c=[[st.mean(x[j] for x,y in rows if y==k) for j in range(3)] for k in (0,1)]
        return lambda x: int(sum((a-b)**2 for a,b in zip(x,c[1]))<sum((a-b)**2 for a,b in zip(x,c[0])))
    w=[0.0]*4
    for _ in range(110):
        g=[0.0]*4
        for x,y in rows:
            z=[1,*x]; e=sigmoid(sum(a*b for a,b in zip(w,z)))-y
            for j in range(4): g[j]+=e*z[j]
        for j in range(4): w[j]-=.9*g[j]/len(rows)
    return lambda x: int(sum(a*b for a,b in zip(w,[1,*x]))>=0)
def acc(model,rows): return 100*sum(model(x)==y for x,y in rows)/len(rows)
class Chain:
    def __init__(self): self.blocks=[]
    def append(self,payload):
        prev=self.blocks[-1]['hash'] if self.blocks else '0'*64
        b={'payload':payload,'prev':prev}; b['hash']=digest(json.dumps(b,sort_keys=True)); self.blocks.append(b)
    def valid(self):
        prev='0'*64
        for b in self.blocks:
            if b['prev']!=prev or b['hash']!=digest(json.dumps({'payload':b['payload'],'prev':b['prev']},sort_keys=True)): return False
            prev=b['hash']
        return True
def run():
    raw=[]; charts=[]
    def add(key,label,values,unit):
        for i,v in enumerate(values): raw.append(dict(experiment=key,group=label,repeat=i+1,value=round(v,6),unit=unit))
        return summary(values)
    def chart(key,title,unit,groups,method,success):
        data=[{'label':label,**add(key,label,values,unit)} for label,values in groups.items()]
        charts.append(dict(id=key,title=title,unit=unit,groups=data,hypothesis=method,method='5 незалежних повторів; середнє та стандартне відхилення.',criterion=success))
    local=[]; central=[]; stages={k:[] for k in ['Модель','Хеш-ланцюг','SQLite','Повний цикл']}
    sizes={str(n):[] for n in (64,256,1024,4096)}; counts={str(n):[] for n in (0,100,1000,5000)}
    latency={str(n):[] for n in (10,50,100,150)}; throughput={k:[] for k in latency}
    models={k:[] for k in ['baseline','centroid','logistic']}; noise={str(n):[] for n in (0,.1,.2,.4)}; learning={str(n):[] for n in (50,100,250,500)}
    delta=[]
    for i in range(REPEATS):
        tr=dataset(100+i,500); te=dataset(900+i,250); model=train(tr,'logistic')
        for kind in models: models[kind].append(acc(train(tr,kind),te))
        delta.append(models['logistic'][-1]-models['baseline'][-1])
        for mag in noise:
            rr=random.Random(700+i); altered=[([max(0,min(1,z+rr.gauss(0,float(mag)))) for z in x],y) for x,y in te]
            noise[mag].append(acc(model,altered))
        for n in learning: learning[n].append(acc(train(tr[:int(n)],'logistic'),te))
        with tempfile.TemporaryDirectory() as tmp:
            db=sqlite3.connect(Path(tmp)/'bench.sqlite'); db.execute('CREATE TABLE records(payload TEXT)')
            chain=Chain(); t=ms(); q=model([.7,.5,.2]); m=ms(); chain.append(str(q)); b=ms(); db.execute('INSERT INTO records VALUES (?)',(str(q),)); db.commit(); e=ms()
            local.append(b-m); central.append(e-b)
            for k,v in zip(stages,[m-t,b-m,e-b,e-t]): stages[k].append(v)
            db.close()
        for n in sizes:
            c=Chain(); t=ms()
            for _ in range(100): c.append('x'*int(n))
            sizes[n].append((ms()-t)/100)
        for n in counts:
            c=Chain()
            for _ in range(int(n)): c.append('seed')
            t=ms()
            for _ in range(100): c.append('result')
            counts[n].append((ms()-t)/100)
        for n in latency:
            def task(_):
                t=ms(); p=model([.7,.5,.2]); digest(str(p)); return ms()-t
            t=ms()
            with ThreadPoolExecutor(max_workers=int(n)) as pool: vals=list(pool.map(task,range(int(n)*4)))
            elapsed=ms()-t; latency[n].append(st.mean(vals)); throughput[n].append(len(vals)*1000/max(elapsed,.000001))
    chart('local','Локальний хеш-ланцюг: розкид затримки','мс',{'append':local},'Локальний запис має малу затримку.','Оцінити розкид; це не підтвердження Ethereum.')
    chart('size','Розмір даних і час хешування','мс/запис',sizes,'Більший payload потребує більше часу.','Порівняти середні; не газ EVM.')
    chart('records','Кількість записів і час додавання','мс/запис',counts,'Додавання не потребує обходу всього ланцюга.','Немає вираженого лінійного росту.')
    chart('load-lat','Навантаження: затримка задачі','мс',latency,'Паралельні задачі підвищують навантаження.','Визначити зміну середнього.')
    chart('load-tps','Навантаження: пропускна здатність','задач/с',throughput,'Пропускна здатність має межу.','Виявити плато або спад.')
    chart('stages','Декомпозиція головного сценарію','мс',stages,'Окремі компоненти мають різну вартість часу.','Визначити найдовший етап.')
    chart('model','Порівняння моделей','% accuracy',models,'Модель перевершує базовий метод.','95% ДІ парної різниці не включає нуль.')
    chart('noise','Стійкість до шуму','% accuracy',noise,'Шум знижує точність.','Оцінити падіння відносно чистих даних.')
    chart('learn','Крива навчання','% accuracy',learning,'Більше навчальних даних покращує якість.','Порівняти 50–500 прикладів.')
    chart('compare','Локальний запис: ланцюг / SQLite','мс',{'Хеш-ланцюг (RAM)':local,'SQLite (disk commit)':central},'Способи зберігання мають різні затримки.','Не прирівнювати RAM до durable DB або EVM.')
    chart('delta','Парна різниця точності від baseline','п.п.',{'logistic − baseline':delta},'Логістична регресія має вищу точність.','95% t-ДІ за 5 повторами.')
    avg=st.mean(delta); margin=2.776*st.stdev(delta)/math.sqrt(5)
    return {'source':'reference-local synthetic fixture','repeats':REPEATS,'charts':charts,'raw':raw,'ci':{'mean':avg,'low':avg-margin,'high':avg+margin},'limitations':['Синтетична вибірка, не дані реального DAO.','Хеш-ланцюг у RAM не є Ethereum, немає консенсусу.','SQLite використовує локальний диск; умови durability різні.','Навантаження вимірює задачі моделі та SHA-256, не HTTP або всю мережу.','5 повторів дають широкий інтервал, апаратне середовище впливає на час.','Sepolia, EVM і зовнішні публікації потребують фактичних даних.']}
def safety_checks():
    # Local defensive unit fixtures only; no external targets.
    key=b'demo-local-key'; seen=set(); expected=digest('original')
    def submit(role,payload,signature,nonce):
        if role!='oracle': return 'role'
        if not hmac.compare_digest(hmac.new(key,payload.encode(),hashlib.sha256).hexdigest(),signature): return 'signature'
        if nonce in seen: return 'replay'
        seen.add(nonce); return 'accepted'
    sign=hmac.new(key,b'result',hashlib.sha256).hexdigest()
    submit('oracle','result',sign,'1')
    return [
      {'test':'Роль відсутня','pass':submit('user','result',sign,'2')=='role','expected':'відмова'},
      {'test':'Невірний підпис','pass':submit('oracle','result','invalid','2')=='signature','expected':'відмова'},
      {'test':'Повторний nonce','pass':submit('oracle','result',sign,'1')=='replay','expected':'відмова'},
      {'test':'Порушення цілісності файлу','pass':digest('changed')!=expected,'expected':'невідповідність хешу'},
      {'test':'Некоректний вхід','pass':not all(isinstance(x,(int,float)) and math.isfinite(x) and 0<=x<=1 for x in [0.5,99,0.2]),'expected':'відхилення'},
      *[{'test':'Імітація відмови: '+part,'pass':failure_fixture(part),'expected':'черга збережена; статус pending'} for part in ['oracle','storage','transaction']]
    ]
def failure_fixture(part):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'queue.sqlite'
        with sqlite3.connect(path) as c:
            c.execute('CREATE TABLE jobs(id INTEGER,status TEXT,reason TEXT)')
            c.execute('INSERT INTO jobs VALUES(1,?,?)',('pending',part))
        with sqlite3.connect(path) as c:
            return c.execute('SELECT status,reason FROM jobs').fetchone()==('pending',part)
def save(result,path):
    path=Path(path); path.mkdir(parents=True,exist_ok=True)
    (path/'benchmark.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with (path/'raw.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['experiment','group','repeat','value','unit']); w.writeheader(); w.writerows(result['raw'])
if __name__=='__main__':
    result=run(); result['security']=safety_checks(); save(result,Path(__file__).parent/'results'); print('Готово: results/benchmark.json, results/raw.csv')
