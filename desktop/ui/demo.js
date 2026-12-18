const $ = id => document.getElementById(id);
const threads = [{ title: 'Plan de ejemplo', messages: [
  ['Tú', '¿Qué puedo probar en Super Dot?'],
  ['Super Dot', 'Prueba a crear una conversación y organizar un pendiente desde la agenda local.'],
] }];
let selected = 0;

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
  const thread = { title: 'Conversación ' + (threads.length + 1), messages: [] };
  threads.push(thread);
  addThread(thread);
  selectThread(threads.length - 1);
  $('message').focus();
};

$('chat-form').onsubmit = event => {
  event.preventDefault();
  const input = $('message');
  const text = input.value.trim();
  if (!text) return;
  const messages = [['Tú', text], ['Super Dot', 'Mensaje recibido en la demo local.']];
  threads[selected].messages.push(...messages);
  for (const [author, body] of messages) addMessage(author, body);
  $('messages').scrollTop = $('messages').scrollHeight;
  input.value = '';
  input.focus();
};

function addTask(title) {
  const row = document.createElement('li');
  const label = document.createElement('label');
  const check = document.createElement('input');
  check.type = 'checkbox';
  label.append(check, title);
  row.append(label);
  $('tasks').append(row);
}

$('task-form').onsubmit = event => {
  event.preventDefault();
  const input = $('task');
  if (!input.value.trim()) return;
  addTask(input.value.trim());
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
  addReminder(input.value.trim(), date);
  $('agenda-status').textContent = 'Recordatorio añadido a la lista de prueba.';
  event.currentTarget.reset();
  input.focus();
};

addThread(threads[0]);
selectThread(0);
addTask('Revisar el plan de ejemplo');
const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
tomorrow.setHours(9, 0, 0, 0);
addReminder('Revisar la agenda de prueba', tomorrow);
