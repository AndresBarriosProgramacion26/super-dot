'use strict';
const $=id=>document.getElementById(id);
let providers=[], state={messages:[],tasks:[]}, taskBusy=false;
async function call(path,body){
  const r=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let j;try{j=await r.json()}catch{throw Error('El servidor no respondió correctamente.')}
  if(!r.ok)throw Error(j.error||'No se pudo completar la acción.');return j;
}
function inform(id,value,error=false){const el=$(id);el.textContent=value;el.toggleAttribute('data-error',error);}
function renderMessages(){
  const log=$('messages');log.replaceChildren();
  if(!state.messages.some(m=>m.provider===$("provider").value)){const p=document.createElement('p');p.className='assistant';p.textContent=$('provider').value==='demo'?'Aquí empieza tu conversación. El modo demo no usa IA ni necesita cuenta.':'Aquí empieza tu conversación con este proveedor.';log.append(p)}
  for(const msg of state.messages.filter(m=>m.provider===$("provider").value)){const p=document.createElement('p');p.className=msg.role==='user'?'user':'assistant';p.textContent=msg.content;log.append(p)}
  log.scrollTop=log.scrollHeight;
}
function renderTasks(){
  $('count').textContent=state.tasks.filter(task=>!task.done).length+' abiertas';
  const list=$('task-list');list.replaceChildren();
  for(const task of state.tasks){
    const li=document.createElement('li'), check=document.createElement('input'), label=document.createElement('label');
    check.type='checkbox';check.id='task-'+task.id;check.checked=!!task.done;check.disabled=taskBusy;
    label.htmlFor=check.id;label.className=task.done?'done':'';label.textContent=task.title;
    if(task.due){const t=document.createElement('time'),d=new Date(task.due);t.dateTime=task.due;t.textContent=Number.isNaN(d.getTime())?task.due:d.toLocaleString('es-CO');label.append(t)}
    check.addEventListener('change',()=>taskRequest('/api/tasks/toggle',{id:task.id}));
    li.append(check,label);list.append(li);
  }
}
function selectHint(){
  const p=providers.find(v=>v.id===$('provider').value);
  $('provider-info').textContent=!p?'':p.id==='demo'?'Modo de prueba local. No genera respuestas con IA.':p.id==='ollama'?'Modelo local: '+p.model:'Proveedor externo: '+p.model+' · revisa las condiciones y posibles cargos.';
}
async function taskRequest(path,body){
  if(taskBusy)return false;taskBusy=true;$('add').disabled=true;renderTasks();
  try{const j=await call(path,body);state.tasks=j.tasks;inform('task-status','Guardado.');return true}
  catch(e){inform('task-status',e.message,true);return false}
  finally{taskBusy=false;$('add').disabled=false;renderTasks()}
}
$('chat').addEventListener('submit',async e=>{
  e.preventDefault();const value=$('message').value.trim();if(!value||$('send').disabled)return;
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
    const [cfg,s]=await Promise.all([call('/api/config'),call('/api/state')]);providers=cfg.providers;state=s;$('provider').replaceChildren();
    for(const p of providers){const opt=document.createElement('option');opt.value=p.id;opt.textContent=p.label+(p.enabled===false?' (sin configurar)':'');opt.disabled=p.enabled===false;$('provider').append(opt)}
    if(state.provider&&providers.some(p=>p.id===state.provider&&p.enabled!==false))$('provider').value=state.provider;
    selectHint();renderMessages();renderTasks();$('add').disabled=false;$('provider').disabled=false;$('send').disabled=false;
  }catch(e){inform('chat-status',e.message,true)}
})();
