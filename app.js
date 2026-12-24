'use strict';
const $=s=>document.querySelector(s), fmt=n=>Number(n).toLocaleString('uk-UA',{maximumFractionDigits:5});
let data={}; const create=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e};
function table(id,rows){const tbody=$(id);tbody.replaceChildren();rows.forEach(row=>{let tr=create('tr');row.forEach(v=>tr.append(create('td',v)));tbody.append(tr)})}
table('#threats',[
['S','Оракул: підміна ідентичності','Підпис + роль','Компрометація ключа'],['T','Контракт: несанкціонована зміна','RBAC / перевірки','Помилка контракту'],['T','Сховище: зміна файлу','Перевірка хешу','Втрата доступності'],['R','API: заперечення дії','Журнал та id операції','Неповні логи'],['I','Дані: витік','Мінімізація, шифрування','Метадані'],['D','Оракул: відмова','Черга, повтори, timeout','Тривала недоступність'],['D','API: перевантаження','Ліміт, черга','Вичерпання ресурсів'],['E','Контракт: підвищення привілеїв','Розмежування ролей','Помилка адміністрування'],['T','ML: некоректні дані','Валідація, моніторинг','Зсув розподілу']]);
table('#comparison',[['Затримка','Див. графік; RAM','Див. графік; запис на диск'],['Вартість','Локальний CPU; EVM gas не виміряний','CPU, диск'],['Цілісність','Локальна перевірка зв’язків; можна перерахувати','Обмеження та журнал за потреби'],['Доступність','Втрата при перезапуску','Збереження на диску'],['Супровід','Код ланцюга','SQL / резервні копії'],['Довіра','Єдиний процес; не децентралізовано','Єдиний адміністратор'],['Приватність','Залежить від реалізації','Контроль доступу']]);
function plot(canvas,groups,unit){
 const w=Math.max(270,canvas.clientWidth),h=235,ratio=devicePixelRatio||1;canvas.width=w*ratio;canvas.height=h*ratio;const c=canvas.getContext('2d');c.scale(ratio,ratio);
 const pad={l:56,r:14,t:22,b:50},cw=w-pad.l-pad.r,ch=h-pad.t-pad.b;
 let max=Math.max(0,...groups.map(g=>g.mean+g.sd)),min=Math.min(0,...groups.map(g=>g.mean-g.sd));if(max===min)max=min+1;
 const y=v=>pad.t+(max-v)/(max-min)*ch; c.font='10px system-ui';c.textAlign='right';c.fillStyle='#b8aaa8';
 for(let i=0;i<=4;i++){const v=min+(max-min)*i/4,yy=y(v);c.strokeStyle='#392b2a';c.beginPath();c.moveTo(pad.l,yy);c.lineTo(w-pad.r,yy);c.stroke();c.fillText(fmt(v),pad.l-6,yy+3)}
 c.textAlign='left';c.fillText(unit,pad.l,10);const step=cw/groups.length;
 groups.forEach((g,i)=>{const x=pad.l+step*(i+.5),bw=Math.min(48,step*.55),base=y(0),top=y(g.mean);c.fillStyle=i%2?'#a9313c':'#e6b96a';c.fillRect(x-bw/2,Math.min(base,top),bw,Math.max(1,Math.abs(base-top)));c.strokeStyle='#f5eee8';c.lineWidth=1.3;c.beginPath();c.moveTo(x,y(g.mean-g.sd));c.lineTo(x,y(g.mean+g.sd));for(const v of [g.mean-g.sd,g.mean+g.sd]){c.moveTo(x-5,y(v));c.lineTo(x+5,y(v))}c.stroke();c.save();c.translate(x,h-pad.b+9);c.rotate(-.36);c.textAlign='right';c.fillStyle='#b8aaa8';c.fillText(g.label.slice(0,23),0,10);c.restore()});
}
function render(d){data=d;if(!d.charts){$('#status').textContent='Результатів немає. Запустіть серію.';return}
 $('#repeats').textContent=d.repeats;$('#count').textContent=d.charts.length;$('#observations').textContent=d.raw.length;$('#passes').textContent=d.security.filter(x=>x.pass).length+'/'+d.security.length;
 $('#status').textContent='Готово. Джерело: локальний еталон, синтетичні дані.';
 $('#ci').textContent='95% t-інтервал парної різниці logistic − baseline: '+fmt(d.ci.low)+'…'+fmt(d.ci.high)+' п.п. '+(d.ci.low>0?'На цій вибірці інтервал вище нуля.':'Інтервал не підтверджує позитивну різницю.');
 const list=$('#chart-list');list.replaceChildren();for(const ch of d.charts){let a=create('article');a.className='chart';a.append(create('h3',ch.title),create('p','Гіпотеза: '+ch.hypothesis));let c=create('canvas');c.setAttribute('aria-label',ch.title);a.append(c,create('p',ch.method),create('p','Критерій: '+ch.criterion),create('p',ch.groups.map(g=>g.label+': '+fmt(g.mean)+' ± '+fmt(g.sd)+' '+ch.unit).join(' • ')));list.append(a);plot(c,ch.groups,ch.unit);new ResizeObserver(()=>plot(c,ch.groups,ch.unit)).observe(c)}
 const tests=$('#tests');tests.replaceChildren();d.security.forEach(t=>{let e=create('div');e.className='test';e.append(create('span',t.test),create('b',t.pass?'PASS':'FAIL'));tests.append(e)});$('#limits').replaceChildren(...d.limitations.map(x=>create('li',x)));
}
async function request(path,opts){let r=await fetch(path,opts);if(!r.ok)throw Error('HTTP '+r.status);return r.json()}
$('#run').onclick=async()=>{let b=$('#run');b.disabled=true;$('#status').textContent='Виконуються 5 серій вимірювань…';try{render(await request('/api/run',{method:'POST'}))}catch(e){$('#status').textContent='Помилка: '+e.message}finally{b.disabled=false}};
function download(name,content,type){let a=create('a');let u=URL.createObjectURL(new Blob([content],{type}));a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
$('#export').onclick=()=>download('ember-results.json',JSON.stringify({benchmark:data,external:JSON.parse(localStorage.getItem('external')||'null'),notes:$('#notes').value},null,2),'application/json');
$('#csv').onclick=()=>{if(data.raw)download('raw.csv','\ufeffexperiment,group,repeat,value,unit\n'+data.raw.map(r=>[r.experiment,r.group,r.repeat,r.value,r.unit].map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\n'),'text/csv')};
$('#import').onchange=async e=>{try{let j=JSON.parse(await e.target.files[0].text());localStorage.setItem('external',JSON.stringify(j));$('#external-result').textContent=JSON.stringify(j,null,2)}catch(err){$('#external-result').textContent='Помилка JSON: '+err.message}};
$('#notes').value=localStorage.getItem('notes')||'';$('#saveNotes').onclick=()=>{localStorage.setItem('notes',$('#notes').value);$('#saveNotes').textContent='Збережено'};
if(localStorage.getItem('external'))$('#external-result').textContent=JSON.stringify(JSON.parse(localStorage.getItem('external')),null,2);
request('/api/results').then(render).catch(e=>$('#status').textContent='Запустіть server.py: '+e.message);
