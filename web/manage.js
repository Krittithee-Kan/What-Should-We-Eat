// Presentation only. Python validates input; PostgreSQL owns catalog persistence.
import { locationPicker } from './location-picker.js?v=1';
import { changeVotes } from './manage-votes.js?v=1';
const $ = id => document.getElementById(id);
const state = { choices: null, editing: null, busy: false, listVersion: 0, searchTimer: null, loadVersion: 0, showDeleted: false };
let nextTooltipId = 0;
const PROPOSAL_BLOCKED_MESSAGE = "There's an ongoing vote for this restaurant. Resolve it first before making another proposal, or wait until the request expires.";
const node = (tag, text, className) => {
  const el = document.createElement(tag);
  if(text != null)el.textContent = text;
  if(className)el.className = className;
  return el;
};
async function request(path, payload) {
  const response = await fetch(path, payload === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
  });
  if(!response.headers.get('content-type')?.includes('application/json')){
    throw new Error('Restaurant editor is unavailable. Reload the page after restarting the app.');
  }
  const body = await response.json();
  if(!response.ok){const error = new Error(body.error || body.errors?.[0] || 'Request failed.');error.errors=body.errors;throw error;}
  return body;
}
const pin = locationPicker({container:$('pin-map'),latitude:$('edit-latitude'),longitude:$('edit-longitude'),
  status:$('pin-status'),gpsButton:$('pin-gps'),manual:$('pin-manual'),isBusy:()=>state.busy});
// Every change waits for votes; when one is approved, refresh the map and the list.
const votes = changeVotes({section:$('change-votes'),notice:text=>notice(text),isBusy:()=>state.busy,
  onApplied:async()=>{window.dispatchEvent(new Event('restaurant-catalog-updated'));await refreshList();}});
async function afterChange(sent) {
  if(sent.applied)window.dispatchEvent(new Event('restaurant-catalog-updated'));
  await Promise.all([refreshList(),votes.refresh()]);
}
function notice(text) { $('manage-notice').textContent=text; $('manage-notice').hidden=!text; }
function errors(messages=[]) {
  $('form-errors').replaceChildren(...messages.map(text=>node('li',text)));
  $('form-errors').hidden=!messages.length;
  if(messages.length)$('form-errors').scrollIntoView({block:'nearest'});
}
function choices(select, values, selected='') {
  select.replaceChildren(...values.map(({value,label})=>{const option=node('option',label);option.value=value;return option;}));
  select.value=selected;
}
function labelled(label, control) {const el=node('label',null,'field');el.append(node('span',label),control);return el;}
function input(className, value='', type='text') {
  const el=node('input',null,className);el.type=type;el.value=value??'';return el;
}
function select(className, values, value) {const el=node('select',null,className);choices(el,values,value);return el;}
function addDish(menu={}) {
  const row=node('div',null,'dish-row');row.dataset.id=menu.id||'';
  const price=input('dish-price',menu.price,'number');price.min='1';price.step='1';price.placeholder='Unknown';
  const remove=node('button','Remove','remove-dish');remove.type='button';
  remove.onclick=()=>{row.remove();};
  row.append(
    labelled('Dish name',input('dish-name',menu.dish)),
    labelled('Variant (optional)',input('dish-variant',menu.variant)),
    labelled('Cuisine',select('dish-cuisine',state.choices.cuisines,menu.cuisine||'other')),
    labelled('Dish type',select('dish-category',state.choices.categories,menu.category||'other')),
    labelled('Price (฿)',price),
    labelled('Price type',select('dish-price-type',[
      {value:'exact',label:'Exact price'},{value:'starting_at',label:'Starting price'},
      {value:'promotion',label:'Promotion'},{value:'unknown',label:'Unknown'}],menu.price_type||'exact')),
    labelled('Sales channel',select('dish-channel',[
      {value:'unknown',label:'Unknown'},{value:'dine_in',label:'Dine in'},
      {value:'takeaway',label:'Takeaway'},{value:'delivery',label:'Delivery'}],menu.sales_channel||'unknown')),
    remove
  );
  $('dish-rows').append(row);
}
function fillForm(restaurant=null) {
  state.editing=restaurant;
  $('add-form').reset();
  $('add-name').value=restaurant?.name||'';
  $('edit-branch').value=restaurant?.branch_name||'';
  $('edit-latitude').value=restaurant?.latitude??'';
  $('edit-longitude').value=restaurant?.longitude??'';
  choices($('edit-parent'),[{value:'',label:'None'},...state.choices.parents],restaurant?.parent_location_id||'');
  choices($('edit-area'),state.choices.areas,restaurant?.area_id||'other');
  $('dish-rows').replaceChildren();
  (restaurant?.menu || []).forEach(addDish);
  $('restaurant-form-heading').textContent=restaurant?'Edit restaurant':'Add a restaurant';
  $('save-restaurant').textContent=restaurant?'Send edit for voting':'Send new restaurant for voting';
  $('cancel-edit').hidden=!restaurant;errors();
  pin.showFromInputs();
}
function readForm() {
  return {
    id:state.editing?.id, revision:state.editing?.revision,
    name:$('add-name').value,branch_name:$('edit-branch').value,
    parent_location_id:$('edit-parent').value,latitude:$('edit-latitude').value,
    longitude:$('edit-longitude').value,area_id:$('edit-area').value,
    menu:[...$('dish-rows').children].map(row=>({
      id:row.dataset.id,dish:row.querySelector('.dish-name').value,
      variant:row.querySelector('.dish-variant').value,cuisine:row.querySelector('.dish-cuisine').value,
      category:row.querySelector('.dish-category').value,price:row.querySelector('.dish-price').value,
      price_type:row.querySelector('.dish-price-type').value,sales_channel:row.querySelector('.dish-channel').value
    }))
  };
}
function setBusy(busy) {
  state.busy=busy;
  $('add-form').setAttribute('aria-busy',String(busy));
  $('manage-dialog').querySelectorAll('button,input,select').forEach(el=>el.disabled=busy);
}
function addRestaurantAction(actions, label, className, restaurant, handler) {
  const wrapper=node('div',null,'restaurant-action');
  const button=node('button',label,className);button.type='button';button.disabled=state.busy;
  button.setAttribute('aria-label',`${label} ${restaurant.name}`);
  if(restaurant.has_pending_proposal){
    button.classList.add('proposal-blocked');
    button.setAttribute('aria-disabled','true');
    const tooltip=node('span',PROPOSAL_BLOCKED_MESSAGE,'proposal-tooltip');
    tooltip.id=`proposal-blocked-${++nextTooltipId}`;
    tooltip.setAttribute('role','tooltip');
    tooltip.hidden=true;
    button.setAttribute('aria-describedby',tooltip.id);
    const show=()=>{tooltip.hidden=false;};
    const hide=()=>{tooltip.hidden=true;};
    button.addEventListener('pointerenter',show);
    button.addEventListener('pointerleave',event=>{if(event.pointerType!=='touch')hide();});
    button.addEventListener('focus',show);
    button.addEventListener('blur',hide);
    button.addEventListener('click',event=>{event.preventDefault();event.stopPropagation();show();});
    wrapper.append(button,tooltip);
  }else{
    button.onclick=()=>handler(button);
    wrapper.append(button);
  }
  actions.append(wrapper);
}
async function refreshList() {
  const version=++state.listVersion;
  $('manage-list').setAttribute('aria-busy','true');
  try {
    const data=await request('/api/manage/bootstrap?search='+encodeURIComponent($('manage-search').value)+'&deleted='+(state.showDeleted?'1':'0'));
    if(version!==state.listVersion)return;
    state.choices=data;
    $('saved-count').textContent=`${data.match_count.toLocaleString('en-US')} of ${data.total_count.toLocaleString('en-US')} ${state.showDeleted?'deleted ':''}restaurants`;
    $('manage-list').replaceChildren();
    for(const restaurant of data.restaurants){
      const item=node('li');item.dataset.id=restaurant.id;
      const copy=node('div');copy.append(node('strong',restaurant.name),node('span',[
        restaurant.branch_name,`${restaurant.dish_count} menu items`
      ].filter(Boolean).join(' · ')));
      const actions=node('div',null,'restaurant-row-actions');
      if(state.showDeleted){
        addRestaurantAction(actions,'Restore','restore-restaurant',restaurant,()=>restoreRestaurant(restaurant));
      }else{
        addRestaurantAction(actions,'Edit','edit-restaurant',restaurant,()=>editRestaurant(restaurant.id));
        addRestaurantAction(actions,'Delete','delete-restaurant',restaurant,button=>deleteRestaurant(restaurant,button));
      }
      item.append(copy,actions);$('manage-list').append(item);
    }
    if(!data.restaurants.length)$('manage-list').append(node('li',$('manage-search').value?'No restaurants match your search.':state.showDeleted?'No deleted restaurants to restore.':'No restaurants yet. Add your first one above.','manage-empty'));
  } finally {if(version===state.listVersion)$('manage-list').setAttribute('aria-busy','false');}
}
async function editRestaurant(id) {
  if(state.busy)return;
  setBusy(true);notice('Loading restaurant…');
  try {
    const restaurant=await request('/api/manage/restaurant?id='+encodeURIComponent(id));
    fillForm(restaurant);notice('');
    $('add-form').scrollIntoView({block:'start'});
  } catch(error){notice(error.message);}
  finally {setBusy(false);$('add-name').focus({preventScroll:true});}
}
async function deleteRestaurant(restaurant,button) {
  if(state.busy)return;
  if(!button.dataset.revision){
    button.disabled=true;
    try {
      const current=await request('/api/manage/restaurant?id='+encodeURIComponent(restaurant.id));
      button.dataset.revision=current.revision;button.textContent='Confirm delete';button.classList.add('confirming');
    }catch(error){notice(error.message);}
    finally{button.disabled=false;}
    return;
  }
  setBusy(true);notice('Sending delete for voting…');
  try {
    const sent=await request('/api/manage/restaurants/delete',{id:restaurant.id,revision:button.dataset.revision});
    if(state.editing?.id===restaurant.id)fillForm();
    notice(sent.message);
    await afterChange(sent);
  }catch(error){notice(error.message);}
  finally{setBusy(false);}
}
async function restoreRestaurant(restaurant) {
  if(state.busy)return;
  setBusy(true);notice('Sending restore for voting…');
  try {
    const sent=await request('/api/manage/restaurants/restore',{id:restaurant.id,revision:restaurant.revision});
    notice(sent.message);
    await afterChange(sent);
  }catch(error){notice(error.message);}
  finally{setBusy(false);}
}
async function save(event) {
  event.preventDefault();if(state.busy)return;
  const payload=readForm(),action=state.editing?'update':'add';setBusy(true);errors();notice('Sending for voting…');
  try {
    const sent=await request('/api/manage/restaurants/'+action,payload);
    fillForm();notice(sent.message);
    await afterChange(sent);
  }catch(error){notice('');errors(error.errors||[error.message]);}
  finally{setBusy(false);}
}
async function open() {
  const version=++state.loadVersion;
  $('manage-dialog').showModal();$('add-form').hidden=true;$('manage-search').value='';
  state.showDeleted=false;setListMode();
  $('manage-list').replaceChildren();$('saved-count').textContent='';notice('Loading restaurants…');
  setBusy(true);
  $('manage-dialog').focus();
  try {
    await Promise.all([refreshList(),votes.refresh()]);if(version!==state.loadVersion)return;
    fillForm();$('add-form').hidden=false;notice('');
  }catch(error){notice(error.message);}
  finally{setBusy(false);}
}
$('manage-open').onclick=open;
$('manage-close').onclick=()=>$('manage-dialog').close();
$('manage-dialog').addEventListener('cancel',event=>{if(state.busy)event.preventDefault();});
$('add-dish').onclick=()=>addDish();
$('cancel-edit').onclick=()=>{fillForm();notice('');};
function setListMode() {
  $('saved-heading').textContent=state.showDeleted?'Deleted restaurants':'Saved restaurants';
  $('restore-data').textContent=state.showDeleted?'Back to saved restaurants':'Restore data';
  $('restore-data').setAttribute('aria-pressed',String(state.showDeleted));
}
$('restore-data').onclick=async()=>{
  if(state.busy)return;
  state.showDeleted=!state.showDeleted;setListMode();$('manage-search').value='';
  $('add-form').hidden=state.showDeleted;notice(state.showDeleted?'Restore a deleted restaurant and its menus without changing other restaurants.':'');
  setBusy(true);
  try{await refreshList();$('saved-heading').scrollIntoView({block:'nearest'});}
  catch(error){notice(error.message);}
  finally{setBusy(false);}
};
$('add-form').onsubmit=save;
$('manage-search').addEventListener('input',()=>{
  clearTimeout(state.searchTimer);state.listVersion++;
  state.searchTimer=setTimeout(()=>refreshList().catch(error=>notice(error.message)),250);
});
