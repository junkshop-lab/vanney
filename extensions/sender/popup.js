const msg = (key) => chrome.i18n.getMessage(key);
document.documentElement.lang = chrome.i18n.getUILanguage();
document.getElementById('description1').textContent = msg('popupDescription1');
document.getElementById('description2').textContent = msg('popupDescription2');
document.getElementById('send').textContent = msg('sendCurrent');
const status = document.getElementById('status');
const send = document.getElementById('send');
send.focus();

send.addEventListener('click', async () => {
  send.disabled = true;
  status.textContent = msg('sending');
  try {
    const result = await chrome.runtime.sendMessage({type: 'send_current'});
    status.textContent = result && result.ok
      ? result.message
      : ((result && result.error) || msg('sendFailed'));
  } catch (_) {
    status.textContent = msg('sendFailed');
  } finally {
    send.disabled = false;
  }
});

chrome.runtime.sendMessage({type: 'get_status'}).then(result => {
  if (result && result.browser !== 'edge') {
    status.textContent = msg('edgeOnly');
    send.disabled = true;
  }
}).catch(() => {});
