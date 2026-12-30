const msg = (key) => chrome.i18n.getMessage(key);
document.documentElement.lang = chrome.i18n.getUILanguage();
const status = document.getElementById('status');
status.textContent = msg('popupChecking');
document.getElementById('description').textContent = msg('popupDescription');
document.getElementById('register').textContent = msg('register');
document.getElementById('unregister').textContent = msg('unregister');
const register = document.getElementById('register');
const unregister = document.getElementById('unregister');

async function send(type) {
  return chrome.runtime.sendMessage({type});
}

function show(result) {
  if (!result) {
    status.textContent = msg('statusUnknown');
    return;
  }
  if (result.browser !== 'edge') {
    status.textContent = msg('edgeOnly');
    register.disabled = true;
    unregister.disabled = true;
    return;
  }
  status.textContent = result.enabled
    ? msg('registered')
    : msg('notRegistered');
  register.disabled = result.enabled;
  unregister.disabled = !result.enabled;
}

register.addEventListener('click', async () => show(await send('register')));
unregister.addEventListener('click', async () => show(await send('unregister')));
send('get_status').then(show);
