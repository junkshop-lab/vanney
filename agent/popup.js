const status = document.getElementById('status');
const register = document.getElementById('register');
const unregister = document.getElementById('unregister');

async function send(type) {
  return chrome.runtime.sendMessage({type});
}

function show(result) {
  if (!result) {
    status.textContent = '状態を確認できませんでした。';
    return;
  }
  if (result.browser !== 'edge') {
    status.textContent = 'Vanney AgentはEdge専用です。';
    register.disabled = true;
    unregister.disabled = true;
    return;
  }
  status.textContent = result.enabled
    ? 'Vanneyへ登録されています。'
    : 'Vanneyへ登録されていません。';
  register.disabled = result.enabled;
  unregister.disabled = !result.enabled;
}

register.addEventListener('click', async () => show(await send('register')));
unregister.addEventListener('click', async () => show(await send('unregister')));
send('get_status').then(show);
