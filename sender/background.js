const BASE_URL = 'http://127.0.0.1:8765';
const BROWSER = navigator.userAgent.includes('Edg/') ? 'edge' : 'other';

async function showBadge(text, color) {
  try {
    await chrome.action.setBadgeBackgroundColor({color});
    await chrome.action.setBadgeText({text});
    setTimeout(() => chrome.action.setBadgeText({text: ''}), 3000);
  } catch (_) {}
}

async function sendUrl(url) {
  if (BROWSER !== 'edge') {
    return {ok: false, error: 'Vanney SenderはEdge専用です。'};
  }
  if (!url || !/^https?:\/\//i.test(url)) {
    await showBadge('!', '#B91C1C');
    return {ok: false, error: 'http:// または https:// のURLだけ送れます。'};
  }
  try {
    const response = await fetch(BASE_URL + '/enqueue', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({browser: BROWSER, sender: true, url}),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.ok) {
      throw new Error(data.error || ('Vanneyが ' + response.status));
    }
    if (data.duplicate) {
      await showBadge('済', '#92400E');
      return {ok: true, duplicate: true,
              message: '同じURLが既にVanneyのキューにあります。'};
    }
    await showBadge('✓', '#15803D');
    return {ok: true, added: true,
            message: 'Vanneyの未処理キューへ追加しました。'};
  } catch (error) {
    await showBadge('!', '#B91C1C');
    return {ok: false,
            error: 'Vanneyへ送れませんでした。Vanneyが起動しているか確認してください。'};
  }
}

function createMenus() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: 'vanney-send-link',
      title: 'リンクをVanneyへ送る',
      contexts: ['link'],
    });
    chrome.contextMenus.create({
      id: 'vanney-send-page',
      title: 'このページをVanneyへ送る',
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
    sendResponse({ok: false, error: '不明な操作です。'});
  })();
  return true;
});
