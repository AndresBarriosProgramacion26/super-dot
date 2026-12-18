const $ = id => document.getElementById(id);
const storageKey = 'superdot.desktop.demo.v1';
const maxSize = 256 * 1024;
const maxThreads = 25;
const maxMessages = 100;
const maxAgenda = 200;
const defaultThreads = [{ title: 'Plan de ejemplo', messages: [
  ['Tú', '¿Qué puedo probar en Super Dot?'],
  ['Super Dot', 'Prueba a crear una conversación y organizar un pendiente desde la agenda local.'],
] }];
let selected = 0;
const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
tomorrow.setHours(9, 0, 0, 0);
const defaults = { version: 1, threads: defaultThreads,
  tasks: [{ title: 'Revisar el plan de ejemplo', done: false }],
  reminders: [{ title: 'Revisar la agenda de prueba', date: tomorrow.toISOString() }] };
let readOnly = false;
function warn(text) {
  $('storage-status').hidden = false;
  $('storage-status').textContent = text;
}
function boundedText(value, limit) {
  return typeof value === 'string' && value.length <= limit && value.trim().length > 0;
}
function valid(data) {
  return data?.version === 1 &&
    Array.isArray(data.threads) && data.threads.length > 0 && data.threads.length <= maxThreads &&
    data.threads.every(t => boundedText(t?.title, 120) && Array.isArray(t.messages) &&
      t.messages.length <= maxMessages && t.messages.every(m => Array.isArray(m) && m.length === 2 &&
        ['Tú', 'Super Dot'].includes(m[0]) && boundedText(m[1], 2000))) &&
    Array.isArray(data.tasks) && data.tasks.length <= maxAgenda &&
    data.tasks.every(t => boundedText(t?.title, 120) && typeof t.done === 'boolean') &&
    Array.isArray(data.reminders) && data.reminders.length <= maxAgenda &&
    data.reminders.every(r => boundedText(r?.title, 120) && typeof r.date === 'string' &&
      r.date.length <= 27 && Number.isFinite(Date.parse(r.date)) && new Date(r.date).toISOString() === r.date);
}
function load() {
  try {
    const raw = localStorage.getItem(storageKey);
    if (raw === null) return defaults;
    if (raw.length > maxSize) throw new Error('Tamaño no admitido');
    const data = JSON.parse(raw);
    if (valid(data)) return data;
    throw new Error('Formato no admitido');
  } catch {
    readOnly = true;
    warn('No se pudo leer la copia local. Se conserva intacta; los cambios de esta sesión son temporales.');
    return defaults;
  }
}
const state = load();
const { threads, tasks, reminders } = state;

function save() {
  if (readOnly) return;
  try {
    const raw = JSON.stringify(state);
    if (!valid(state) || raw.length > maxSize) throw new Error('Límite de almacenamiento');
    localStorage.setItem(storageKey, raw);
    $('storage-status').hidden = true;
    $('storage-status').textContent = '';
  } catch {
    warn('No se guardaron los últimos cambios. La copia anterior sigue intacta.');
  }
}

function addMessage(author, text) {
  const article = document.createElement('article');
  const heading = document.createElement('h3');
  const body = document.createElement('p');
  heading.textContent = author;
  body.textContent = text;
  article.className = author === 'Tú' ? 'sent' : 'reply';
  article.append(heading, body);
  $('messages').append(article);
}

function selectThread(index) {
  selected = index;
  const thread = threads[index];
  $('chat-title').textContent = thread.title;
  $('messages').replaceChildren();
  for (const [author, text] of thread.messages) addMessage(author, text);
  for (const [position, row] of [...$('conversations').children].entries()) {
    row.firstElementChild.setAttribute('aria-current', position === index ? 'true' : 'false');
  }
}

function addThread(thread) {
  const index = threads.indexOf(thread);
  const row = document.createElement('li');
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = thread.title;
  button.onclick = () => selectThread(index);
  row.append(button);
  $('conversations').append(row);
}

$('new-chat').onclick = () => {
  if (threads.length >= maxThreads) return warn('Se alcanzó el límite de conversaciones de la demo.');
  const thread = { title: 'Conversación ' + (threads.length + 1), messages: [] };
  threads.push(thread);
  save();
  addThread(thread);
  selectThread(threads.length - 1);
  $('message').focus();
};

$('chat-form').onsubmit = event => {
  event.preventDefault();
  const input = $('message');
  const text = input.value.trim();
  if (!text) return;
  if (threads[selected].messages.length + 2 > maxMessages) return warn('Se alcanzó el límite de mensajes en esta conversación.');
  const messages = [['Tú', text], ['Super Dot', 'Mensaje recibido en la demo local.']];
  threads[selected].messages.push(...messages);
  save();
  for (const [author, body] of messages) addMessage(author, body);
  $('messages').scrollTop = $('messages').scrollHeight;
  input.value = '';
  input.focus();
};

function addTask(task) {
  const row = document.createElement('li');
  const label = document.createElement('label');
  const check = document.createElement('input');
  check.type = 'checkbox';
  check.checked = task.done;
  check.onchange = () => { task.done = check.checked; save(); };
  label.append(check, task.title);
  row.append(label);
  $('tasks').append(row);
}

$('task-form').onsubmit = event => {
  event.preventDefault();
  const input = $('task');
  if (!input.value.trim()) return;
  if (tasks.length >= maxAgenda) return warn('Se alcanzó el límite de pendientes de la demo.');
  const task = { title: input.value.trim(), done: false };
  tasks.push(task);
  save();
  addTask(task);
  $('agenda-status').textContent = 'Pendiente añadido.';
  input.value = '';
  input.focus();
};

function addReminder(title, date) {
  const row = document.createElement('li');
  const time = document.createElement('time');
  time.dateTime = date.toISOString();
  time.textContent = date.toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' });
  row.append(title, time);
  $('reminders').append(row);
}

$('reminder-form').onsubmit = event => {
  event.preventDefault();
  const input = $('reminder');
  const date = new Date($('reminder-time').value);
  if (!input.value.trim() || !Number.isFinite(date.getTime())) return;
  if (reminders.length >= maxAgenda) return warn('Se alcanzó el límite de recordatorios de la demo.');
  reminders.push({title: input.value.trim(), date: date.toISOString()});
  save();
  addReminder(input.value.trim(), date);
  $('agenda-status').textContent = 'Recordatorio añadido a la lista de prueba.';
  event.currentTarget.reset();
  input.focus();
};

threads.forEach(addThread);
selectThread(0);
tasks.forEach(addTask);
for (const {title, date} of reminders) addReminder(title, new Date(date));
