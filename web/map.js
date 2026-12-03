/* Presentation only. Python owns catalog validation, matching and random selection. */
'use strict';
const $ = id => document.getElementById(id);
const emptyGeo = () => ({type: 'FeatureCollection', features: []});
const state = {map: null, ready: false, data: null, rows: [], geojson: emptyGeo(), selected: null,
  origin: null, marker: null, filtersActive: false, locationVersion: 0, areaLabelsVisible: true,
  cuisines: new Set(), dishTypes: new Set(), areas: new Set(), dishCount: 0, filterValid: false, spinning: false, rotation: 0, spinVersion: 0, spinTimer: null, meal: null,
  controllers: {}, generation: 0, selectionVersion: 0, threeD: true, theme: 'light'};
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const headerObserver = new ResizeObserver(() => {
  document.documentElement.style.setProperty('--header-height', `${document.querySelector('.header').getBoundingClientRect().height}px`);
  state.map?.resize();
});
headerObserver.observe(document.querySelector('.header'));
const categories = {'cafe':'CF', 'coffee shop':'CF', 'coffee_shop':'CF', 'bubble_tea':'BT', 'bakery':'BK', 'dessert':'DS', 'desserts':'DS',
  'noodles':'ND', 'thai':'TH', 'japanese':'JP', 'korean':'KR', 'chinese':'CN', 'western':'WE',
  'fast food':'FF', 'fast_food':'FF', 'buffet':'BF', 'street food':'ST', 'university canteen':'CT', 'food court':'CT'};
const colors = {'cafe':'#8b6348', 'bakery':'#a06729', 'dessert':'#ac527e', 'noodles':'#a15c31',
  'thai':'#9a4b67', 'japanese':'#aa4149', 'korean':'#7354a1', 'chinese':'#a65b32',
  'western':'#5069a4', 'buffet':'#548269', 'university canteen':'#397b7d'};
function element(tag, text, className) { const el = document.createElement(tag); if(text != null) el.textContent = text; if(className) el.className = className; return el; }
function spinnyImage(pose, className) {
  const image = element('img', null, `spinny ${className}`);
  image.alt = ''; image.width = 80; image.height = 80; image.decoding = 'async';
  image.src = `/assets/spinny/128/spinny-${pose}.png`;
  image.srcset = `${image.src} 1x, /assets/spinny/256/spinny-${pose}.png 2x`;
  return image;
}
function setSpinny(pose) {
  const image = $('spinny-helper');
  if(image.dataset.pose === pose)return;
  image.dataset.pose = pose;
  image.src = `/assets/spinny/128/spinny-${pose}.png`;
  image.srcset = `${image.src} 1x, /assets/spinny/256/spinny-${pose}.png 2x`;
}
function syncSpinny() {
  setSpinny(state.spinning ? 'dizzy' : state.meal ? 'celebrate' : !state.data ? 'default' :
    !state.filterValid ? 'thinking-full' : !state.dishCount ? 'no-results' : 'hungry');
}
function message(text, collapsible = false) {
  const notice = $('map-notice');
  notice.classList.remove('can-collapse', 'collapsed');
  notice.hidden = !text;
  if (!text) {
    notice.replaceChildren();
    return;
  }
  if (!collapsible) {
    notice.textContent = text;
    return;
  }

  const copy = document.createElement('span');
  copy.id = 'map-notice-copy';
  copy.className = 'map-notice-copy';
  copy.textContent = text;

  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'map-notice-toggle';
  toggle.textContent = '-';
  toggle.setAttribute('aria-label', 'Minimize location permission message');
  toggle.setAttribute('aria-expanded', 'true');
  toggle.setAttribute('aria-controls', copy.id);
  toggle.addEventListener('click', () => {
    const collapsed = notice.classList.toggle('collapsed');
    toggle.textContent = collapsed ? '+' : '-';
    toggle.setAttribute('aria-label', collapsed
      ? 'Expand location permission message'
      : 'Minimize location permission message');
    toggle.setAttribute('aria-expanded', String(!collapsed));
  });

  notice.replaceChildren(toggle, copy);
  notice.classList.add('can-collapse');
}
function cancel(key) { state.controllers[key]?.abort(); delete state.controllers[key]; }
async function api(path, body, key) {
  cancel(key); const controller = new AbortController(); state.controllers[key] = controller;
  const timer = setTimeout(() => controller.abort('timeout'), 20000);
  try {
    const response = await fetch(path, {method: body === undefined ? 'GET' : 'POST', signal: controller.signal,
      headers: body === undefined ? {} : {'Content-Type':'application/json'}, body: body === undefined ? undefined : JSON.stringify(body)});
    const data = await response.json(); if(!response.ok) throw new Error(data.error || 'Request failed'); return data;
  } catch(error) { if(controller.signal.reason === 'timeout') throw new Error('Request timed out. Please try again.'); throw error;
  } finally { clearTimeout(timer); if(state.controllers[key] === controller) delete state.controllers[key]; }
}
function filters() {
  const data = Object.fromEntries(new FormData($('filters')));
  data.cuisines = [...state.cuisines]; data.categories = [...state.dishTypes]; data.areas = [...state.areas];
  for(const name of ['max_price','distance_km']) if($('filters').elements[name].validity.badInput) data[name]='invalid';
  if(state.origin) data.origin = state.origin;
  return data;
}
const wheelColors = ['#ffffff','#fbcfe8','#e6f4ff','#e8f6eb','#fff9e8','#fff0e4'];
function setWheel(count) {
  $('wheel-count').textContent=String(count);
  const segments=Math.min(count,24);
  $('wheel').style.background=segments === 1 ? 'var(--soft)' : segments ? `conic-gradient(${Array.from({length:segments},(_,i)=>`${wheelColors[i%wheelColors.length]} ${i*360/segments}deg ${(i+1)*360/segments}deg`).join(',')})` : 'var(--soft)';
}
function syncPicker() {
  syncSpinny();
  $('random').disabled=state.spinning || !state.filterValid || !state.dishCount;
  $('surprise').disabled=state.spinning || !state.data?.spin_dish_count;
  $('random').textContent=state.spinning?'Spinning…':'Spin my matches';
}
function resetMeal() {
  syncSpinny();
  if(state.data && !state.data.spin_dish_count){
    $('result-eyebrow').textContent='EXPLORE RESTAURANTS';$('result-title').textContent='Browse the map.';
    $('result-detail').textContent='Menu data is not available yet.';return;
  }
  $('result-eyebrow').textContent='READY WHEN YOU ARE'; $('result-title').textContent='Let the wheel decide.';
  $('result-detail').textContent='Choose your filters, then spin for a dish.';
}
function stopSpin() {
  cancel('spin'); clearTimeout(state.spinTimer); state.spinTimer=null; state.spinVersion++; state.spinning=false;
  $('meal-result').classList.remove('is-spinning'); $('wheel').style.transition='none'; syncPicker();
}
function createChips(choices, selected, id) {
  $(id).replaceChildren();
  choices.forEach(({value,label})=>{
    const button=element('button',label,'chip'); button.type='button'; button.dataset.value=value; button.setAttribute('aria-pressed',String(selected.has(value)));
    button.onclick=()=>{selected.has(value)?selected.delete(value):selected.add(value);button.setAttribute('aria-pressed',String(selected.has(value)));clearTimeout(debounce);refresh();};
    $(id).append(button);
  });
}
function priceText(row) {return row.price_min == null ? '' : row.price_min === row.price_max ? `฿${row.price_min}` : `฿${row.price_min}–${row.price_max}`;}
function card(row) {
  const button = element('button', null, 'restaurant-card'); button.type = 'button'; button.dataset.id = row.id;
  button.setAttribute('aria-pressed', String(state.selected?.id === row.id));
  button.append(element('span', categories[row.categories[0]] || categories[row.cuisines[0]] || 'RE', 'category-icon'));
  const copy = element('span', null, 'card-copy'); copy.append(element('strong', row.name));
  copy.append(element('small', [row.categories.join(', ') || row.cuisines.join(', ') || 'Restaurant', priceText(row)].filter(Boolean).join(' · ')));
  if(row.is_demo || row.parent_location || row.area_name || row.branch_name) copy.append(element('small', row.is_demo ? 'Fictional demo stall' : row.parent_location || row.area_name || row.branch_name));
  button.append(copy, element('span', `${row.distance_km.toFixed(1)} km`, 'card-distance'));
  button.addEventListener('click', () => select(row.id)); return button;
}
function renderList() {
  const list = $('restaurant-list'); list.setAttribute('aria-busy','false'); list.replaceChildren();
  // Branches of one chain count as one restaurant; the list still shows every location.
  const places = state.rows.length, unique = state.restaurantCount ?? places;
  $('count').textContent = unique === places ? `${places} restaurant${places === 1 ? '' : 's'}` : `${unique} restaurant${unique === 1 ? '' : 's'} · ${places} locations`;
  if(!state.rows.length) {
    const empty = element('div', null, 'empty spinny-empty');
    empty.append(spinnyImage('no-results', 'spinny-empty-image'), element('p', 'No restaurants match. Try a wider budget or fewer filters.'));
    list.append(empty);
  }
  else { let shown = 0; const more = element('button','Load more restaurants'); more.type='button';
    const append = () => {more.remove(); const fragment = document.createDocumentFragment(); state.rows.slice(shown,shown+100).forEach(row=>fragment.append(card(row))); shown+=100; list.append(fragment); if(shown<state.rows.length)list.append(more);};
    more.onclick=append; append(); }
}
function clearSelection() {
  stopSpin(); cancel('detail'); state.selectionVersion++; state.selected = null; state.meal=null; resetMeal();
  $('detail').hidden = true; $('group-panel').hidden = true; highlight();
  document.dispatchEvent(new CustomEvent('wswe:restaurant',{detail:null}));
}
function invalidate() {
  state.filterValid=false; state.generation++; cancel('matches'); cancel('random'); clearSelection();
  setSpinny('searching');
  $('random').disabled = true; $('filter-error').hidden = true;
  $('restaurant-list').setAttribute('aria-busy','true'); $('restaurant-list').replaceChildren(element('div',null,'skeleton'));
  state.geojson = emptyGeo(); updateMap();
}
async function refresh() {
  invalidate(); const generation = state.generation;
  try {
    const result = await api('/api/map/matches', filters(), 'matches'); if(generation !== state.generation) return;
    state.rows = result.restaurants; state.restaurantCount = result.restaurant_count; state.geojson = result.geojson; state.filtersActive=result.filters_active;
    $('reference').textContent = `Straight-line distance from ${result.distance_reference}`;
    state.dishCount=result.dish_count;state.filterValid=true;setWheel(state.dishCount);
    $('picker-hint').textContent=state.dishCount?`${state.dishCount} matching dishes · Surprise me ignores filters.`:'No matching priced menus yet. You can still explore the map.';
    renderList(); updateMap(); syncPicker();
  } catch(error) { if(error.name === 'AbortError' || generation !== state.generation) return;
    state.rows = []; state.restaurantCount = 0; state.dishCount=0;setWheel(0);state.geojson = emptyGeo(); renderList(); updateMap();syncPicker(); $('filter-error').textContent = error.message; $('filter-error').hidden = false;
  }
}
function highlight() {
  if(state.ready) state.map.getSource('destination')?.setData(state.selected ? {type:'Feature',properties:{name:state.selected.name},geometry:{type:'Point',coordinates:[state.selected.longitude,state.selected.latitude]}} : emptyGeo());
  document.querySelectorAll('.restaurant-card').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.id===state.selected?.id)));
}
function updateMap() {
  if(!state.ready) return;
  const data = structuredClone(state.geojson); const byId = new Map(state.rows.map(row=>[row.id,row]));
  data.features.forEach(f => { f.properties.lng = f.geometry.coordinates[0]; f.properties.lat = f.geometry.coordinates[1];
    const row = byId.get(f.properties.id); if(f.properties.category === 'restaurant' && row?.cuisines[0]) f.properties.category = row.cuisines[0];
    f.properties.short = f.properties.group_count > 1 ? String(f.properties.group_count) : categories[f.properties.category] || 'RE';
    f.properties.color = colors[f.properties.category] || '#8a3f60'; });
  state.map.getSource('restaurants')?.setData(data);
  const active=state.filtersActive;
  state.map.setPaintProperty('clusters','circle-color',active?'#8a3f60':'#827b80');
  state.map.setPaintProperty('clusters','circle-radius',active?['step',['get','point_count'],20,20,25,100,30]:18);
  state.map.setPaintProperty('clusters','circle-opacity',1);
  state.map.setPaintProperty('points','circle-radius',active?17:12);
  state.map.setPaintProperty('points','circle-color',active?['get','color']:'#827b80');
  state.map.setPaintProperty('points','circle-opacity',1);
  state.map.setPaintProperty('points','circle-stroke-width',active?3:2);
  for(const layer of ['point-icons','names'])state.map.setLayoutProperty(layer,'visibility','visible');
  state.map.setPaintProperty('names','text-color',active?'#3d3138':'#746c72');
  highlight();
}
function installLayers() {
  const map = state.map;
  if(map.getSource('restaurants')) return;
  map.addSource('restaurants', {type:'geojson', data:emptyGeo(), cluster:true, clusterMaxZoom:14, clusterRadius:45});
  map.addLayer({id:'clusters', type:'circle', source:'restaurants', filter:['has','point_count'], paint:{'circle-color':'#8a3f60','circle-radius':['step',['get','point_count'],20,20,25,100,30],'circle-stroke-color':'#ffffff','circle-stroke-width':3}});
  map.addLayer({id:'cluster-count', type:'symbol', source:'restaurants', filter:['has','point_count'], layout:{'text-field':['get','point_count_abbreviated'],'text-size':13}, paint:{'text-color':'#ffffff'}});
  map.addLayer({id:'points', type:'circle', source:'restaurants', filter:['!', ['has','point_count']], paint:{'circle-radius':17,'circle-color':['get','color'],'circle-stroke-width':3,'circle-stroke-color':'#fff'}});
  map.addLayer({id:'point-icons', type:'symbol', source:'restaurants', filter:['!', ['has','point_count']], layout:{'text-field':['get','short'],'text-size':11,'text-allow-overlap':true}, paint:{'text-color':'#fff'}});
  map.addLayer({id:'names', type:'symbol', source:'restaurants', minzoom:15, filter:['!', ['has','point_count']], layout:{'text-field':['get','name'],'text-size':12,'text-anchor':'top','text-offset':[0,1.9],'text-max-width':12}, paint:{'text-color':state.theme === 'dark' ? '#fff' : '#3d3138','text-halo-color':state.theme === 'dark' ? '#2b262d' : '#fff','text-halo-width':2}});
  map.addSource('destination',{type:'geojson',data:emptyGeo()});
  map.addLayer({id:'destination-point',type:'circle',source:'destination',paint:{'circle-radius':15,'circle-color':'#8a3f60','circle-stroke-width':4,'circle-stroke-color':'#2477e9'}});
  map.addSource('accuracy', {type:'geojson',data:emptyGeo()});
  map.addLayer({id:'accuracy-fill',type:'fill',source:'accuracy',paint:{'fill-color':'#2477e9','fill-opacity':.12}}, 'clusters');
  map.addLayer({id:'accuracy-edge',type:'line',source:'accuracy',paint:{'line-color':'#2477e9','line-width':1,'line-opacity':.4}}, 'clusters');
  const source = Object.entries(map.getStyle().sources).find(([key,value]) => value.type === 'vector' && (key === 'openmaptiles' || String(value.url).includes('openfreemap')))?.[0];
  if(source) {
    const existing = map.getStyle().layers.filter(l => l.type === 'fill-extrusion'); existing.forEach(l => map.setLayoutProperty(l.id,'visibility','none'));
    map.addLayer({id:'buildings-3d',source,'source-layer':'building',type:'fill-extrusion',minzoom:14,
      layout:{visibility:state.threeD?'visible':'none'},paint:{'fill-extrusion-color':state.theme === 'dark'?'#514650':'#d9cfd5',
      'fill-extrusion-height':['coalesce',['get','render_height'],['get','height'],8],
      'fill-extrusion-base':['coalesce',['get','render_min_height'],['get','min_height'],0], 'fill-extrusion-opacity':.72}}, 'accuracy-fill');
  }
  state.ready = true; updateMap(); drawAccuracy();
}
function initMap() {
  if(!window.maplibregl) {message('Interactive map is unavailable on this browser. You can still browse, filter, pick a restaurant and open Google Maps.'); return;}
  try {
    state.map = new maplibregl.Map({container:'map',style:styleURL(),center:[state.data.center.longitude,state.data.center.latitude],zoom:14.5,pitch:state.threeD?55:0,bearing:-18,maxPitch:70,attributionControl:true});
    const map = state.map;
    installAreaLabels(map);
    map.addControl(new maplibregl.NavigationControl({visualizePitch:true}), 'top-right');
    map.addControl(new maplibregl.FullscreenControl({container:$('map-area')}), 'top-right');
    map.addControl(new maplibregl.ScaleControl({unit:'metric'}), 'bottom-left');
    map.on('style.load', () => { try {installLayers();} catch(error) {message('Some map layers could not load. Restaurant browsing is still available.'); console.error(error);} });
    map.on('error', () => message('Some map tiles could not load. Check your connection; the restaurant list and navigation still work.'));
    map.on('click', event => {
      if(!state.ready) return;
      const clusters = map.queryRenderedFeatures(event.point,{layers:['clusters']});
      if(clusters.length) {const feature=clusters[0]; map.getSource('restaurants').getClusterExpansionZoom(feature.properties.cluster_id).then(zoom => map.easeTo({center:feature.geometry.coordinates,zoom,duration:reducedMotion?0:500})).catch(()=>{}); return;}
      const points = map.queryRenderedFeatures(event.point,{layers:['points']});
      if(points.length) { const ids = JSON.parse(points[0].properties.ids); if(ids.length > 1) showGroup(ids); else select(ids[0]); }
    });
    map.on('mouseenter','points',()=>map.getCanvas().style.cursor='pointer');
    map.on('mouseleave','points',()=>map.getCanvas().style.cursor='');
    map.on('mouseenter','clusters',()=>map.getCanvas().style.cursor='pointer');
    map.on('mouseleave','clusters',()=>map.getCanvas().style.cursor='');
  } catch(error) { message('The map could not start. Restaurant browsing and Google Maps navigation are available.'); }
}
function styleURL() {return `https://tiles.openfreemap.org/styles/${state.theme === 'dark' ? 'dark' : 'liberty'}`;}
function installAreaLabels(map) {
  for(const area of state.data.area_views || [])for(const label of area.labels){
    const el = element('span', label.text, 'area-map-label');
    el.dataset.area = area.value; el.setAttribute('aria-hidden','true');
    new maplibregl.Marker({element:el,anchor:'bottom',offset:[0,-22]}).setLngLat(label.point).addTo(map);
  }
  map.on('zoom',updateAreaLabels);updateAreaLabels();
}
function updateAreaLabels() {
  if(!state.map)return;
  document.querySelectorAll('.area-map-label').forEach(el => el.hidden = !state.areaLabelsVisible || state.map.getZoom() < (el.dataset.area==='canteens'?14:12));
}
function goToArea() {
  const value=$('location').value;
  if(!value)return;
  if(value==='my-location'){locate();$('location').value='';return;}
  const area=state.data?.area_views?.find(area=>area.value===value);
  if(!area || !state.map){message('The map is unavailable. You can still browse restaurants.');return;}
  // A late GPS result must not move the camera away from the selected area.
  state.locationVersion++;setLocationBusy(false);
  message('');
  state.map.fitBounds(area.bounds,{padding:{top:100,bottom:65,left:35,right:55},
    maxZoom:16.5,pitch:state.threeD?55:0,bearing:0,duration:reducedMotion?0:850});
  if(innerWidth<=700)$('map-area').scrollIntoView({behavior:reducedMotion?'auto':'smooth',block:'start'});
}
function showGroup(ids) {
  $('group-list').replaceChildren(); ids.forEach(id => {const row = state.rows.find(r => r.id===id); if(row) $('group-list').append(card(row));});
  $('group-panel').hidden = false;
}
async function select(id, provided, meal=null) {
  clearSelection(); const version = state.selectionVersion; const generation = state.generation;
  try {
    const row = provided || await api(`/api/map/restaurant?id=${encodeURIComponent(id)}`,undefined,'detail');
    if(version !== state.selectionVersion || generation !== state.generation) return;
    state.selected = row; state.meal=meal;
    if(meal){$('result-eyebrow').textContent=meal.is_demo?'YOUR MENU · DEMO':'YOUR MENU';$('result-title').textContent=meal.dish_name;$('result-detail').textContent=meal.detail;}
    renderDetail(); highlight();
    if(state.map) state.map.flyTo({center:[row.longitude,row.latitude],zoom:16.5,pitch:state.threeD?55:0,duration:reducedMotion?0:900, padding:{right:innerWidth>1000?350:0,bottom:innerWidth<=700?180:0}});
  } catch(error) {if(error.name !== 'AbortError') message(error.message);}
}
function renderDetail() {
  const row=state.selected; const content=$('detail-content'); content.replaceChildren();
  if(state.meal){
    const chosen=element('section',null,'selected-meal');chosen.dataset.menuItemId=state.meal.menu_item_id||'';
    const copy=element('div',null,'selected-meal-copy');
    copy.append(element('p',state.meal.is_demo?'YOUR MENU · DEMO':'YOUR MENU','eyebrow'),element('h3',state.meal.dish_name),element('p',state.meal.price_label??`฿${state.meal.price_thb}`));
    if(state.meal.surprise)copy.append(element('p','Surprise me · selected without filters'));
    chosen.append(copy,spinnyImage('happy','spinny-meal'));content.append(chosen);
  }
  content.append(element('p', row.parent_location || row.area_name || row.branch_name || 'SALAYA', 'eyebrow'), element('h2',row.name));
  if(row.image_url){try{const url=new URL(row.image_url);if(['https:','http:'].includes(url.protocol)){const img=element('img',null,'restaurant-image');img.src=url.href;img.alt=row.name;img.loading='lazy';img.referrerPolicy='no-referrer';img.onerror=()=>img.remove();content.append(img);}}catch{}}
  const categoryText=[...row.cuisines,...row.categories].join(' · ');
  if(categoryText)content.append(element('p',categoryText,'meta'));
  if(typeof row.open_now==='boolean')content.append(element('span',row.open_now?'Open now':'Closed now','badge'));
  if(priceText(row))content.append(element('span',priceText(row),'badge'));
  if(row.is_demo) content.append(element('p','Demo catalog: menus and prices below are illustrative, not verified offers.','demo-label'));
  content.append(element('p',`${(row.distance_from_university_km ?? row.distance_km).toFixed(2)} km straight-line from Mahidol campus center`,'meta'));
  if(row.address || row.building_name)content.append(element('p',row.address || row.building_name,'meta'));
  if(row.floor != null) content.append(element('p',`Floor: ${row.floor}`,'meta'));
  if(row.opening_hours && row.opening_hours!=='unknown')content.append(element('p',`Opening hours: ${row.opening_hours}`,'meta'));
  if(row.location_accuracy.startsWith('approximate'))content.append(element('p','Approximate map location','meta'));
  $('menu-list').replaceChildren();
  $('menu-section').hidden=false;
  if(!row.menu_items.length && !row.brand_menu_items?.length)$('menu-list').append(element('p','No menu data available yet.','meta'));
  if(row.menu_items.some(item=>item.price_status==='source_listed'))$('menu-list').append(element('p','Menu-listed prices may have changed. Confirm the final price with the restaurant.','meta'));
  row.menu_items.forEach(item=>{const line=element('div',null,'menu-row');line.dataset.menuItemId=item.id;const listed=item.listed_price_thb??item.price_thb;line.append(element('span',item.name+(item.variant?` · ${item.variant}`:'')+(item.is_demo?' · demo':'')+(item.sales_channel && item.sales_channel!=='unknown'?` · ${item.sales_channel}`:'')),element('span',listed == null?'':`${item.price_type==='starting_at'?'From ':''}฿${listed}${item.price_type==='promotion'?' · Promotion':''}`));$('menu-list').append(line);});
  if(row.brand_menu_items?.length){
    $('menu-list').append(element('h3','Brand menu'),element('p','Brand-listed prices. Availability and prices at this branch are unconfirmed.','meta'));
    row.brand_menu_items.forEach(item=>{const line=element('div',null,'menu-row');line.append(element('span',item.name+(item.variant?` · ${item.variant}`:'')),element('span',item.price_thb==null?'':`${item.price_type==='starting_at'?'From ':''}฿${item.price_thb}${item.price_type==='promotion'?' · Promotion':''}`));$('menu-list').append(line);});
  }
  $('navigate').href=row.google_maps_url; $('detail').hidden=false; $('detail').classList.remove('collapsed');$('sheet-expand').setAttribute('aria-expanded','true');syncPicker();
  document.dispatchEvent(new CustomEvent('wswe:restaurant',{detail:{id:row.id,name:row.name}}));
}
async function spinDish(surprise=false) {
  if(state.spinning || (!surprise && (!state.filterValid || !state.dishCount)))return;
  clearSelection(); const generation=state.generation, version=state.spinVersion;
  state.spinning=true;syncPicker();$('result-eyebrow').textContent='SPINNING THE WHEEL';$('result-title').textContent='Finding your dish…';
  $('result-detail').textContent=surprise?'A surprise from the full list':'Filtered menu matches';
  try {
    const payload=surprise?(state.origin?{origin:state.origin}:{}):filters();
    const result=await api(surprise?'/api/map/surprise':'/api/map/spin',payload,'spin');
    if(generation!==state.generation || version!==state.spinVersion)return;
    if(!result.selected){state.spinning=false;syncPicker();setSpinny('no-results');setWheel(0);$('result-title').textContent='No dish available yet';$('result-detail').textContent='Try fewer filters, or add verified menus and prices.';return;}
    setWheel(result.candidate_count);$('meal-result').classList.add('is-spinning');
    const segments=Math.min(result.candidate_count,24),center=(result.selected.index%segments+.5)*360/segments;
    state.rotation+=((360-center-state.rotation%360)%360+360)%360+1440;
    $('wheel').style.transition=reducedMotion?'none':'transform 1.8s cubic-bezier(.16,.78,.18,1)';
    $('wheel').style.transform=`rotate(${state.rotation}deg)`;
    state.spinTimer=setTimeout(async()=>{
      if(generation!==state.generation || version!==state.spinVersion)return;
      state.spinTimer=null;state.spinning=false;
      await select(result.restaurant.id,result.restaurant,{...result.selected,surprise});
      syncPicker(); if(innerWidth<=700)$('map-area').scrollIntoView({behavior:reducedMotion?'auto':'smooth',block:'start'});
    },reducedMotion?0:1820);
  }catch(error){if(error.name!=='AbortError' && version===state.spinVersion){state.spinning=false;syncPicker();setSpinny('thinking-full');$('result-title').textContent='Could not spin this time';$('result-detail').textContent=error.message;}}
}
async function setLocation(origin) {
  const selected=state.selected, meal=state.meal;
  state.origin=origin; $('origin-label').textContent='You are here'+(origin.accuracy?` · ±${Math.round(origin.accuracy)} m`:'');
  state.marker?.remove();
  if(state.map){
    const pin=element('div',null,'user-location-pin');pin.setAttribute('aria-label','You are here');
    pin.append(element('span','You are here','user-location-label'),element('span',null,'user-dot'));
    state.marker=new maplibregl.Marker({element:pin,anchor:'bottom',offset:[0,9]}).setLngLat([origin.longitude,origin.latitude]).addTo(state.map);
    state.map.easeTo({center:[origin.longitude,origin.latitude],zoom:15,padding:{top:0,bottom:0,left:0,right:0},duration:reducedMotion?0:700});
  }
  drawAccuracy();
  const pending=refresh(), selectionVersion=state.selectionVersion;
  await pending;
  if(selectionVersion!==state.selectionVersion)return;
  if(state.filterValid && selected && (meal?.surprise || state.rows.some(r=>r.id===selected.id))){
    state.selected=selected;state.meal=meal;renderDetail();highlight();
    if(meal){$('result-eyebrow').textContent=meal.is_demo?'YOUR MENU · DEMO':'YOUR MENU';$('result-title').textContent=meal.dish_name;$('result-detail').textContent=meal.detail;}
  }
}
function drawAccuracy() {
  if(!state.ready)return;const origin=state.origin;if(!origin?.accuracy){state.map.getSource('accuracy')?.setData(emptyGeo());return;}
  // Display-only GPS uncertainty circle; no routing or matching takes place here.
  const coordinates=[];for(let i=0;i<=64;i++){const a=i/64*2*Math.PI;coordinates.push([origin.longitude+Math.cos(a)*origin.accuracy/(111320*Math.cos(origin.latitude*Math.PI/180)),origin.latitude+Math.sin(a)*origin.accuracy/111320]);}
  state.map.getSource('accuracy')?.setData({type:'Feature',properties:{},geometry:{type:'Polygon',coordinates:[coordinates]}});
}
function setLocationBusy(busy) {
  $('location').setAttribute('aria-busy',String(busy));
}
function locate() {
  if(!navigator.geolocation){message('Your location is unavailable in this browser. You can still browse and open Google Maps.');return;}
  const version=++state.locationVersion;
  setLocationBusy(true);message('Allow location in your browser prompt. You can retry with My location in the area menu.');
  navigator.geolocation.getCurrentPosition(position=>{
    if(version!==state.locationVersion)return;
    setLocationBusy(false);message('');
    setLocation({latitude:position.coords.latitude,longitude:position.coords.longitude,accuracy:position.coords.accuracy});
  },error=>{
    if(version!==state.locationVersion)return;
    setLocationBusy(false);
    const denied = error.code === 1;
    message(denied
      ? 'Location permission denied. Allow location for this site in your browser settings, then choose My location in the area menu. You can still spin.'
      : 'Could not find your location. Try My location in the area menu again.',
    denied);
  },{enableHighAccuracy:true,timeout:12000,maximumAge:60000});
}
function toggleSheet(){const collapsed=$('detail').classList.toggle('collapsed');$('sheet-expand').setAttribute('aria-expanded',String(!collapsed));}
let debounce;
$('filters').addEventListener('submit',event=>event.preventDefault());
$('filters').addEventListener('input',()=>{invalidate();clearTimeout(debounce);debounce=setTimeout(refresh,250);});
$('filters').addEventListener('reset',()=>{clearTimeout(debounce);state.cuisines.clear();state.dishTypes.clear();state.areas.clear();createChips(state.data.cuisine_choices,state.cuisines,'cuisine-chips');createChips(state.data.dish_type_choices,state.dishTypes,'category-chips');createChips(state.data.area_choices,state.areas,'area-chips');setTimeout(refresh,0);});
$('random').onclick=()=>spinDish(false);$('surprise').onclick=()=>spinDish(true);$('close-detail').onclick=clearSelection;$('close-group').onclick=()=>$('group-panel').hidden=true;
$('location').onchange=goToArea;$('reset-view').onclick=()=>{ $('location').value='';state.map?.easeTo({center:[(state.origin||state.data.center).longitude,(state.origin||state.data.center).latitude],zoom:state.origin?15:14.5,pitch:state.threeD?55:0,bearing:-18,padding:{top:0,bottom:0,left:0,right:0},duration:reducedMotion?0:700});};
$('buildings').onclick=()=>{state.threeD=!state.threeD;$('buildings').querySelector('.switch-status').textContent=state.threeD?'ON':'OFF';$('buildings').setAttribute('aria-checked',String(state.threeD));if(state.ready && state.map.getLayer('buildings-3d'))state.map.setLayoutProperty('buildings-3d','visibility',state.threeD?'visible':'none');state.map?.easeTo({pitch:state.threeD?55:0,duration:reducedMotion?0:500});};
$('toggle-area-labels').onclick=()=>{state.areaLabelsVisible=!state.areaLabelsVisible;$('toggle-area-labels').querySelector('.switch-status').textContent=state.areaLabelsVisible?'ON':'OFF';$('toggle-area-labels').setAttribute('aria-checked',String(state.areaLabelsVisible));updateAreaLabels();};
$('sheet-expand').onclick=toggleSheet;let touchY=null;$('sheet-grip').addEventListener('touchstart',event=>touchY=event.touches[0].clientY,{passive:true});$('sheet-grip').addEventListener('touchend',event=>{if(touchY!==null && Math.abs(event.changedTouches[0].clientY-touchY)>40){const collapsed=event.changedTouches[0].clientY>touchY;$('detail').classList.toggle('collapsed',collapsed);$('sheet-expand').setAttribute('aria-expanded',String(!collapsed));}touchY=null;},{passive:true});
document.addEventListener('keydown',event=>{if(event.key==='Escape' && $('settings-panel').hidden){$('group-panel').hidden=true;clearSelection();}});
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
window.addEventListener('pagehide',()=>{headerObserver.disconnect();Object.keys(state.controllers).forEach(cancel);clearTimeout(debounce);clearTimeout(state.spinTimer);state.locationVersion++;state.marker?.remove();state.map?.remove();});
function renderCatalogTotals() {
    const number = new Intl.NumberFormat('en-US');
    const restaurantTotal = element('span', null, 'catalog-stat');
    restaurantTotal.append(element('strong', number.format(state.data.unique_restaurant_count ?? state.data.count)), document.createTextNode(' restaurants'));
    const menuTotal = element('span', null, 'catalog-stat');
    menuTotal.append(element('strong', number.format(state.data.unique_menu_count ?? state.data.menu_count)), document.createTextNode(' dishes'));
    $('catalog-stats').replaceChildren(restaurantTotal, menuTotal);
}
window.addEventListener('restaurant-catalog-updated',async()=>{
  invalidate();
  try {state.data=await api('/api/map/bootstrap',undefined,'bootstrap');renderCatalogTotals();await refresh();}
  catch(error){if(error.name!=='AbortError')message('Restaurant saved, but the map could not refresh. Reload to see the latest catalog.');}
});
(async()=>{
  $('random').disabled=true;$('surprise').disabled=true;for(let i=0;i<3;i++)$('restaurant-list').append(element('div',null,'skeleton'));
  try {state.data=await api('/api/map/bootstrap',undefined,'bootstrap');
    renderCatalogTotals();
    for(const area of state.data.area_views || []){const option=element('option',area.label);option.value=area.value;$('location').append(option);}
    createChips(state.data.cuisine_choices,state.cuisines,'cuisine-chips');createChips(state.data.dish_type_choices,state.dishTypes,'category-chips');
    createChips(state.data.area_choices,state.areas,'area-chips');
    initMap();await refresh();locate();
    const linked=new URLSearchParams(location.search).get('restaurant');if(linked)select(linked);
  }catch(error){if(!state.data)$('catalog-stats').textContent='Catalog totals unavailable';$('count').textContent='Catalog unavailable';$('restaurant-list').replaceChildren(element('p',error.message,'empty'));message('Restaurant data is temporarily unavailable. Please try again.');}
})();
