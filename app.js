'use strict';
const $=id=>document.getElementById(id);
let providers=[], state={messages:[],tasks:[]}, taskBusy=false;
async function call(path,body){
  const r=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let j;try{j=await r.json()}catch{throw Error('El servidor no respondió correctamente.')}
  if(!r.ok)throw Object.assign(Error(j.error||'No se pudo completar la acción.'),{status:r.status});return j;
}
function inform(id,value,error=false){const el=$(id);el.textContent=value;el.toggleAttribute('data-error',error);}
const historySearch=$('history-search'), historyClear=$('history-clear');
let renderedHistoryProvider=null;
const searchText=value=>value.normalize('NFC').toLocaleLowerCase('es-CO');
const memoryRoute='/api/memory-notes', memorySearch=$('memory-search');
let memoryNotes=null, memoryBusy=false;
function renderMemoryNotes(){
  if(memoryNotes===null)return;
  const query=searchText(memorySearch.value.trim());
  const matching=memoryNotes.filter(note=>searchText(note.title).includes(query)||searchText(note.text).includes(query));
  inform('memory-results',matching.length?'Notas: '+matching.length:query?'No hay notas que coincidan.':'No hay notas guardadas.');
  $('memory-list').replaceChildren(...matching.map(note=>{
    const row=document.createElement('li'), heading=document.createElement('strong');
    const body=document.createElement('p'), remove=document.createElement('button');
    heading.textContent=note.title;
    body.textContent=note.text;
    remove.type='button';
    remove.textContent='Eliminar';
    remove.setAttribute('aria-label','Eliminar nota '+note.title);
    remove.onclick=()=>requestMemoryNotes(memoryRoute+'/delete',{id:note.id},'Nota eliminada.',memorySearch);
    row.append(heading,body,remove);
    return row;
  }));
}
async function requestMemoryNotes(path,body,message='',focus=null){
  if(memoryBusy)return false;
  memoryBusy=true;
  $('memory-save').disabled=true;
  try{
    const {notes}=await call(path,body);
    memoryNotes=notes;
    const restoreFocus=focus&&$('memory-list').contains(document.activeElement);
    renderMemoryNotes();
    if(restoreFocus)focus.focus();
    inform('memory-status',message);
    return true;
  }catch(error){
    inform('memory-status',error.message,true);
    return false;
  }finally{
    memoryBusy=false;
    $('memory-save').disabled=memoryNotes===null;
  }
}
$('memory-panel').addEventListener('toggle',event=>{
  if(event.currentTarget.open)requestMemoryNotes(memoryRoute);
});
memorySearch.addEventListener('input',renderMemoryNotes);
$('memory-form').addEventListener('submit',async event=>{
  event.preventDefault();
  const title=$('memory-title'), body=$('memory-text');
  const draft={title:title.value,text:body.value};
  if(await requestMemoryNotes(memoryRoute,draft,'Nota guardada.')){
    if(title.value===draft.title)title.value='';
    if(body.value===draft.text)body.value='';
  }
});
function renderMessages(){
  const provider=$('provider').value, log=$('messages');
  if(provider!==renderedHistoryProvider){
    historySearch.value='';
    renderedHistoryProvider=provider;
  }
  const query=searchText(historySearch.value.trim());
  const current=state.messages.filter(message=>message.provider===provider);
  const matches=query?current.filter(message=>searchText(message.content).includes(query)):current;
  historyClear.disabled=!historySearch.value;
  inform('history-status',query
    ?matches.length===0?'No hay mensajes que coincidan en este motor.'
      :matches.length===1?'1 mensaje encontrado.':matches.length+' mensajes encontrados.'
    :'');
  log.setAttribute('aria-live',query?'off':'polite');
  const rows=document.createDocumentFragment();
  if(!current.length&&!query){
    const hint=document.createElement('p');
    hint.className='assistant';
    hint.textContent=provider==='demo'?'Aquí empieza tu conversación. El modo demo no usa IA ni necesita cuenta.':'Aquí empieza tu conversación con este proveedor.';
    rows.append(hint);
  }
  for(const message of matches){
    const row=document.createElement('p');
    row.className=message.role==='user'?'user':'assistant';
    row.textContent=message.content;
    rows.append(row);
  }
  log.replaceChildren(rows);
  log.scrollTop=query?0:log.scrollHeight;
}
function clearHistorySearch(){
  historySearch.value='';
  historySearch.focus();
  renderMessages();
}
historySearch.addEventListener('input',renderMessages);
historySearch.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&historySearch.value){
    event.preventDefault();
    clearHistorySearch();
  }
});
historyClear.addEventListener('click',clearHistorySearch);
const editor=$('editor'), editTitle=$('edit-title'), editDue=$('edit-due');
const editPriority=$('edit-priority');
const taskPriorities={high:'Alta',normal:'Normal',low:'Baja'};
const priorityOrder=['high','normal','low'];
const editForm=$('edit-form'), editSave=$('save-edit'), editRetry=$('edit-retry');
const editReview=$('edit-review'), editConflict=$('edit-conflict');
let originalDue='', originalLocalDue='', editingBase=null, reviewedBase=null, editBusy=false;

function taskFields(task){
  return {title:task.title,due:task.due??'',priority:task.priority??'normal'};
}
function setEditBusy(busy){
  editBusy=busy;
  for(const control of editForm.elements)control.disabled=busy;
  editSave.disabled=busy||!editConflict.hidden;
  editRetry.disabled=busy||!reviewedBase;
}
function hideEditConflict(){
  editConflict.hidden=true;
  $('edit-comparison').hidden=true;
  $('edit-saved-version').textContent='';
  reviewedBase=null;
}
function openEditor(task){
  editor.dataset.id=task.id;
  editingBase=taskFields(task);
  hideEditConflict();
  setEditBusy(false);
  editTitle.value=task.title;
  editPriority.value=editingBase.priority;
  editDue.value='';
  if(task.due){
    const date=new Date(task.due);
    if(!Number.isNaN(date.getTime())){
      editDue.value=new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,-1);
    }
  }
  originalDue=task.due||'';
  originalLocalDue=editDue.value;
  inform('edit-status','');
  editor.showModal();
  editTitle.select();
}
$('clear-date').onclick=()=>{
  editDue.value='';
  originalLocalDue=null;
  editDue.focus();
};
$('cancel-edit').onclick=()=>editor.close();
editor.oncancel=e=>{if(taskBusy||editBusy)e.preventDefault()};
editor.onclose=()=>$('edit-'+editor.dataset.id)?.focus();
editReview.onclick=async()=>{
  if(editBusy)return;
  setEditBusy(true);
  try{
    const latest=await call('/api/state');
    state.tasks=latest.tasks;
    renderTasks();
    const saved=latest.tasks.find(task=>task.id===editor.dataset.id);
    if(!saved)throw Error('El pendiente ya no está guardado.');
    reviewedBase=taskFields(saved);
    const date=saved.due?new Date(saved.due).toLocaleString('es-CO'):'Sin fecha';
    $('edit-saved-version').textContent='Versión guardada · '+saved.title+' · '+date+' · Prioridad '+taskPriorities[reviewedBase.priority];
    $('edit-comparison').hidden=false;
    inform('edit-status','Revisa la versión guardada. Tu borrador sigue en los campos.');
    $('edit-saved-version').focus();
  }catch(error){
    reviewedBase=null;
    $('edit-comparison').hidden=true;
    inform('edit-status',error.message,true);
  }finally{
    setEditBusy(false);
    if(!reviewedBase)editReview.focus();
  }
};
editRetry.onclick=()=>{
  if(reviewedBase&&editForm.reportValidity())saveEditedTask(reviewedBase);
};
editForm.onsubmit=event=>{
  event.preventDefault();
  if(editConflict.hidden)saveEditedTask(editingBase);
};
async function saveEditedTask(base){
  if(taskBusy||editBusy)return;
  const title=editTitle.value.trim(), id=editor.dataset.id;
  if(!title){
    inform('edit-status','Escribe un título.',true);
    editTitle.focus();
    return;
  }
  // Keep the draft's original UTC instant across retries, including repeated local hours.
  const due=editDue.value===originalLocalDue
    ?originalDue
    :editDue.value?new Date(editDue.value).toISOString():'';
  inform('edit-status','');
  setEditBusy(true);
  let failure;
  const saved=await taskRequest('/api/tasks/edit',{id,title,due,priority:editPriority.value,original:base},error=>{failure=error});
  if(saved)editor.close();
  else if(failure?.status===409){
    hideEditConflict();
    editConflict.hidden=false;
    inform('edit-status',failure.message,true);
  }else{
    inform('edit-status',$('task-status').textContent,true);
  }
  setEditBusy(false);
  if(!saved)(failure?.status===409?editReview:editTitle).focus();
}
const taskSearch=$('task-search'), taskClearSearch=$('task-clear-search');
function renderTasks(){
  $('count').textContent=state.tasks.filter(task=>!task.done).length+' abiertas';
  const list=$('task-list');list.replaceChildren();
  const filter=$('task-filter').value;
  const week=$('task-period').value==='week';
  const query=taskSearch.value.trim().normalize('NFC').toLocaleLowerCase('es-CO');
  taskClearSearch.disabled=!taskSearch.value;
  const today=new Date(), year=today.getFullYear(), month=today.getMonth(), day=today.getDate();
  const start=new Date(year,month,day).getTime(), end=new Date(year,month,day+7).getTime();
  const visible=state.tasks.filter(task=>{
    if(filter!=='all'&&!!task.done!==(filter==='done'))return false;
    if(query&&!task.title.normalize('NFC').toLocaleLowerCase('es-CO').includes(query))return false;
    if(!week)return true;
    const date=task.due?new Date(task.due).getTime():NaN;
    return date>=start&&date<end;
  });
  if($('task-order').value==='priority'){
    const rank=task=>priorityOrder.indexOf(taskFields(task).priority);
    visible.sort((a,b)=>rank(a)-rank(b));
  }
  const noMatches=state.tasks.length>0&&visible.length===0;
  inform('task-empty',state.tasks.length===0?'Añade tu primer pendiente.':noMatches?(week?'No hay pendientes para estos filtros en los próximos 7 días.':(query?'No hay pendientes para esta búsqueda.':'No hay pendientes con este estado.')):'');
  $('task-show-all').hidden=!noMatches;
  for(const task of visible){
    const li=document.createElement('li'), check=document.createElement('input'), label=document.createElement('label');
    check.type='checkbox';check.id='task-'+task.id;check.checked=!!task.done;check.disabled=taskBusy;
    label.htmlFor=check.id;label.className=task.done?'done':'';label.textContent=task.title;
    if(task.due){const t=document.createElement('time'),d=new Date(task.due);t.dateTime=task.due;t.textContent=Number.isNaN(d.getTime())?task.due:d.toLocaleString('es-CO');label.append(t)}
    check.addEventListener('change',async ()=>{
      const wasFocused=document.activeElement===check;
      await taskRequest('/api/tasks/toggle',{id:task.id});
      // The task may no longer belong to the active filter. Don't steal focus
      // if the user moved to another control while the request was pending.
      if(wasFocused&&document.activeElement===document.body){
        ($(check.id)||(query?taskSearch:$('task-filter'))).focus();
      }
    });
    const edit=document.createElement('button');
    edit.type='button';
    edit.id='edit-'+task.id;
    edit.textContent='Editar';
    edit.setAttribute('aria-label','Editar '+task.title);
    edit.disabled=taskBusy;
    edit.onclick=()=>openEditor(task);
    const details=document.createElement('div');
    details.className='task-details';
    details.append(label);
    if(task.priority&&task.priority!=='normal'){
      const priority=document.createElement('span');
      priority.className='task-priority';
      priority.textContent='Prioridad '+taskPriorities[task.priority];
      details.append(priority);
    }
    const timestamp=task.due?new Date(task.due).getTime():NaN;
    if(!task.done&&Number.isFinite(timestamp)){
      const badge=document.createElement('span');
      badge.id='task-overdue-'+task.id;
      badge.className='task-overdue';
      badge.dataset.timestamp=String(timestamp);
      badge.textContent='Vencido';
      badge.hidden=true;
      details.append(badge);
    }
    li.append(check,details,edit);list.append(li);
  }
  markOverdueTasks();
}
function markOverdueTasks(){
  const now=Date.now();
  for(const badge of $('task-list').querySelectorAll('.task-overdue')){
    const overdue=Number(badge.dataset.timestamp)<now;
    badge.hidden=!overdue;
    const checkbox=badge.parentElement.parentElement.querySelector('input');
    if(overdue)checkbox.setAttribute('aria-describedby',badge.id);
    else checkbox.removeAttribute('aria-describedby');
  }
}
window.addEventListener('focus',markOverdueTasks);
setInterval(markOverdueTasks,30000);
$('task-filter').addEventListener('change',renderTasks);
$('task-period').addEventListener('change',renderTasks);
$('task-order').addEventListener('change',renderTasks);
taskSearch.addEventListener('input',renderTasks);
function clearTaskSearch(){
  taskSearch.value='';
  taskSearch.focus();
  renderTasks();
}
taskClearSearch.addEventListener('click',clearTaskSearch);
taskSearch.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!event.isComposing&&taskSearch.value){
    event.preventDefault();
    clearTaskSearch();
  }
});
$('task-show-all').addEventListener('click',()=>{
  $('task-filter').value='all';
  $('task-period').value='all';
  taskSearch.value='';
  $('task-filter').focus();
  renderTasks();
});
function selectHint(){
  const p=providers.find(v=>v.id===$('provider').value);
  $('provider-info').textContent=!p?'':p.id==='demo'?'Modo de prueba local. No genera respuestas con IA.':p.id==='ollama'?'Modelo local: '+p.model:'Proveedor externo: '+p.model+' · revisa las condiciones y posibles cargos.';
}
async function taskRequest(path,body,onError){
  if(taskBusy||restoreBusy)return false;taskBusy=true;$('add').disabled=true;renderTasks();
  try{const j=await call(path,body);state.tasks=j.tasks;inform('task-status','Guardado.');return true}
  catch(e){inform('task-status',e.message,true);onError?.(e);return false}
  finally{taskBusy=false;$('add').disabled=false;renderTasks()}
}
$('chat').addEventListener('submit',async e=>{
  e.preventDefault();const value=$('message').value.trim();if(!value||$('send').disabled||restoreBusy)return;
  $('send').disabled=true;$('provider').disabled=true;inform('chat-status','Procesando…');
  try{const j=await call('/api/chat',{provider:$('provider').value,message:value});state.messages=j.messages;if($('message').value.trim()===value)$('message').value='';renderMessages();inform('chat-status','Respuesta guardada.')}
  catch(err){inform('chat-status',err.message,true)}
  finally{$('send').disabled=false;$('provider').disabled=false;$('message').focus()}
});
$('tasks').addEventListener('submit',async e=>{
  e.preventDefault();const title=$('title').value.trim();const input=$('due').value;
  if(!title)return;const due=input?new Date(input).toISOString():'';
  if(await taskRequest('/api/tasks',{title,due})){$('title').value='';$('due').value=''}
});
$('provider').addEventListener('change',()=>{selectHint();renderMessages()});
(async()=>{
  try{
    const [cfg,s]=await Promise.all([call('/api/config'),call('/api/state')]);providers=cfg.providers;state=s;setCatalogStatus('public',true);setCatalogStatus('youtube',cfg.youtube_enabled);setCatalogStatus('discord',cfg.discord_enabled);$('youtube-live').disabled=!cfg.youtube_enabled;$('discord-live').disabled=!cfg.discord_enabled;$('provider').replaceChildren();
    for(const p of providers){const opt=document.createElement('option');opt.value=p.id;opt.textContent=p.label+(p.enabled===false?' (sin configurar)':'');opt.disabled=p.enabled===false;$('provider').append(opt)}
    if(state.provider&&providers.some(p=>p.id===state.provider&&p.enabled!==false))$('provider').value=state.provider;
    selectHint();renderMessages();renderTasks();$('task-filter').disabled=false;$('task-period').disabled=false;$('task-order').disabled=false;taskSearch.disabled=false;$('add').disabled=false;$('provider').disabled=false;$('send').disabled=false;
  }catch(e){inform('chat-status',e.message,true)}
})();


// This queue is independent of chat: no model can schedule or execute a reminder.
const reminderLabels={scheduled:'Programado',paused:'Pausado',delivered:'Entregado',cancelled:'Cancelado'};
const reminderFrequency=$('reminder-frequency'), reminderZone=$('reminder-zone');
reminderFrequency.onchange=()=>{
  const recurring=Boolean(reminderFrequency.value);
  $('reminder-zone-label').hidden=!recurring;
  reminderZone.disabled=!recurring;
  reminderZone.required=recurring;
};
let reminderVersion=0, reminderSnapshot='', reminderBusy=false, reminderRows=null;
const reminderFilter=$('reminder-filter'), reminderSearch=$('reminder-search');
const reminderClearSearch=$('reminder-clear-search');
const reminderPageSize=20, reminderPages=$('reminder-pages');
const reminderPrev=$('reminder-prev'), reminderNext=$('reminder-next');
let reminderPage=0;
const reminderSummary=$('reminder-download-summary');
reminderSummary.addEventListener('click',()=>{
  if(reminderRows===null)return;
  const counts={scheduled:0,paused:0,delivered:0,cancelled:0};
  for(const {status} of reminderRows){
    if(Object.hasOwn(counts,status))counts[status]++;
  }
  const payload=JSON.stringify({version:1,counts},null,2)+'\n';
  const link=document.createElement('a');
  const url=URL.createObjectURL(new Blob([payload],{type:'application/json'}));
  link.href=url;
  link.download='super-dot-resumen-recordatorios.json';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),0);
});
function showReminders(rows){
  reminderRows=rows;
  reminderSummary.disabled=false;
  drawReminders();
}
function reminderHistory(reminder,local,open){
  const details=document.createElement('details'), summary=document.createElement('summary');
  details.className='reminder-history';
  details.open=open;
  summary.id='reminder-history-'+reminder.id;
  summary.textContent='Historial de avisos';
  summary.setAttribute('aria-label','Historial de avisos de '+reminder.title);
  details.append(summary);
  const receipts=reminder.receipts??(
    [reminder.last_scheduled_due,reminder.delivered_at].every(value=>Number.isFinite(Date.parse(value)))
      ?[{scheduled_due:reminder.last_scheduled_due,delivered_at:reminder.delivered_at}]:[]);
  if(!receipts.length){
    const empty=document.createElement('p');
    empty.textContent='Todavía no hay avisos registrados.';
    details.append(empty);
    return details;
  }
  const list=document.createElement('ol');
  for(const receipt of receipts.slice().reverse()){
    const item=document.createElement('li');
    const scheduled=document.createElement('time'), delivered=document.createElement('time');
    scheduled.dateTime=receipt.scheduled_due;
    scheduled.textContent=local(receipt.scheduled_due);
    delivered.dateTime=receipt.delivered_at;
    delivered.textContent=local(receipt.delivered_at);
    item.append('Programado: ',scheduled,' · Registrado: ',delivered);
    list.append(item);
  }
  details.append(list);
  return details;
}
function drawReminders(){
  const rows=reminderRows, filter=reminderFilter.value;
  const query=reminderSearch.value.trim().normalize('NFC').toLocaleLowerCase('es-CO');
  reminderClearSearch.disabled=!reminderSearch.value;
  if(rows===null)return;
  const signature=JSON.stringify([rows,filter,query,reminderPage]);
  if(signature===reminderSnapshot)return;
  const list=$('reminder-list'), entries=[];
  const openHistory=new Set(Array.from(list.querySelectorAll('.reminder-history[open] > summary'),summary=>summary.id));
  const scheduled=rows.filter(r=>r.status==='scheduled').sort((a,b)=>new Date(a.due)-new Date(b.due));
  const paused=rows.filter(r=>r.status==='paused');
  const finished=rows.filter(r=>r.status!=='scheduled'&&r.status!=='paused').reverse();
  const count=$('reminder-count'), matches=$('reminder-match-count');
  const overview=rows.length?
    scheduled.length+' programados · '+(paused.length?paused.length+' pausados · ':'')+finished.filter(r=>r.status==='delivered').length+' entregados':
    'No hay recordatorios todavía.';
  if(count.textContent!==overview)count.textContent=overview;
  const visible=[...scheduled,...paused,...finished].filter(r=>
    (!filter||r.status===filter)&&(!query||r.title.normalize('NFC').toLocaleLowerCase('es-CO').includes(query)));
  const narrowed=Boolean(filter||query)&&rows.length>0;
  const result=narrowed?(visible.length?`Mostrando ${visible.length} de ${rows.length} recordatorios.`:
    'No hay recordatorios que coincidan.'):'';
  matches.hidden=!narrowed;
  if(matches.textContent!==result)matches.textContent=result;
  const lastPage=Math.max(0,Math.ceil(visible.length/reminderPageSize)-1);
  reminderPage=Math.min(reminderPage,lastPage);
  reminderSnapshot=JSON.stringify([rows,filter,query,reminderPage]);
  const offset=reminderPage*reminderPageSize, end=Math.min(offset+reminderPageSize,visible.length);
  const hadPageFocus=reminderPages.contains(document.activeElement);
  reminderPages.hidden=lastPage===0;
  reminderPrev.setAttribute('aria-disabled',String(reminderPage===0));
  reminderNext.setAttribute('aria-disabled',String(reminderPage===lastPage));
  const range=$('reminder-page-range');
  const rangeText=lastPage?`${offset+1}–${end} de ${visible.length} recordatorios que coinciden.`:'';
  if(range.textContent!==rangeText)range.textContent=rangeText;
  for(const r of visible.slice(offset,end)){
    const li=document.createElement('li'), title=document.createElement('strong'), detail=document.createElement('span');
    title.textContent=r.title;
    const local=value=>{
      const date=new Date(value);
      try{return date.toLocaleString('es-CO',r.schedule?{timeZone:r.schedule.zone}:{})}
      catch(error){if(error instanceof RangeError)return value+' (UTC)';throw error}
    };
    const mode=r.schedule
      ?(r.schedule.frequency==='daily'?'Diaria':'Semanal')+' ('+r.schedule.zone+')'
      :'Una vez';
    const next=r.status==='scheduled'?' · Próximo aviso: '+local(r.due):r.status==='paused'?'':' · '+local(r.due);
    detail.textContent=reminderLabels[r.status]+' · '+mode+next+
      (r.last_scheduled_due?' · Último aviso programado: '+local(r.last_scheduled_due):'')+
      (r.delivered_at?' · Registrado: '+local(r.delivered_at):'');
    li.append(title,detail);
    if(r.schedule&&(r.status==='scheduled'||r.status==='paused')){
      const button=document.createElement('button');button.type='button';button.id='reminder-toggle-'+r.id;
      const pausing=r.status==='scheduled';
      button.textContent=pausing?'Pausar':'Reanudar';
      button.setAttribute('aria-label',button.textContent+' recordatorio '+r.title);
      button.onclick=()=>mutateReminder('/api/reminders/'+(pausing?'pause':'resume'),{id:r.id},
        pausing?'Recordatorio pausado.':'Recordatorio reanudado.');
      li.append(button);
    }
    if(r.status==='scheduled'||r.status==='paused'){
      const button=document.createElement('button');button.type='button';
      button.textContent='Cancelar';button.setAttribute('aria-label','Cancelar recordatorio '+r.title);
      button.onclick=()=>mutateReminder('/api/reminders/cancel',{id:r.id},'Recordatorio cancelado.');
      li.append(button);
    }
    if(r.schedule)li.append(reminderHistory(r,local,openHistory.has('reminder-history-'+r.id)));
    entries.push(li);
  }
  const focused=list.contains(document.activeElement)?document.activeElement:null;
  list.replaceChildren(...entries);
  const fallback=filter?reminderFilter:query?reminderSearch:$('reminder-add');
  if(focused)($(focused.id)||fallback).focus();
  if(hadPageFocus&&reminderPages.hidden)(filter?reminderFilter:reminderSearch).focus();
}
function resetReminderPage(){
  reminderPage=0;
  drawReminders();
}
reminderFilter.addEventListener('change',resetReminderPage);
reminderSearch.addEventListener('input',resetReminderPage);
for(const [button,step] of [[reminderPrev,-1],[reminderNext,1]]){
  button.addEventListener('click',()=>{
    if(button.getAttribute('aria-disabled')==='true')return;
    reminderPage+=step;
    drawReminders();
  });
}
reminderClearSearch.addEventListener('click',()=>{
  reminderSearch.value='';
  reminderSearch.focus();
  resetReminderPage();
});
async function refreshReminders(){
  if(reminderBusy||document.hidden)return;
  const version=++reminderVersion;
  try{
    const data=await call('/api/reminders');
    if(version===reminderVersion)showReminders(data.reminders);
  }catch(e){if(version===reminderVersion)inform('reminder-status',e.message,true)}
}
async function mutateReminder(path,body,message='Recordatorio programado.'){
  if(reminderBusy)return false;
  reminderBusy=true;++reminderVersion;
  try{
    showReminders((await call(path,body)).reminders);
    inform('reminder-status',message);
    return true;
  }catch(e){inform('reminder-status',e.message,true);return false}
  finally{reminderBusy=false}
}
$('reminder-form').addEventListener('submit',async event=>{
  event.preventDefault();
  const title=$('reminder-title').value.trim(), input=$('reminder-time').value;
  if(!title||!input){inform('reminder-status','Escribe el texto y elige la fecha y hora.',true);return;}
  const body={title};
  if(reminderFrequency.value){
    body.schedule={frequency:reminderFrequency.value,zone:reminderZone.value.trim(),anchor:input};
  }else{
    const date=new Date(input);
    if(Number.isNaN(date.getTime())){inform('reminder-status','Elige una fecha y hora válidas.',true);return;}
    const local=new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
    if(local!==input.slice(0,16)){inform('reminder-status','Esa hora no existe en tu zona horaria. Elige otra.',true);return;}
    body.due=date.toISOString();
  }
  if(await mutateReminder('/api/reminders',body)){
    if($('reminder-title').value.trim()===title)$('reminder-title').value='';
    if($('reminder-time').value===input)$('reminder-time').value='';
  }
});
document.addEventListener('visibilitychange',refreshReminders);
(async function remindersLoop(){await refreshReminders();setTimeout(remindersLoop,5000)})();



const restoreFile=$('restore-file'), restoreActions=$('restore-actions');
let restoreVersion=0, restoreDraft=null, restoreBusy=false;
function clearRestore(){
  ++restoreVersion;restoreDraft=null;restoreFile.value='';restoreActions.hidden=true;
}
restoreFile.addEventListener('change',async()=>{
  const version=++restoreVersion, selected=restoreFile.files[0];
  restoreActions.hidden=true;restoreDraft=null;
  inform('restore-status',selected?'Validando la copia…':'');
  if(!selected)return;
  try{
    if(selected.size>16*1024*1024)throw Error('La copia supera los 16 MB.');
    let backup;
    try{backup=JSON.parse(await selected.text());}catch{throw Error('El archivo no es JSON válido.');}
    if(version!==restoreVersion)return;
    const preview=await call('/api/restore/preview',{backup});
    if(version!==restoreVersion)return;
    restoreDraft={backup,revision:preview.revision};
    const count=(n,singular)=>n+' '+singular+(n===1?'':'s');
    const summary=counts=>count(counts.messages,'mensaje')+' y '+count(counts.tasks,'pendiente');
    inform('restore-status','Copia: '+summary(preview.backup)+'. Datos actuales: '+summary(preview.current)+'. Aún no se ha reemplazado nada.');
    restoreActions.hidden=false;
  }catch(e){
    if(version!==restoreVersion)return;
    clearRestore();inform('restore-status',e.message+' No se cambió tu lista.',true);
  }
});
$('restore-cancel').onclick=()=>{
  if(restoreBusy)return;
  clearRestore();inform('restore-status','Restauración cancelada. Tus datos no cambiaron.');restoreFile.focus();
};
$('restore-apply').onclick=async()=>{
  if(!restoreDraft||restoreBusy)return;
  if(taskBusy||$('send').disabled){
    inform('restore-status','Espera a que se guarde la acción en curso y luego vuelve a confirmar.',true);return;
  }
  restoreBusy=true;
  restoreFile.disabled=$('restore-cancel').disabled=$('restore-apply').disabled=true;
  try{
    const restored=await call('/api/restore/apply',restoreDraft);
    state.messages=restored.messages;state.tasks=restored.tasks;
    if(editor.open)editor.close();
    renderMessages();renderTasks();
    clearRestore();
    inform('restore-status','Copia restaurada. Tus recordatorios no cambiaron.');
  }catch(e){
    clearRestore();inform('restore-status',e.message,true);
  }finally{
    restoreBusy=false;
    restoreFile.disabled=$('restore-cancel').disabled=$('restore-apply').disabled=false;
    restoreFile.focus();
  }
};



const githubRepo=$('github-repository'), rememberButton=$('github-remember');
let githubReceipt=null, guideBusy=false;
function renderGuides(guides){
  const list=$('guide-list');
  const hadFocus=list.contains(document.activeElement);
  list.replaceChildren();
  for(const guide of guides){
    const row=document.createElement('li'), title=document.createElement('strong'), controls=document.createElement('div');
    title.textContent=guide.title===guide.repository?guide.title:guide.title+' · '+guide.repository;
    const reuse=document.createElement('button');
    reuse.type='button';reuse.textContent='Reutilizar';
    reuse.setAttribute('aria-label','Reutilizar guía de '+guide.repository);
    reuse.onclick=()=>{
      clearLookup();
      githubRepo.value=guide.repository;githubRepo.focus();
      inform('guide-status','Guía cargada. Pulsa Consultar GitHub si quieres volver a verificar.');
    };
    const remove=document.createElement('button');
    remove.type='button';remove.textContent='Quitar guía';
    remove.setAttribute('aria-label','Quitar guía de '+guide.repository);
    remove.onclick=()=>saveGuide('/api/tool-guides/remove',{id:guide.id},'Guía retirada.');
    const edit=document.createElement('button');
    edit.type='button';edit.textContent='Revisar y editar';
    edit.setAttribute('aria-label','Revisar y editar guía de '+guide.repository);
    edit.onclick=()=>openGuideEditor(guide,edit);
    controls.append(reuse,edit,remove);row.append(title,controls);list.append(row);
  }
  if(hadFocus)githubRepo.focus();
}
function clearLookup(){
  githubReceipt=null;rememberButton.hidden=true;$('github-result').replaceChildren();
  inform('github-status','');
}
githubRepo.addEventListener('input',clearLookup);
$('github-form').addEventListener('submit',async event=>{
  event.preventDefault();
  const repository=githubRepo.value.trim(), submit=$('github-lookup');
  if(!repository||submit.disabled)return;
  clearLookup();submit.disabled=true;inform('github-status','Consultando solo datos públicos…');
  try{
    const {result,receipt}=await call('/api/tools/github',{repository});
    if(githubRepo.value.trim()!==repository)return;
    const link=document.createElement('a');
    link.href='https://github.com/'+result.repository;link.textContent=result.repository;
    $('github-result').append(link,' · Rama: '+result.branch+' · Estrellas: '+result.stars);
    githubReceipt=receipt;rememberButton.hidden=false;
    inform('github-status','Repositorio público verificado.');
  }catch(e){if(githubRepo.value.trim()===repository)inform('github-status',e.message,true)}
  finally{submit.disabled=false}
});
const skillPreviewLimit=64*1024;
function parseSkillPreview(source){
  if(source.length>skillPreviewLimit||new TextEncoder().encode(source).length>skillPreviewLimit){
    throw Error('La guía supera el límite de 64 KiB.');
  }
  if(!source.isWellFormed()||source.includes('\0'))throw Error('Usa texto UTF-8 válido.');
  const lines=source.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').split('\n');
  const end=lines.indexOf('---',1);
  if(lines[0]!=='---'||end<2)throw Error('Se requiere un encabezado entre dos líneas ---.');
  const fields=new Map();
  let previous;
  for(const line of lines.slice(1,end)){
    if(!line.trim()||line.trimStart().startsWith('#'))continue;
    if(/^ +\S/.test(line)&&previous&&previous!=='name'&&previous!=='description')continue;
    const field=/^([a-z][a-z0-9-]*):(?:[ \t]+(.*)|$)/.exec(line);
    if(!field||fields.has(field[1]))throw Error('El encabezado contiene campos inválidos o repetidos.');
    previous=field[1];
    fields.set(previous,(field[2]||'').trim());
  }
  function scalar(key){
    const raw=fields.get(key)||'';
    if(/^'(?:[^']|'')*'$/.test(raw))return raw.slice(1,-1).replace(/''/g,"'");
    if(raw.startsWith('"')){
      try{return JSON.parse(raw)}catch{throw Error('Hay un valor entre comillas inválido.')}
    }
    if(/^[\[\]{},&*!|>'"%@#]/.test(raw)||/:\s/.test(raw)){
      throw Error('Usa nombre y descripción de una sola línea.');
    }
    return raw.replace(/[ \t]+#.*$/,'');
  }
  const name=scalar('name'), description=scalar('description');
  if(!name.trim()||name.length>64||/[\x00-\x1f\x7f]/.test(name)){
    throw Error('El nombre debe tener de 1 a 64 caracteres en una línea.');
  }
  if(!description.trim()||description.length>1024||/[\x00-\x1f\x7f]/.test(description)){
    throw Error('La descripción debe tener de 1 a 1024 caracteres en una línea.');
  }
  const body=lines.slice(end+1).join('\n');
  if(!body.trim())throw Error('La guía debe incluir instrucciones.');
  return {name,description,body};
}
let skillPreviewRequest=0;
const skillFile=$('skill-file'), skillText=$('skill-text');
async function showSkillPreview(read){
  const request=++skillPreviewRequest;
  const result=$('skill-preview-result');
  result.hidden=true;
  inform('skill-preview-status','');
  try{
    const {name,description,body}=parseSkillPreview(await read());
    if(request!==skillPreviewRequest)return;
    $('skill-preview-name').textContent=name;
    $('skill-preview-description').textContent=description;
    $('skill-preview-body').textContent=body;
    result.hidden=false;
    inform('skill-preview-status','Solo vista previa. Guía lista para revisar.');
  }catch(error){
    if(request===skillPreviewRequest)inform('skill-preview-status',error.message,true);
  }
}
skillFile.addEventListener('change',()=>{
  const file=skillFile.files[0];
  if(!file)return;
  skillFile.value='';
  showSkillPreview(async()=>{
    if(file.size>skillPreviewLimit)throw Error('La guía supera el límite de 64 KiB.');
    try{return new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())}
    catch{throw Error('No se pudo leer el archivo como UTF-8.')}
  });
});
$('skill-preview-form').addEventListener('submit',event=>{
  event.preventDefault();
  showSkillPreview(()=>skillText.value);
});

const guideEditor=$('guide-editor'), guideRepo=$('guide-repository');
const guideEditorFields=$('guide-editor-fields'), guideEditorStatus='guide-editor-status';
const guideVerify=$('guide-verify');
const guideStepInputs=Array.from(guideEditor.querySelectorAll('input[type=checkbox][value]'));
let editedGuide=null, guideProof=null, guideCheck=0, guideOpener=null;

function updateGuideVerification(){
  guideCheck++;
  guideProof=null;
  const changed=guideRepo.value.trim().toLowerCase()!==editedGuide.repository.toLowerCase();
  guideVerify.hidden=!changed;
  guideVerify.disabled=false;
  inform(guideEditorStatus,changed?'Verifica el nuevo repositorio antes de guardar.':'');
}
function openGuideEditor(guide,opener){
  editedGuide=guide;
  guideOpener=opener;
  $('guide-title').value=guide.title;
  guideRepo.value=guide.repository;
  $('guide-criterion').value=guide.criterion;
  for(const input of guideStepInputs)input.checked=guide.steps.includes(input.value);
  updateGuideVerification();
  guideEditor.showModal();
}
guideRepo.addEventListener('input',updateGuideVerification);
guideVerify.onclick=async()=>{
  if(!guideRepo.reportValidity())return;
  const check=++guideCheck, repository=guideRepo.value.trim();
  guideProof=null;
  guideVerify.disabled=true;
  inform(guideEditorStatus,'Consultando solo datos públicos…');
  try{
    const result=await call('/api/tools/github',{repository,guide_id:editedGuide.id});
    if(check!==guideCheck)return;
    if(result.result.repository.toLowerCase()!==repository.toLowerCase()){
      throw Error('GitHub devolvió un repositorio distinto.');
    }
    guideProof=result.receipt;
    inform(guideEditorStatus,'Nuevo repositorio verificado.');
  }catch(error){
    if(check===guideCheck)inform(guideEditorStatus,error.message,true);
  }finally{
    if(check===guideCheck)guideVerify.disabled=false;
  }
};
$('guide-editor-cancel').onclick=()=>guideEditor.close();
guideEditor.oncancel=event=>{if(guideEditorFields.disabled)event.preventDefault()};
guideEditor.onclose=()=>{
  guideCheck++;
  guideProof=null;
  if(guideOpener.isConnected)guideOpener.focus();
  else $('guide-list').querySelector('button')?.focus();
};
$('guide-editor-form').onsubmit=async event=>{
  event.preventDefault();
  if(guideBusy||guideEditorFields.disabled)return;
  const repository=guideRepo.value.trim();
  if(repository.toLowerCase()!==editedGuide.repository.toLowerCase()&&!guideProof){
    inform(guideEditorStatus,'Verifica el nuevo repositorio antes de guardar.',true);
    guideVerify.focus();
    return;
  }
  guideBusy=true;
  guideEditorFields.disabled=true;
  try{
    const result=await call('/api/tool-guides/edit',{
      id:editedGuide.id, original:editedGuide, repository,
      title:$('guide-title').value, criterion:$('guide-criterion').value,
      steps:['consultar',...guideStepInputs.filter(input=>input.checked).map(input=>input.value)],
      receipt:guideProof
    });
    renderGuides(result.guides);
    inform('guide-status','Cambios guardados en este equipo.');
    guideEditor.close();
  }catch(error){
    inform(guideEditorStatus,error.message,true);
  }finally{
    guideBusy=false;
    guideEditorFields.disabled=false;
  }
};

async function saveGuide(path,body,message){
  if(guideBusy)return;
  guideBusy=true;
  try{renderGuides((await call(path,body)).guides);inform('guide-status',message)}
  catch(e){inform('guide-status',e.message,true)}
  finally{guideBusy=false}
}
rememberButton.onclick=()=>{
  if(githubReceipt)saveGuide('/api/tool-guides',{receipt:githubReceipt},'Guía guardada en este equipo.');
};
(async()=>{
  try{renderGuides((await call('/api/tool-guides')).guides)}
  catch(e){inform('guide-status',e.message,true)}
})();

const demoForm=$('demo-write-form'), demoInputs=$('demo-write-inputs');
const demoReview=$('demo-review'), demoDestination=$('demo-destination');
const demoContent=$('demo-content'), demoStatus='demo-write-status';
const demoHeading=$('demo-review-heading'), demoActions=$('demo-review-actions');
let demoApproval=null, demoBusy=false;

demoForm.onsubmit=async event=>{
  event.preventDefault();
  if(demoBusy||demoApproval)return;
  const draft={destination:demoDestination.value,content:demoContent.value};
  demoBusy=true;
  demoInputs.disabled=true;
  inform(demoStatus,'');
  try{
    demoApproval=await call('/api/demo-write/preview',draft);
    const details=$('demo-details');
    details.replaceChildren();
    for(const [label,key] of Object.entries({
      Herramienta:'tool',Destino:'destination',Acción:'action',Texto:'content'
    })){
      const term=document.createElement('dt'), value=document.createElement('dd');
      term.textContent=label;
      value.textContent=demoApproval.proposal[key];
      details.append(term,value);
    }
    demoHeading.textContent='Vista previa de la acción';
    demoActions.hidden=false;
    demoReview.hidden=false;
    demoHeading.focus();
  }catch(error){
    demoInputs.disabled=false;
    demoDestination.focus();
    inform(demoStatus,error.message,true);
  }finally{
    demoBusy=false;
  }
};

async function finishDemoWrite(step,keepDraft=false){
  if(demoBusy||!demoApproval)return;
  demoBusy=true;
  const buttons=Array.from(demoReview.querySelectorAll('button'));
  buttons.forEach(button=>button.disabled=true);
  try{
    const result=await call('/api/demo-write/'+step,demoApproval);
    demoApproval=null;
    demoReview.hidden=step!=='confirm';
    demoActions.hidden=true;
    demoInputs.disabled=false;
    if(!keepDraft)demoForm.reset();
    if(step==='confirm'){
      demoHeading.textContent='Recibo de la acción simulada';
      demoHeading.focus();
      inform(demoStatus,'Recibo simulado '+result.receipt.id+'. No se envió nada.');
    }else{
      demoDestination.focus();
      inform(demoStatus,keepDraft?'Edita la nota y genera otra vista previa.':'Simulación cancelada.');
    }
  }catch(error){
    inform(demoStatus,error.message,true);
    if(error.status===409){
      demoApproval=null;
      demoReview.hidden=true;
      demoActions.hidden=true;
      demoInputs.disabled=false;
      demoDestination.focus();
    }else{
      demoHeading.focus();
    }
  }finally{
    buttons.forEach(button=>button.disabled=false);
    demoBusy=false;
  }
}
$('demo-confirm').onclick=()=>finishDemoWrite('confirm');
$('demo-edit').onclick=()=>finishDemoWrite('cancel',true);
$('demo-cancel').onclick=()=>finishDemoWrite('cancel');

const youtubeForm=$('youtube-form'), youtubeHandle=$('youtube-handle');
const youtubeLive=$('youtube-live'), youtubeStatus='youtube-status', youtubeResult=$('youtube-result');
let youtubeRevision=0;
youtubeForm.addEventListener('input',()=>{
  youtubeRevision++;
  youtubeResult.replaceChildren();
  inform(youtubeStatus,'');
});
youtubeForm.onsubmit=async event=>{
  event.preventDefault();
  const submit=$('youtube-submit');
  if(submit.disabled)return;
  const revision=++youtubeRevision, mode=youtubeLive.checked?'live':'demo';
  submit.disabled=true;
  youtubeResult.replaceChildren();
  inform(youtubeStatus,mode==='demo'?'Consultando datos ficticios…':'Consultando YouTube…');
  try{
    const {channel}=await call('/api/tools/youtube',{handle:youtubeHandle.value.trim(),mode});
    if(revision!==youtubeRevision)return;
    if(!channel){
      inform(youtubeStatus,mode==='demo'?'Canal ficticio no encontrado. Prueba @superdot-demo.':'Canal público no encontrado.');
      return;
    }
    const link=document.createElement(mode==='demo'?'span':'a');
    if(mode==='live')link.href=channel.url;
    link.textContent=channel.url;
    youtubeResult.append(channel.name,' · ',channel.id,' · ',link);
    inform(youtubeStatus,mode==='demo'?'Resultado ficticio de demostración.':'Canal público encontrado.');
  }catch(error){
    if(revision===youtubeRevision)inform(youtubeStatus,error.message,true);
  }finally{
    submit.disabled=false;
  }
};

const discordForm=$('discord-form'), discordLive=$('discord-live');
const discordResult=$('discord-result'), discordStatus='discord-status';
let discordRevision=0;
discordForm.addEventListener('input',()=>{
  discordRevision++;
  discordResult.replaceChildren();
  inform(discordStatus,'');
});
discordForm.onsubmit=async event=>{
  event.preventDefault();
  const submit=$('discord-submit');
  if(submit.disabled)return;
  const revision=++discordRevision, mode=discordLive.checked?'live':'demo';
  submit.disabled=true;
  discordResult.replaceChildren();
  inform(discordStatus,mode==='demo'?'Consultando datos ficticios…':'Consultando Discord…');
  try{
    const {channel}=await call('/api/tools/discord',{id:$('discord-channel').value.trim(),mode});
    if(revision!==discordRevision)return;
    if(!channel){
      inform(discordStatus,'Canal ficticio no encontrado.');
      return;
    }
    const types={0:'Texto',2:'Voz',4:'Categoría',5:'Anuncios',13:'Escenario',15:'Foro',16:'Multimedia'};
    for(const [label,text] of [['Nombre',channel.name],['ID',channel.id],['Tipo',types[channel.type]]]){
      const term=document.createElement('dt'), value=document.createElement('dd');
      term.textContent=label;
      value.textContent=text;
      discordResult.append(term,value);
    }
    inform(discordStatus,mode==='demo'?'Resultado ficticio de demostración.':'Canal de servidor encontrado.');
  }catch(error){
    if(revision===discordRevision)inform(discordStatus,error.message,true);
  }finally{
    submit.disabled=false;
  }
};

function filterCatalog(){
  const selected=$('catalog-filter').value;
  for(const entry of $('catalog-items').children){
    entry.hidden=Boolean(selected&&entry.dataset.status!==selected);
  }
}
function setCatalogStatus(tool,enabled){
  const label=$('catalog-'+tool);
  label.textContent=enabled===null?'Sin verificar':enabled?'Listo':'Requiere configuración';
  label.closest('li').dataset.status=label.textContent;
  filterCatalog();
}
$('catalog-filter').onchange=filterCatalog;

const accountStart=$('github-account-start'), accountPoll=$('github-account-poll');
const accountDisconnect=$('github-account-disconnect'), accountStatus='github-account-status';
let accountBusy=false, accountTimer, expiryTimer;
const accessLoad=$('github-access-load'), accessInstalls=$('github-installations');
const accessRepos=$('github-owned'), accessHeading=$('github-owned-heading');
const accessStatus='github-access-status';
let accessConnected=false, accessBusy=false, accessGeneration=0;
function renderAccess(account){
  const connected=account.status==='connected';
  if(!connected){
    accessGeneration++;
    accessInstalls.replaceChildren();
    accessRepos.replaceChildren();
    accessHeading.hidden=true;
    inform(accessStatus,'Conecta tu cuenta de GitHub para consultar.');
  }else if(!accessConnected){
    inform(accessStatus,'Selecciona Consultar instalaciones personales.');
  }
  accessConnected=connected;
  updateAccessButtons();
}
function updateAccessButtons(){
  accessLoad.disabled=!accessConnected||accessBusy;
  for(const button of accessInstalls.querySelectorAll('button'))button.disabled=accessLoad.disabled;
}
async function loadGitHubAccess(installation){
  if(!accessConnected||accessBusy)return;
  const generation=accessGeneration;
  accessBusy=true;
  if(!installation)accessInstalls.replaceChildren();
  accessRepos.replaceChildren();
  accessHeading.hidden=true;
  updateAccessButtons();
  inform(accessStatus,'Consultando GitHub…');
  try{
    const result=installation
      ?await call('/api/github-account/repositories',{installation_id:installation.id})
      :await call('/api/github-account/installations',{});
    if(generation!==accessGeneration)return;
    const limit=result.truncated?' Hay más resultados fuera de la primera página.':'';
    if(installation){
      for(const repo of result.repositories){
        const item=document.createElement('li');
        const visibility={public:'público',private:'privado',internal:'interno'}[repo.visibility];
        item.textContent=repo.name+' · '+visibility;
        accessRepos.append(item);
      }
      accessHeading.textContent='Repositorios de la instalación '+installation.id;
      accessHeading.hidden=false;
      accessHeading.focus();
      inform(accessStatus,(result.repositories.length?'Repositorios propios encontrados.':'No hay repositorios propios disponibles en esta página.')+limit);
    }else{
      for(const row of result.installations){
        const item=document.createElement('li'), button=document.createElement('button');
        const scope=row.selection==='all'?'todos':'seleccionados';
        button.type='button';
        button.textContent='Consultar repositorios de la instalación '+row.id;
        button.onclick=()=>loadGitHubAccess(row);
        item.append(row.account+' · Personal activa · '+scope+' ',button);
        accessInstalls.append(item);
      }
      inform(accessStatus,(result.installations.length?'Instalaciones personales activas.':'No hay instalaciones personales activas en esta página.')+limit);
    }
  }catch(error){
    if(generation===accessGeneration)inform(accessStatus,error.message,true);
  }finally{
    accessBusy=false;
    updateAccessButtons();
    if(generation===accessGeneration&&!installation){
      (accessInstalls.querySelector('button')||accessLoad).focus();
    }
  }
}
accessLoad.onclick=()=>loadGitHubAccess();

function renderAccount(account){
  renderAccess(account);
  clearTimeout(accountTimer);
  clearTimeout(expiryTimer);
  if(account.expires_in>0){
    expiryTimer=setTimeout(()=>{
      $('github-account-device').hidden=true;
      $('github-account-code').textContent='';
      inform(accountStatus,'Comprobando la vigencia de la sesión…');
      accountAction();
    },account.expires_in*1000);
  }
  setCatalogStatus('github',account.status==='error'?null:account.enabled);
  const pending=account.status==='pending', connected=account.status==='connected';
  accountStart.disabled=!account.enabled||pending||connected;
  accountPoll.disabled=account.retry_in>0;
  $('github-account-device').hidden=!pending;
  $('github-account-code').textContent=pending?account.user_code:'';
  accountDisconnect.hidden=!pending&&!connected;
  accountDisconnect.disabled=false;
  const statuses={
    disconnected:account.enabled?'Cuenta desconectada.':'Requiere configurar una GitHub App en el servidor.',
    pending:'Esperando autorización en GitHub.',
    connected:'Identidad verificada: '+account.login,
    expired:'La conexión o el código caducó. Inicia otra autorización.',
    error:'La autorización no se completó.'
  };
  inform(accountStatus,account.message||statuses[account.status],account.status==='error');
  if(pending&&account.retry_in>0){
    accountTimer=setTimeout(()=>{if(!accountBusy)accountPoll.disabled=false},account.retry_in*1000);
  }
}
async function accountAction(action){
  if(accountBusy)return;
  accountBusy=true;
  if(action==='disconnect')renderAccess({status:'disconnected'});
  for(const button of [accountStart,accountPoll,accountDisconnect])button.disabled=true;
  try{
    const account=action?await call('/api/github-account/'+action,{}):await call('/api/github-account');
    renderAccount(account);
    if(action){
      if(account.status==='pending')$('github-account-device').querySelector('a').focus();
      else if(account.status==='connected')accountDisconnect.focus();
      else accountStart.focus();
    }
  }catch(error){
    renderAccount({status:'error',enabled:false});
    inform(accountStatus,'No se pudo verificar la sesión local. Recarga para volver a comprobarla.',true);
  }finally{
    accountBusy=false;
  }
}
accountStart.onclick=()=>accountAction('start');
accountPoll.onclick=()=>accountAction('poll');
accountDisconnect.onclick=()=>accountAction('disconnect');
accountAction();

const draftEndpoint='/api/connector-drafts';
const draftSelection=$('connector-selection'), draftActivities=$('connector-activities');
const draftFeedback='connector-feedback', draftForm=$('connector-find');
const draftSave=$('connector-save'), draftApprove=$('connector-approve'), draftRevoke=$('connector-revoke');
const draftStates={draft:'Sin aprobar',approved_demo:'Aprobado en Demo',revoked:'Aprobación simulada revocada'};
const draftReference=$('connector-reference'), draftCreate=$('connector-create');
let connectorDrafts=[], connectorDraft=null, draftBusy=false, reviewedReference=null;

function studySummary(manifest){
  if(manifest.verification==='official_docs_reviewed'){
    return manifest.source.title+' v'+manifest.source.version+' · Revisada el '+manifest.source.reviewed_on+
      ' · Ficha estática. Operaciones no probadas en este estudio. Revisa la vigencia antes de usarla. · Dominio propuesto: '+manifest.domains.join(', ');
  }
  return manifest.source.title+' v'+manifest.source.version+' · '+manifest.source.url+
    ' · Dominio propuesto: '+manifest.domains.join(', ');
}
function renderStudyEvidence(list,manifest,includeDemo){
  list.replaceChildren();
  for(const operation of manifest.operations){
    if(!operation.evidence&&!includeDemo)continue;
    const item=document.createElement('li');
    item.textContent=operation.label+' · '+operation.permission;
    if(operation.endpoint)item.append(' · '+operation.endpoint);
    if(operation.evidence&&/^https:\/\/docs\.github\.com\/en\/rest\/repos\/(repos#get-a-repository|contents#get-a-repository-readme)$/.test(operation.evidence)){
      const link=document.createElement('a');
      link.href=operation.evidence;
      link.textContent='Fuente oficial: '+operation.label;
      item.append(' · ',link);
    }
    list.append(item);
  }
}
function clearStudyPreview(){
  reviewedReference=null;
  $('connector-preview').hidden=true;
}

function selectedActivities(){
  return Array.from(draftActivities.querySelectorAll('input:checked'),input=>input.value);
}
function updateDraftControls(){
  const selection=selectedActivities();
  const unchanged=connectorDraft&&JSON.stringify(selection)===JSON.stringify(connectorDraft.scope);
  draftSave.disabled=draftBusy||!connectorDraft||(unchanged&&connectorDraft.status==='draft');
  draftApprove.disabled=draftBusy||!unchanged||!selection.length||connectorDraft.status!=='draft';
  draftRevoke.disabled=draftBusy||connectorDraft?.status!=='approved_demo';
  draftActivities.disabled=draftBusy;
  draftCreate.disabled=draftBusy||!reviewedReference;
  draftSelection.disabled=draftBusy;
  $('connector-refresh').disabled=draftBusy;
  for(const field of draftForm.elements)field.disabled=draftBusy;
  if(connectorDraft){
    const state=draftStates[connectorDraft.status]+' · Revisión '+connectorDraft.revision;
    $('connector-state').textContent=unchanged?state:'Cambios sin guardar · Estado guardado: '+state;
  }
}
function renderConnectorDraft(id){
  draftSelection.replaceChildren(new Option('Seleccionar borrador',''));
  for(const draft of connectorDrafts){
    draftSelection.add(new Option(draft.manifest.provider+' · '+draft.id.slice(0,8),draft.id));
  }
  connectorDraft=connectorDrafts.find(draft=>draft.id===id)||null;
  draftSelection.value=connectorDraft?.id||'';
  $('connector-review').hidden=!connectorDraft;
  draftActivities.replaceChildren();
  if(connectorDraft){
    const manifest=connectorDraft.manifest;
    $('connector-review-title').textContent=manifest.provider;
    $('connector-source').textContent=studySummary(manifest);
    renderStudyEvidence($('connector-review-evidence'),manifest,false);
    const legend=document.createElement('legend');
    legend.textContent='Actividades y permisos propuestos';
    draftActivities.append(legend);
    for(const operation of manifest.operations){
      const input=document.createElement('input'), label=document.createElement('label');
      input.type='checkbox';
      input.value=operation.id;
      input.checked=connectorDraft.scope.includes(operation.id);
      label.append(input,' '+operation.label+' · '+operation.permission);
      draftActivities.append(label);
    }
  }
  updateDraftControls();
}
async function runDraftAction(action, body){
  if(draftBusy)return;
  draftBusy=true;
  updateDraftControls();
  inform(draftFeedback,'');
  try{
    const result=action?await call(draftEndpoint+'/'+action,body):await call(draftEndpoint);
    if(result.verification==='unverified'){
      inform(draftFeedback,'Sin verificar. El nombre o enlace no está en el catálogo local.',true);
      return;
    }
    if(result.manifest){
      reviewedReference=body.reference;
      $('connector-preview-title').textContent=result.manifest.provider;
      $('connector-preview-source').textContent=studySummary(result.manifest);
      renderStudyEvidence($('connector-preview-operations'),result.manifest,true);
      $('connector-preview').hidden=false;
      $('connector-preview-title').focus();
    }else if(result.draft){
      if(action==='create')clearStudyPreview();
      const index=connectorDrafts.findIndex(draft=>draft.id===result.draft.id);
      if(index<0)connectorDrafts.push(result.draft);
      else connectorDrafts[index]=result.draft;
      renderConnectorDraft(result.draft.id);
      $('connector-review-title').focus();
      const messages={
        create:'Borrador creado para revisar.',edit:'Actividades guardadas. Revisa y confirma el nuevo alcance.',
        approve:'Aprobación simulada registrada para las actividades mostradas.',
        revoke:'Aprobación simulada revocada.'
      };
      inform(draftFeedback,messages[action]);
    }else{
      connectorDrafts=result.drafts;
      renderConnectorDraft(connectorDraft?.id);
    }
  }catch(error){
    inform(draftFeedback,error.message,true);
  }finally{
    draftBusy=false;
    updateDraftControls();
  }
}
draftForm.onsubmit=event=>{
  event.preventDefault();
  clearStudyPreview();
  runDraftAction('preview',{reference:draftReference.value.trim()});
};
draftReference.oninput=clearStudyPreview;
$('connector-preset').onchange=event=>{
  clearStudyPreview();
  draftReference.value=event.target.value;
};
draftCreate.onclick=()=>{
  if(reviewedReference)runDraftAction('create',{reference:reviewedReference});
};
draftSelection.onchange=()=>{renderConnectorDraft(draftSelection.value);inform(draftFeedback,'')};
draftActivities.onchange=updateDraftControls;
$('connector-refresh').onclick=()=>runDraftAction();
for(const [button,action] of [[draftSave,'edit'],[draftApprove,'approve'],[draftRevoke,'revoke']]){
  button.onclick=()=>{
    const body={id:connectorDraft.id,revision:connectorDraft.revision};
    if(action!=='revoke')body.scope=selectedActivities();
    runDraftAction(action,body);
  };
}
runDraftAction();

const publicReadmeForm=$('public-readme-form'), publicReadmeInput=$('public-readme-repository');
const publicReadmeResult=$('public-readme-result'), publicReadmeStatus='public-readme-status';
let publicReadmeRevision=0;
publicReadmeInput.oninput=()=>{
  publicReadmeRevision++;
  publicReadmeResult.hidden=true;
  inform(publicReadmeStatus,'');
};
publicReadmeForm.onsubmit=async event=>{
  event.preventDefault();
  const submit=$('public-readme-submit');
  if(submit.disabled)return;
  const revision=++publicReadmeRevision;
  submit.disabled=true;
  publicReadmeResult.hidden=true;
  inform(publicReadmeStatus,'Consultando el README público…');
  try{
    const result=await call('/api/tools/github-readme',{repository:publicReadmeInput.value});
    if(revision!==publicReadmeRevision)return;
    $('public-readme-source').href=result.source;
    $('public-readme-text').textContent=result.text;
    publicReadmeResult.hidden=false;
    inform(publicReadmeStatus,result.truncated?'Vista parcial: primeros 8.000 caracteres.':'README público disponible.');
  }catch(error){
    if(revision===publicReadmeRevision)inform(publicReadmeStatus,error.message,true);
  }finally{
    submit.disabled=false;
  }
};

const publicSearchForm=$('public-search-form'), publicSearchResults=$('public-search-results');
const publicSearchSource=$('public-search-source'), publicSearchQuery=$('public-search-query');
const publicSearchSubmit=$('public-search-submit'), publicSearchStatus='public-search-status';
let publicSearchRevision=0;
publicSearchSource.value='demo';
publicSearchForm.addEventListener('input',()=>{
  publicSearchRevision++;
  publicSearchResults.replaceChildren();
  inform(publicSearchStatus,'');
});
publicSearchForm.onsubmit=async event=>{
  event.preventDefault();
  if(publicSearchSubmit.disabled)return;
  const revision=++publicSearchRevision;
  const label=publicSearchSource.selectedOptions[0].textContent;
  publicSearchSubmit.disabled=true;
  publicSearchResults.replaceChildren();
  inform(publicSearchStatus,'Buscando en '+label+'…');
  try{
    const result=await call('/api/tools/public-search',{query:publicSearchQuery.value,source:publicSearchSource.value});
    if(revision!==publicSearchRevision)return;
    for(const row of result.results){
      const item=document.createElement('li');
      const heading=document.createElement(row.url?'a':'strong');
      const excerpt=document.createElement('p');
      if(row.url)heading.href=row.url;
      heading.textContent=row.title;
      excerpt.textContent=row.excerpt;
      item.append(heading,excerpt);
      publicSearchResults.append(item);
    }
    inform(publicSearchStatus,result.results.length
      ?result.source+' · Resultados: '+result.results.length
      :result.source+' · No se encontraron resultados.');
  }catch(error){
    if(revision===publicSearchRevision)inform(publicSearchStatus,label+' · '+error.message,true);
  }finally{
    publicSearchSubmit.disabled=false;
  }
};

const browserDemoRoot='/api/browser-demo';
const browserDemoForm=$('browser-demo-form'), browserDemoFixture=$('browser-demo-fixture');
const browserDemoOpen=$('browser-demo-open'), browserDemoClose=$('browser-demo-close');
const browserDemoTabs=$('browser-demo-tabs'), browserDemoStatus='browser-demo-status';
let browserDemoBusy=false, browserDemoState=null;

function updateBrowserDemoControls(){
  browserDemoFixture.disabled=browserDemoBusy||!browserDemoState?.enabled;
  browserDemoOpen.disabled=browserDemoFixture.disabled||browserDemoState.tabs.length>=browserDemoState.limit;
  browserDemoClose.disabled=browserDemoBusy||!browserDemoState?.active;
  $('browser-demo-refresh').disabled=browserDemoBusy;
  for(const button of browserDemoTabs.querySelectorAll('button'))button.disabled=browserDemoBusy;
}
function renderBrowserDemo(state){
  browserDemoState=state;
  const selected=browserDemoFixture.value;
  browserDemoFixture.replaceChildren(...state.fixtures.map(row=>new Option(row.title,row.id)));
  if(state.fixtures.some(row=>row.id===selected))browserDemoFixture.value=selected;
  browserDemoTabs.replaceChildren();
  for(const tab of state.tabs){
    const row=document.createElement('li'), button=document.createElement('button');
    button.type='button';
    button.textContent='Cerrar pestaña';
    button.setAttribute('aria-label','Cerrar pestaña '+tab.title+' '+tab.id);
    button.onclick=()=>browserDemoAction('close-tab',{id:tab.id});
    row.append(tab.title+' · ID '+tab.id+' ',button);
    browserDemoTabs.append(row);
  }
}
async function browserDemoAction(action,body){
  if(browserDemoBusy)return;
  browserDemoBusy=true;
  updateBrowserDemoControls();
  inform(browserDemoStatus,'Comprobando pestañas Demo…');
  try{
    const state=action?await call(browserDemoRoot+'/'+action,body):await call(browserDemoRoot);
    renderBrowserDemo(state);
    const status=state.active
      ?'Sesión efímera activa · Pestañas: '+state.tabs.length+' de '+state.limit
      :'Sin sesión de Chromium.';
    inform(browserDemoStatus,state.enabled?status:'Navegador Demo desactivado. Configura SUPERDOT_BROWSER_DEMO=1 en el servidor.');
  }catch(error){
    inform(browserDemoStatus,error.message,true);
    try{renderBrowserDemo(await call(browserDemoRoot))}
    catch{browserDemoState=null;browserDemoTabs.replaceChildren()}
  }finally{
    browserDemoBusy=false;
    updateBrowserDemoControls();
    if(action){
      const next=browserDemoTabs.querySelector('button')||browserDemoOpen;
      (next.disabled?$('browser-demo-refresh'):next).focus();
    }
  }
}
browserDemoForm.onsubmit=event=>{
  event.preventDefault();
  if(!browserDemoOpen.disabled)browserDemoAction('open',{fixture:browserDemoFixture.value});
};
browserDemoClose.onclick=()=>browserDemoAction('close-session',{});
$('browser-demo-refresh').onclick=()=>browserDemoAction();
browserDemoAction();
