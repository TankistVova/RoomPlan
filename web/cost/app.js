(() => {
  const r=RP;
  r.init('cost',{
    saved:{title:'Получить материалы из сервиса 2',fields:()=>r.recordFields('materials_id','Готовые расчёты материалов','Площадь и количество упаковок загружаются из второго сервиса. Здесь остаются только цены и расходы.')+r.pricingFields(),setup:form=>r.setupRecords(form,'/cost/materials'),build:v=>{if(!v.materials_id)throw Error('Сначала рассчитайте материалы во втором сервисе и обновите список.');return {path:'/cost/from-saved',payload:{...r.pricing(v),materials_id:v.materials_id}};}},
    area:{title:'Получить количество по площади',fields:()=>r.section('Площадь',r.field('area','Площадь поверхности, м²',20,{min:0,max:1e12}))+r.materialFields()+r.pricingFields(),build:v=>({path:'/cost/from-materials',payload:{...r.pricing(v),materials:{...r.material(v),area:r.number(v,'area')}}})},
    packages:{title:'Готовое количество',fields:()=>r.section('Материалы к покупке',r.field('packages','Упаковок / листов, шт.',9,{min:0,max:1e15,step:1}))+r.pricingFields(),build:v=>({path:'/cost/calculate',payload:{...r.pricing(v),packages:r.number(v,'packages')}})},
    room:{title:'По размерам комнаты',fields:()=>r.roomFields()+r.materialFields(true)+r.pricingFields(),build:v=>({path:'/cost/estimate',payload:{...r.pricing(v),materials:{...r.material(v),room:r.room(v),surface:v.surface}}})}
  });
})();
