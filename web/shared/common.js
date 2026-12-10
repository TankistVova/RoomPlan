/* Shared presentation helpers. Every frontend sends calculations only to its own server. */
window.RP = (() => {
  const $ = s => document.querySelector(s);
  const names = {geometry:'Геометрия и окна',materials:'Материалы',cost:'Стоимость'};
  const numbers = {geometry:'01',materials:'02',cost:'03'};
  const basePath = (window.ROOMPLAN_BASE_PATH || '').replace(/\/$/,'');
  const serviceHref = (key,index) => basePath ? `${location.origin}/${key}/` : `${location.protocol}//${location.hostname}:${8001+index}/`;
  const fmt = n => new Intl.NumberFormat('ru-RU',{maximumFractionDigits:2}).format(n);
  const field = (name,label,value=0,options={}) => `<label>${label}<input name="${name}" type="${options.type||'number'}" value="${value}" ${options.type==='text'?'':`step="${options.step||'any'}" ${options.min===undefined?'':`min="${options.min}"`} ${options.max===undefined?'':`max="${options.max}"`}`} ${options.optional?'':'required'}>${options.hint?`<small>${options.hint}</small>`:''}</label>`;
  const select = (name,label,items,value) => `<label>${label}<select name="${name}">${items.map(([v,t])=>`<option value="${v}" ${v===value?'selected':''}>${t}</option>`).join('')}</select></label>`;
  const section = (title,fields,hint='') => `<section class="card"><h2>${title}</h2>${hint?`<p class="hint">${hint}</p>`:''}<div class="fields">${fields}</div></section>`;
  const roomFields = () => section('Размеры комнаты',field('length','Длина, м',5,{min:.01,max:10000})+field('width','Ширина, м',4,{min:.01,max:10000})+field('height','Высота, м',2.7,{min:.01,max:1000})+field('openings_area','Окна и двери, м²',0,{min:0,hint:'Площадь проёмов вычитается только из стен'}));
  const surfaceFields = () => select('surface','Поверхность',[['floor','Пол'],['walls','Стены'],['ceiling','Потолок']],'floor');
  const materialFields = (surface=false) => section('Параметры материала',select('material_type','Материал',[['laminate','Ламинат'],['tile','Плитка'],['wallpaper','Обои'],['paint','Краска'],['glass','Листовое стекло']],'laminate')+(surface?surfaceFields():'')+field('coverage_per_package','Покрытие упаковки / листа, м²',2.5,{min:.0001,max:1e6})+field('waste_percent','Запас, %',10,{min:0,max:100}),'Покрытие и запас уточняйте по данным производителя. Для стекла расчёт по площади не заменяет раскрой.');
  const pricingFields = (glass=false) => section('Цена и расходы',field('price_per_package',glass?'Цена листа стекла, ₽':'Цена упаковки / листа, ₽',1200,{min:0,max:1e12})+field('discount_percent','Скидка на материал, %',5,{min:0,max:100})+field('labor_cost','Работы, ₽',0,{min:0,max:1e12})+field('delivery_cost','Доставка, ₽',0,{min:0,max:1e12})+field('budget','Бюджет, ₽','',{optional:true,min:0,max:1e15,hint:'Необязательно'}));
  const glassFields = () => section('Остекление',field('glass_width','Ширина стеклянной части, м',1,{min:.01,max:100})+field('glass_height','Высота стеклянной части, м',1.5,{min:.01,max:100})+field('glass_count','Одинаковых окон, шт.',2,{min:1,max:10000,step:1})+field('panes','Стёкол в каждом окне, шт.',2,{min:1,max:10,step:1})+field('thickness_mm','Толщина одного стекла, мм',4,{min:.1,max:100})+field('density_kg_m3','Плотность стекла, кг/м³',2500,{min:1,max:30000}),'Указывайте размер стекла без рамы. Для разных размеров используйте отдельные расчёты. Плотность можно уточнить для своего материала.');
  const values = form => Object.fromEntries([...form.elements].filter(e=>e.name&&!e.disabled).map(e=>[e.name,e.value]));
  const number = (v,k) => Number(v[k]);
  const room = v => Object.fromEntries(['length','width','height','openings_area'].map(k=>[k,number(v,k)]));
  const material = v => ({material_type:v.material_type,coverage_per_package:number(v,'coverage_per_package'),waste_percent:number(v,'waste_percent')});
  const pricing = v => ({...Object.fromEntries(['price_per_package','discount_percent','labor_cost','delivery_cost'].map(k=>[k,number(v,k)])),budget:v.budget===''?null:number(v,'budget')});
  const glass = v => ({windows:[{width:number(v,'glass_width'),height:number(v,'glass_height'),count:number(v,'glass_count'),panes:number(v,'panes'),thickness_mm:number(v,'thickness_mm')}],density_kg_m3:number(v,'density_kg_m3')});
  const recordFields = (name,title,hint) => `<section class="card"><h2>${title}</h2><p class="hint">${hint}</p><label>Готовый расчёт<select name="${name}" id="source-record" required><option value="">Загружаем расчёты…</option></select></label><p id="source-status" class="hint" aria-live="polite"></p><div id="source-preview" class="hint"></div><button type="button" class="quiet" id="refresh-records">Обновить список</button></section>`;
  function setupRecords(form,path,selected){
    const select=$('#source-record'),status=$('#source-status'),preview=$('#source-preview'),button=$('#refresh-records');
    let generation=0;
    async function detail(){
      const job=++generation;preview.textContent='';select.dispatchEvent(new Event('input',{bubbles:true}));
      if(!select.value)return;
      status.textContent='Получаем данные из сервиса…';
      try{const record=await request(path+'/'+encodeURIComponent(select.value),undefined,AbortSignal.timeout(10000));if(job!==generation||!document.contains(select))return;
        const result=record.result||record.cost;
        preview.textContent=record.title||record.source_title||'';
        if(result){preview.textContent+=' · '+('floor_area'in result?`пол ${fmt(result.floor_area)} м²; стены ${fmt(result.walls_area)} м²`:'glass_area'in result?`все стёкла ${fmt(result.glass_area)} м²`:'total'in result?`итого ${fmt(result.total)} ₽`:`${fmt(result.area)} м² → ${fmt(result.packages)} упаковок / листов`);}
        status.textContent='Данные получены автоматически. Повторно вводить их не нужно.';selected?.(record,form);
      }catch(e){if(job!==generation||!document.contains(select))return;select.value='';status.textContent=e.message;}
    }
    async function load(preferred){
      const job=++generation;button.disabled=true;status.textContent='Запрашиваем список у другого сервиса…';preview.textContent='';select.replaceChildren(new Option('Загружаем…',''));select.dispatchEvent(new Event('input',{bubbles:true}));
      try{const data=await request(path,undefined,AbortSignal.timeout(10000));if(job!==generation||!document.contains(select))return;const records=data.records||[];select.replaceChildren();
        if(!records.length){select.add(new Option('Готовых расчётов пока нет',''));status.textContent='Сначала выполните расчёт в предыдущем сервисе, затем нажмите «Обновить список».';return;}
        records.forEach(record=>select.add(new Option(record.title+' · '+new Date(record.created_at).toLocaleString('ru-RU'),record.id)));
        if(preferred&&records.some(x=>x.id===preferred))select.value=preferred;
        await detail();
      }catch(e){if(job!==generation||!document.contains(select))return;select.replaceChildren(new Option('Не удалось получить расчёты',''));status.textContent=e.message;}
      finally{if(document.contains(button))button.disabled=false;}
    }
    form.restoreRecord=async values=>{const id=values[select.name];if(!id)return;if(![...select.options].some(x=>x.value===id))select.add(new Option('Сохранённый источник',id));select.value=id;await detail();};
    select.onchange=detail;button.onclick=()=>load(select.value);return load();
  }
  async function request(path,payload,signal){
    let response;
    try {response=await fetch(basePath+path,{method:payload===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:payload===undefined?undefined:JSON.stringify(payload),signal});}
    catch(e){if(e.name==='AbortError')throw e;throw Error('Не удалось связаться со своим сервисом. Проверьте, что он запущен.');}
    let data;try{data=await response.json();}catch{throw Error('Сервис вернул некорректный ответ.');}
    if(!response.ok){const detail=data.detail;const message=x=>x.type==='value_error'?x.msg.replace(/^Value error, /,''):({greater_than:'Значение должно быть больше '+x.ctx?.gt,greater_than_equal:'Значение должно быть не меньше '+x.ctx?.ge,less_than_equal:'Значение должно быть не больше '+x.ctx?.le,int_from_float:'Введите целое количество',missing:'Заполните обязательные поля',finite_number:'Введите конечное число'}[x.type]||'Проверьте введённые параметры');throw Error(Array.isArray(detail)?detail.map(message).join('; '):detail||'Ошибка расчёта');}
    return data;
  }
  function render(data){
    const root=$('#result');root.replaceChildren();
    const row=(label,value)=>{const div=document.createElement('div');div.className='row';const a=document.createElement('span'),b=document.createElement('strong');a.textContent=label;b.textContent=value;div.append(a,b);root.append(div);};
    const group=title=>{const h=document.createElement('h3');h.textContent=title;root.append(h);};
    const note=text=>{if(!text)return;const p=document.createElement('p');p.className='hint';p.textContent=text;root.append(p);};
    const geo=data.geometry??('floor_area'in data?data:null), m=data.materials??('packages'in data&&!('total'in data)?data:null), c=data.cost??('total'in data?data:null), g=data.glass??('glazing_area'in data?data:null);
    if(geo){group('Геометрия');for(const [k,t,u]of [['floor_area','Пол','м²'],['ceiling_area','Потолок','м²'],['walls_area','Стены без проёмов','м²'],['perimeter','Периметр','м']])row(t,fmt(geo[k])+' '+u);}
    if(g){group('Остекление');row('Площадь остекления',fmt(g.glazing_area)+' м²');row('Площадь всех стёкол',fmt(g.glass_area)+' м²');row('Объём стекла',new Intl.NumberFormat('ru-RU',{maximumSignificantDigits:6}).format(g.glass_volume)+' м³');row('Ориентировочная масса',fmt(g.glass_mass_kg)+' кг');}
    if(data.weather){group('Температура и тепло');row('На улице',fmt(data.weather.temperature)+' °C');row('В помещении',fmt(data.indoor_temperature)+' °C');row('Теплопотери',fmt(data.heat_loss_w)+' Вт');if(data.heat_gain_w>0)row('Теплоприток снаружи',fmt(data.heat_gain_w)+' Вт');row('Источник',{'manual':'Ручной ввод','manual-fallback':'Резервный ручной ввод','open-meteo':'Open-Meteo'}[data.weather.source]);if(data.weather.observed_at)row('Время данных',data.weather.observed_at.replace('T',' ')+' '+(data.weather.timezone||''));if(data.weather.cached)note('Ответ Open-Meteo из кэша (не более 10 минут).');note(data.weather.warning);note(data.formula);}
    if(m){group('Материалы');row('Исходная площадь',fmt(m.area)+' м²');row('Площадь с запасом',fmt(m.required_area)+' м²');row('К покупке',fmt(m.packages)+(m.material_type==='glass'?' лист.':' уп.'));row('Покрытие покупки',fmt(m.purchased_area)+' м²');row('Сверх исходной площади',fmt(m.leftover_area)+' м²');}
    if(c){group('Стоимость');for(const[k,t]of [['materials_before_discount','До скидки'],['discount_amount','Скидка'],['materials_cost','Материал'],['labor_cost','Работы'],['delivery_cost','Доставка']])row(t,fmt(c[k])+' ₽');const total=document.createElement('div');total.className='total';total.textContent='Итого';const strong=document.createElement('strong');strong.textContent=fmt(c.total)+' ₽';total.append(strong);root.append(total);if(c.budget!==null){const p=document.createElement('p');p.className='budget'+(c.within_budget?'':' over');p.textContent=(c.within_budget?'Остаток бюджета: ':'Превышение: ')+fmt(Math.abs(c.budget_remaining))+' ₽';root.append(p);}}
    note(data.note);
    if(data.source_title)note('Источник: '+data.source_title);
    if(data.record_id||geo?.record_id||m?.record_id||c?.record_id||g?.record_id)note('Расчёт сохранён на сервере и доступен другим сервисам.');
    if(data.trace?.length){const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent='Как получен результат';details.append(summary);for(const text of data.trace){const p=document.createElement('p');p.className='hint';p.textContent=text;details.append(p);}root.append(details);}
  }
  function init(service,modes){
    document.body.dataset.service=service;
    $('#shell').innerHTML=`<header><a class="brand" href="${basePath||''}/">▧ RoomPlan</a><nav aria-label="Сервисы">${Object.entries(names).map(([key,label],i)=>`<a class="${key===service?'active':''}" href="${serviceHref(key,i)}">${numbers[key]} ${label}</a>`).join('')}</nav></header><main><section class="intro"><div><p class="eyebrow">СЕРВИС ${numbers[service]} / ROOMPLAN</p><h1>${names[service]}</h1><p class="subtitle">${{geometry:'От размеров комнаты до оценки остекления.',materials:'Понятный план покупки с учётом запаса.',cost:'Все расходы на ремонт в одной смете.'}[service]}</p></div><span class="service-number" aria-hidden="true">${numbers[service]}</span></section><nav class="modes" aria-label="Способ расчёта">${Object.entries(modes).map(([key,m])=>`<button type="button" data-mode="${key}" aria-pressed="false">${m.title}</button>`).join('')}</nav><div class="layout"><div><form id="calculator"><div id="fields"></div><button class="primary" id="calculate" type="submit">Рассчитать ↗</button></form><p id="error" role="alert" hidden></p></div><aside><section class="card result"><p class="eyebrow">ВАШ РЕЗУЛЬТАТ</p><h2 id="result-title">Готово к расчёту</h2><div id="result" aria-live="polite">Введите параметры и нажмите «Рассчитать».</div><div class="result-actions" hidden><button class="quiet" id="save">Сохранить</button><button class="quiet" id="export">Скачать JSON ↓</button></div></section><p class="hint">Предварительный расчёт для планирования ремонта. Параметры расхода и материалов уточняйте у производителя.</p><p id="health" class="hint">Проверяем сервис…</p></aside></div><section class="card history"><h2>История этого сервиса</h2><p class="hint">Последние 30 сохранённых расчётов в этом браузере.</p><div id="history-list"></div><button class="quiet" id="clear-history">Очистить историю</button></section><footer><span>RoomPlan · Три самостоятельных сервиса</span><a href="${basePath}/docs" target="_blank" rel="noopener">Документация API ↗</a>${service==='geometry'?'<a href="https://open-meteo.com/" target="_blank" rel="noopener">Погодные данные: Open-Meteo · CC BY 4.0</a>':''}</footer></main>`;
    const form=$('#calculator'),key='roomplan.v2.'+service;
    let mode, current=null, serial=0, navigation=0, controller;
    const error=text=>{$('#error').textContent=text;$('#error').hidden=!text;};
    function invalidate(){serial++;controller?.abort();controller=null;current=null;$('.result-actions').hidden=true;$('#calculate').disabled=false;$('#calculate').textContent='Рассчитать ↗';$('#result-title').textContent='Параметры изменены';$('#result').textContent='Повторите расчёт для обновления результата.';error('');}
    function setMode(next){navigation++;invalidate();delete form.restoreRecord;mode=next;document.querySelectorAll('[data-mode]').forEach(b=>{b.classList.toggle('active',b.dataset.mode===mode);b.setAttribute('aria-pressed',String(b.dataset.mode===mode));});$('#fields').innerHTML=modes[mode].fields();$('#result-title').textContent='Готово к расчёту';$('#result').textContent='Введите параметры и нажмите «Рассчитать».';return modes[mode].setup?.(form);}
    document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
    form.addEventListener('input',invalidate);
    form.addEventListener('change',e=>{invalidate();if(e.target.name==='material_type'){const presets={laminate:[2.5,10,'floor'],tile:[1.5,10,'floor'],wallpaper:[5,15,'walls'],paint:[10,10,'walls'],glass:[3,10,'floor']};const [cover,waste,surface]=presets[e.target.value];form.elements.coverage_per_package.value=cover;form.elements.waste_percent.value=waste;if(form.elements.surface&&[...form.elements.surface.options].some(x=>x.value===surface))form.elements.surface.value=surface;}});
    form.onsubmit=async e=>{e.preventDefault();error('');const job=++serial;controller?.abort();controller=new AbortController();const timer=setTimeout(()=>controller?.abort(),35000);const input=values(form),selected=mode;$('#calculate').disabled=true;$('#calculate').textContent='Считаем…';try{const {path,payload}=modes[selected].build(input);const result=await request(path,payload,controller.signal);if(job!==serial)return;current={mode:selected,values:input,result,date:new Date().toISOString()};render(result);$('#result-title').textContent='Расчёт готов';$('.result-actions').hidden=false;}catch(e){if(job!==serial)return;current=null;$('.result-actions').hidden=true;$('#result-title').textContent='Расчёт не выполнен';$('#result').textContent='Проверьте параметры и повторите запрос.';error(e.name==='AbortError'?'Превышено время ожидания. Повторите запрос.':e.message);}finally{clearTimeout(timer);if(job===serial){$('#calculate').disabled=false;$('#calculate').textContent='Рассчитать ↗';}}};
    const history=()=>{try{const a=JSON.parse(localStorage.getItem(key)||'[]');return Array.isArray(a)?a.filter(x=>x&&x.result&&x.values&&modes[x.mode]):[];}catch{return [];}};
    function refresh(){const list=$('#history-list');list.replaceChildren();const saved=history();if(!saved.length)list.textContent='Пока нет сохранённых расчётов.';saved.forEach(entry=>{const b=document.createElement('button');b.className='quiet';b.textContent=modes[entry.mode].title+' · '+new Date(entry.date).toLocaleString('ru-RU');b.onclick=async()=>{const setup=setMode(entry.mode),nav=navigation;await setup;if(nav!==navigation)return;await form.restoreRecord?.(entry.values);if(nav!==navigation)return;modes[mode].restore?.(form,entry.values);for(const[k,v]of Object.entries(entry.values)){const el=form.elements.namedItem(k);if(el)el.value=v;}current=entry;render(entry.result);$('#result-title').textContent='Сохранённый расчёт';$('.result-actions').hidden=false;};list.append(b);});}
    $('#save').onclick=()=>{if(!current)return;try{localStorage.setItem(key,JSON.stringify([current,...history()].slice(0,30)));refresh();$('#save').textContent='Сохранено ✓';setTimeout(()=>$('#save').textContent='Сохранить',2000);}catch{error('Не удалось сохранить в браузере. Скачайте JSON.');}};
    $('#export').onclick=()=>{if(!current)return;const url=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`RoomPlan-${service}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
    $('#clear-history').onclick=()=>{try{localStorage.removeItem(key);refresh();}catch{error('Браузер не разрешает очистить историю.');}};
    setMode(Object.keys(modes)[0]);refresh();
    async function health(){try{const r=await request('/health');$('#health').textContent=r.status==='ok'?'● Сервис работает':'Сервис не готов';}catch{$('#health').textContent='○ Свой сервис недоступен';}}
    health();setInterval(health,20000);
  }
  return {$,fmt,field,select,section,roomFields,surfaceFields,materialFields,pricingFields,glassFields,room,material,pricing,glass,number,request,init,recordFields,setupRecords};
})();
