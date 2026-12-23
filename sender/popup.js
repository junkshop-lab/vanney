const status = document.getElementById('status');
const send = document.getElementById('send');

send.addEventListener('click', async () => {
  send.disabled = true;
  status.textContent = '送信中…';
  try {
    const result = await chrome.runtime.sendMessage({type: 'send_current'});
    status.textContent = result && result.ok
      ? result.message
      : ((result && result.error) || '送信できませんでした。');
  } catch (_) {
    status.textContent = '送信できませんでした。';
  } finally {
    send.disabled = false;
  }
});

chrome.runtime.sendMessage({type: 'get_status'}).then(result => {
  if (result && result.browser !== 'edge') {
    status.textContent = 'Vanney SenderはEdge専用です。';
    send.disabled = true;
  }
}).catch(() => {});
