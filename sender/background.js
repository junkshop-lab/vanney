const BASE_URL = 'http://127.0.0.1:8765';
const BROWSER = navigator.userAgent.includes('Edg/') ? 'edge' : 'other';
const msg = (key, args) => chrome.i18n.getMessage(key, args);

async function showBadge(text, color) {
  try {
    await chrome.action.setBadgeBackgroundColor({color});
    await chrome.action.setBadgeText({text});
    setTimeout(() => chrome.action.setBadgeText({text: ''}), 3000);
  } catch (_) {}
}

async function sendUrl(url) {
  if (BROWSER !== 'edge') {
    return {ok: false, error: msg('edgeOnly')};
  }
  if (!url || !/^https?:\/\//i.test(url)) {
    await showBadge('!', '#B91C1C');
    return {ok: false, error: msg('errUrlOnly')};
  }
  try {
    const response = await fetch(BASE_URL + '/enqueue', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({browser: BROWSER, sender: true, url}),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.ok) {
      throw new Error(data.error || msg('vanneyStatus', [String(response.status)]));
    }
    if (data.duplicate) {
      await showBadge(msg('badgeDuplicate'), '#92400E');
      return {ok: true, duplicate: true,
              message: msg('msgDuplicate')};
    }
    await showBadge('✓', '#15803D');
    return {ok: true, added: true,
            message: msg('msgAdded')};
  } catch (error) {
    await showBadge('!', '#B91C1C');
    return {ok: false,
            error: msg('errSendFailed')};
  }
}

function createMenus() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: 'vanney-send-link',
      title: msg('menuSendLink'),
      contexts: ['link'],
    });
    chrome.contextMenus.create({
      id: 'vanney-send-page',
      title: msg('menuSendPage'),
      contexts: ['page'],
    });
  });
}

chrome.runtime.onInstalled.addListener(createMenus);
chrome.runtime.onStartup.addListener(createMenus);

chrome.contextMenus.onClicked.addListener((info, tab) => {
  const url = info.menuItemId === 'vanney-send-link'
    ? info.linkUrl
    : (info.pageUrl || (tab && tab.url));
  sendUrl(url);
});

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  (async () => {
    if (message.type === 'send_current') {
      const tabs = await chrome.tabs.query({active: true, currentWindow: true});
      sendResponse(await sendUrl(tabs[0] && tabs[0].url));
      return;
    }
    if (message.type === 'get_status') {
      sendResponse({browser: BROWSER});
      return;
    }
    sendResponse({ok: false, error: msg('errUnknownOp')});
  })();
  return true;
});
