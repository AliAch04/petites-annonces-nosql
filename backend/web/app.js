const $ = id => document.getElementById(id);
const form = $('search'), fields = form.elements;
const labels = {category:'Catégorie', city:'Ville', brand:'Marque', fuel:'Carburant',
  transmission:'Boîte', year:'Année', storage_gb:'Stockage (Go)', condition:'État',
  material:'Matière', furniture_type:'Meuble', sector:'Secteur', contract_type:'Contrat',
  remote:'Télétravail', voitures:'Voitures', telephones:'Téléphones', emploi:'Emploi',
  meubles:'Meubles', true:'Oui', false:'Non'};
for (const city of ['Agadir','Casablanca','Fès','Marrakech','Meknès','Oujda','Rabat','Tanger'])
  fields.city.add(new Option(city,city));
let comparing = false, selected = {}, version = 0;
function node(tag,text='',style=''){
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = style;
  return el;
}
function button(text, action, style=''){
  const el = node('button',text,style);
  el.onclick = action;
  return el;
}
function highlighted(tag, row, key){
  const el = node(tag);
  const fragment = row.highlight?.[key]?.[0];
  if (!fragment) el.textContent = row[key];
  else fragment.split(/(<mark>.*?<\/mark>)/gs).forEach(part => {
    el.append(part.startsWith('<mark>') ? node('mark',part.slice(6,-7)) : document.createTextNode(part));
  });
  return el;
}
function card(row){
  const item = node('article'), meta = node('div','','line');
  const dist = Number.isFinite(row.distance_m) ? ' · '+(row.distance_m/1000).toFixed(1)+' km' : '';
  meta.append(node('span', labels[row.category] || row.category,'tag'), node('span',row.city+dist));
  item.append(meta, highlighted('h2',row,'title'), highlighted('p',row,'description'),
    node('strong',Number(row.price).toLocaleString('fr-FR')+' DH','price'));
  const details = node('details');
  details.append(node('summary','Détails'),node('p',row.description),node('p',Object.entries(row.attributes||{})
    .map(([k,v]) => (labels[k] || k)+' · '+(labels[v] || v)).join('\n')));
  item.append(details);
  return item;
}
function facets(data){
  const root = $('facets');
  root.replaceChildren();
  for (const [key,value] of Object.entries(selected)){
    root.append(button(labels[key]+' · '+(labels[value]||value)+' ×',()=>{
      delete selected[key]; run();
    },'selected'));
  }
  for (const [key,buckets] of Object.entries(data)){
    if (!buckets.length || selected[key] || (fields[key] && fields[key].value)) continue;
    root.append(node('h3',labels[key]));
    for (const {value,count} of buckets){
      const b = button(labels[value] || value,()=>{
        if (key==='category' || key==='city'){
          if (key==='category') selected={};
          if (![...fields[key].options].some(o=>o.value===value)) fields[key].add(new Option(value,value));
          fields[key].value=value;
        } else selected[key]=value;
        run();
      },'bucket');
      b.append(node('span',count));
      root.append(b);
    }
  }
}
async function request(engine,params){
  const res = await fetch('/api/search/'+engine+'?'+params);
  if (!res.ok){
    const err = await res.json().catch(()=>({}));
    throw Error(typeof err.detail==='string' ? err.detail : 'Erreur '+res.status+' · Vérifiez les filtres et la connexion.');
  }
  return res.json();
}
function panel(name,outcome){
  const col=node('section','','panel');
  col.append(node('h2',name));
  if (outcome.status==='rejected'){
    col.append(node('p',outcome.reason.message));
    return col;
  }
  const data=outcome.value, score=node('strong');
  col.append(node('p',data.elapsed_ms+' ms · '+data.count+' résultat(s) affiché(s)'),score);
  function update(){
    score.textContent='Précision à 5 · '+col.querySelectorAll(':checked').length*20+' %';
  }
  for (const row of data.results){
    const el=card(row), label=node('label'), check=node('input');
    check.type='checkbox';
    check.onchange=update;
    label.append(check,' Pertinente');
    el.append(label);
    col.append(el);
  }
  update();
  return col;
}
async function run(page=1){
  const id=++version, p=new URLSearchParams();
  for (const [k,v] of new FormData(form)) if (v.trim()) p.set(k,v.trim());
  const root=$('results'), status=$('status');
  root.replaceChildren();
  $('pages').replaceChildren();
  $('facets').replaceChildren();
  status.textContent='Recherche…';
  try {
    if (p.has('lon')!==p.has('lat') || (p.has('radius_km') && !p.has('lon')))
      throw Error('Indiquez latitude et longitude pour le rayon.');
    if (p.has('min_price') && p.has('max_price') && +p.get('min_price')>+p.get('max_price'))
      throw Error('Le minimum dépasse le maximum.');
    if (comparing){
      p.set('limit',5);
      const other=new URLSearchParams(p);
      if (p.has('radius_km')) other.set('sort','distance');
      const pair=await Promise.allSettled([request('mongo',p),request('es',other)]);
      if (id!==version) return;
      status.textContent='Comparaison des cinq premiers résultats';
      root.append(panel('MongoDB',pair[0]),panel('Elasticsearch',pair[1]));
      return;
    }
    for (const [k,v] of Object.entries(selected)) p.append('facet',k+':'+v);
    p.set('sort',$('order').value);
    p.set('limit',10);
    p.set('page',page);
    p.set('with_facets','true');
    const data=await request('es',p);
    if (id!==version) return;
    status.textContent=data.total.toLocaleString('fr-FR')+' annonces · '+data.elapsed_ms+' ms';
    facets(data.facets);
    root.append(...data.results.map(card));
    if (!data.total) root.append(node('p','Aucun résultat. Essayez de retirer un filtre.'));
    if (data.total>10){
      const prev=button('← Retour',()=>run(page-1)), next=button('Suite →',()=>run(page+1));
      prev.disabled=page===1;
      next.disabled=page*10>=Math.min(10000,data.total);
      $('pages').append(prev,node('span','Page '+page+' / '+Math.min(1000,Math.ceil(data.total/10))),next);
      if (data.total>10000) $('pages').append(node('span','Affinez pour explorer au-delà de 10 000 résultats.'));
    }
  } catch(err){
    if (id===version){
      status.textContent=err.message;
      if (!comparing) facets({});
    }
  }
}
function mode(compare){
  comparing=compare;
  $('heading').textContent=compare?'MongoDB ou Elasticsearch ?':'Que cherchez-vous ?';
  $('order').hidden=compare;
  $('hint').hidden=!compare;
  $('browse').setAttribute('aria-pressed',String(!compare));
  $('compare').setAttribute('aria-pressed',String(compare));
  selected={};
  run();
}
$('browse').onclick=()=>mode(false);
$('compare').onclick=()=>mode(true);
form.onsubmit=e=>{e.preventDefault();run();};
fields.category.onchange=()=>{selected={};run();};
fields.city.onchange=$('order').onchange=()=>run();
$('clear').onclick=()=>{form.reset();selected={};$('order').value='relevance';run();};
$('gps').onclick=()=>{
  const fail=()=>{$('status').textContent='Position indisponible. Saisissez les coordonnées.';};
  if (!navigator.geolocation) return fail();
  navigator.geolocation.getCurrentPosition(({coords})=>{
    fields.lat.value=coords.latitude;
    fields.lon.value=coords.longitude;
    fields.radius_km.value ||= 20;
    run();
  },fail,{timeout:8000});
};
run();
