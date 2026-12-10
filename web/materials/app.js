(() => {
  const r=RP;
  r.init('materials',{
    saved:{title:'Получить площадь из сервиса 1',fields:()=>r.recordFields('geometry_id','Готовые расчёты геометрии','Сервис материалов сам загружает комнаты и остекление, рассчитанные первым сервисом.')+r.materialFields(true),setup:form=>r.setupRecords(form,'/materials/geometry',(record,form)=>{const surface=form.elements.surface,isGlass=record.kind==='glass';surface.replaceChildren(...(isGlass?[['glass','Все стёкла']]:[['floor','Пол'],['walls','Стены'],['ceiling','Потолок']]).map(([v,t])=>new Option(t,v)));if(isGlass){form.elements.material_type.value='glass';form.elements.coverage_per_package.value=3;}else if(form.elements.material_type.value==='glass'){form.elements.material_type.value='laminate';form.elements.coverage_per_package.value=2.5;}}),build:v=>{if(!v.geometry_id)throw Error('В первом сервисе пока нет выбранного расчёта. Рассчитайте комнату или стекло и обновите список.');return {path:'/materials/from-saved',payload:{...r.material(v),geometry_id:v.geometry_id,surface:v.surface}};}},
    room:{title:'По размерам комнаты',fields:()=>r.roomFields()+r.materialFields(true),build:v=>({path:'/materials/from-room',payload:{...r.material(v),room:r.room(v),surface:v.surface}})},
    area:{title:'По готовой площади',fields:()=>r.section('Площадь',r.field('area','Площадь поверхности, м²',20,{min:0,max:1e12}))+r.materialFields(),build:v=>({path:'/materials/calculate',payload:{...r.material(v),area:r.number(v,'area')}})}
  });
})();
