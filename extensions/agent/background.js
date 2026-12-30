const BASE_URL = 'http://127.0.0.1:8765';
const BROWSER = navigator.userAgent.includes('Edg/') ? 'edge' : 'chrome';
const SOURCES = [
  {url: 'https://ipwho.is/', pick: j => j.success && {ip: j.ip, country: j.country}},
  {url: 'https://get.geojs.io/v1/ip/geo.json', pick: j => ({ip: j.ip, country: j.country})},
  {url: 'https://ipinfo.io/json', pick: j => ({ip: j.ip, country: j.country})},
  {url: 'https://ipapi.co/json/', pick: j => !j.error && {ip: j.ip, country: j.country_name}},
];

let agentId = '';
let enabled = true;
let loopsStarted = false;
let lastExtensionsSignature = '';
// Service Worker起床直後にagentIdが空のまま報告しないよう、
// ID読み込みは1つのPromiseにまとめ、全員がそれを待つ。
let identityPromise = null;
// 進行中のコマンド取得。解除・再登録時に旧fetchを止めるため保持する。
let pollState = null;

function loadIdentity() {
  if (!identityPromise) {
    identityPromise = (async () => {
      const saved = await chrome.storage.local.get(['agentId', 'enabled']);
      agentId = saved.agentId || crypto.randomUUID();
      enabled = saved.enabled !== false;
      await chrome.storage.local.set({agentId, enabled});
      return {agentId, enabled};
    })();
  }
  return identityPromise;
}

function stopPolling() {
  if (pollState) {
    pollState.controller.abort();
    pollState = null;
  }
}

async function setEnabled(value, newIdentity = false) {
  await loadIdentity();
  // 旧ID向けのコマンド取得を止め、古いfetchが新状態で
  // コマンドを受け取って実行する隙間をなくす。
  stopPolling();
  enabled = value;
  if (newIdentity) agentId = crypto.randomUUID();
  await chrome.storage.local.set({agentId, enabled});
  identityPromise = Promise.resolve({agentId, enabled});
  if (enabled) startLoops();
}

const LOOKUP_TIMEOUT_MS = 6000;

async function lookup() {
  const errors = [];
  for (const source of SOURCES) {
    // 照会先ごとに時間切れを設ける。応答が返らないまま止まると、
    // 本体のIPボタンを押しても表示が変わらなくなってしまう。
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), LOOKUP_TIMEOUT_MS);
    try {
      const response = await fetch(source.url, {
        cache: 'no-store', signal: controller.signal});
      if (!response.ok) throw new Error(chrome.i18n.getMessage('lookupStatus', [source.url + ' / ' + response.status]));
      const picked = source.pick(await response.json());
      if (picked && picked.ip) return picked;
      throw new Error(chrome.i18n.getMessage('lookupNoIp', [source.url]));
    } catch (error) {
      if (error && error.name === 'AbortError') {
        errors.push(chrome.i18n.getMessage('lookupTimeout', [source.url])
                    || ('timeout: ' + source.url));
      } else {
        errors.push(error.message);
      }
    } finally {
      clearTimeout(timer);
    }
  }
  throw new Error(errors.join(' / '));
}

async function post(data) {
  await loadIdentity();
  if (!enabled || BROWSER !== 'edge') return null;
  const response = await fetch(BASE_URL + '/events', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({...data, agent_id: agentId, browser: BROWSER})
  });
  const result = await response.json().catch(() => null);
  if (result && result.blocked) await setEnabled(false);
  return result;
}


// 同じプロファイルで有効な他の拡張機能の一覧とアイコンを本体へ送る。
// 読み取りのみで、他の拡張機能を操作することは一切しない。
// アイコンURLは edge://extension-icon/... 形式でService Workerの
// fetchでは読めないため、offscreen documentで画像として読み込み、
// dataURL化してもらう。失敗したものは名前のみ送り、本体側で
// 頭文字表示に落ちる。
function pickIconUrl(icons) {
  if (!Array.isArray(icons) || !icons.length) return '';
  const sorted = [...icons].filter(icon => icon && icon.url)
    .sort((a, b) => Math.abs((a.size || 0) - 32) - Math.abs((b.size || 0) - 32));
  return sorted.length ? String(sorted[0].url) : '';
}

async function loadIconsViaOffscreen(urls) {
  const empty = urls.map(() => '');
  if (!urls.some(url => url) || !chrome.offscreen) return empty;
  let created = false;
  try {
    const existing = await chrome.offscreen.hasDocument().catch(() => false);
    if (!existing) {
      await chrome.offscreen.createDocument({
        url: 'offscreen.html',
        reasons: ['BLOBS'],
        justification:
          'Convert other extensions\' icons to images for display in Vanney.',
      });
      created = true;
    }
    const response = await chrome.runtime.sendMessage(
      {type: 'vanney_load_icons', urls});
    const icons = response && Array.isArray(response.icons)
      ? response.icons : [];
    return urls.map((_, index) => {
      const dataUrl = icons[index];
      if (typeof dataUrl !== 'string') return '';
      const base64 = dataUrl.replace(/^data:image\/png;base64,/, '');
      return base64.length <= 100000 ? base64 : '';
    });
  } catch (_) {
    return empty;
  } finally {
    if (created) {
      try {
        await chrome.offscreen.closeDocument();
      } catch (_) {}
    }
  }
}

let extensionsReportQueue = Promise.resolve();

function reportExtensions(force = false) {
  extensionsReportQueue = extensionsReportQueue
    .then(() => reportExtensionsOnce(force))
    .catch(() => {});
  return extensionsReportQueue;
}

async function reportExtensionsOnce(force = false) {
  if (!enabled || BROWSER !== 'edge' || !chrome.management) return;
  try {
    await loadIdentity();
    if (!enabled) return;
    const all = await chrome.management.getAll();
    const targets = all.filter(item =>
      item && item.enabled && item.type === 'extension' &&
      item.id !== chrome.runtime.id &&
      item.name !== 'Vanney Agent' && item.name !== 'Vanney Sender'
    ).slice(0, 10);
    const iconData = await loadIconsViaOffscreen(
      targets.map(item => pickIconUrl(item.icons)));
    const extensions = targets.map((item, index) => ({
      name: String(item.name || ''),
      icon: iconData[index] || '',
    }));
    const signature = JSON.stringify(
      extensions.map(item => [item.name, item.icon.length]));
    if (!force && signature === lastExtensionsSignature) return;
    lastExtensionsSignature = signature;
    await post({type: 'extensions', extensions});
  } catch (error) {
    console.warn('extensions report failed', error);
  }
}

if (chrome.management) {
  chrome.management.onInstalled.addListener(() => reportExtensions());
  chrome.management.onUninstalled.addListener(() => reportExtensions());
  chrome.management.onEnabled.addListener(() => reportExtensions());
  chrome.management.onDisabled.addListener(() => reportExtensions());
}

async function reportIp() {
  await loadIdentity();
  if (!enabled || BROWSER !== 'edge') return;
  try {
    const found = await lookup();
    await post({type: 'ip', ip: found.ip, country: found.country,
                time: new Date().toLocaleTimeString()});
  } catch (error) {
    console.warn('IP report failed', error);
    try {
      await post({type: 'ip', error: error.message,
                  time: new Date().toLocaleTimeString()});
    } catch (_) {}
  }
}

function basename(path) {
  return String(path || '').split(/[\\/]/).pop();
}

async function reportDownload(item) {
  if (!item) return;
  await loadIdentity();
  if (!enabled || BROWSER !== 'edge') return;
  const startedAt = item.startTime ? Date.parse(item.startTime) / 1000 : Date.now() / 1000;
  const endedAt = item.endTime ? Date.parse(item.endTime) / 1000 : null;
  try {
    await post({
      type: 'download',
      download: {
        id: item.id,
        filename: basename(item.filename),
        path: item.filename || '',
        url: item.finalUrl || item.url || '',
        bytes_received: item.bytesReceived || 0,
        total_bytes: item.totalBytes || 0,
        state: item.state || '',
        error: item.error || '',
        started_at: startedAt,
        ended_at: endedAt
      }
    });
  } catch (error) {
    console.warn('download report failed', error);
  }
}

async function reportActiveDownloads() {
  await loadIdentity();
  if (!enabled || BROWSER !== 'edge') return;
  try {
    const items = await chrome.downloads.search({state: 'in_progress'});
    for (const item of items) await reportDownload(item);
  } catch (error) {
    console.warn('download search failed', error);
  }
}

async function reportWindows() {
  await loadIdentity();
  if (!enabled || BROWSER !== 'edge') return;
  try {
    const windows = await chrome.windows.getAll({windowTypes: ['normal']});
    await post({type: 'window', windows: windows.length});
  } catch (_) {}
}

chrome.windows.onCreated.addListener(reportWindows);
chrome.tabs.onUpdated.addListener(async (tabId, changeInfo) => {
  if (!changeInfo.url) return;
  await loadIdentity();
  if (!enabled) return;
  const saved = await chrome.storage.local.get(['jobTabs']);
  const jobTabs = saved.jobTabs || {};
  for (const [jobId, savedTabId] of Object.entries(jobTabs)) {
    if (savedTabId === tabId) {
      await post({type: 'url_changed', job_id: jobId, url: changeInfo.url});
      return;
    }
  }
});

chrome.windows.onRemoved.addListener(reportWindows);
chrome.downloads.onCreated.addListener(reportDownload);
chrome.downloads.onChanged.addListener(async delta => {
  try {
    const items = await chrome.downloads.search({id: delta.id});
    if (items.length) await reportDownload(items[0]);
  } catch (error) {
    console.warn('download change report failed', error);
  }
});

async function focusWindow(windowId) {
  if (windowId === undefined) return;
  const win = await chrome.windows.get(windowId);
  const update = {focused: true};
  if (win.state === 'minimized') update.state = 'normal';
  await chrome.windows.update(windowId, update);
  // Vanney本体がWindows側でも前面化できるよう、表示中タブ名を返す。
  try {
    const tabs = await chrome.tabs.query({windowId, active: true});
    await post({type: 'focus_result', title: tabs[0] ? tabs[0].title || '' : ''});
  } catch (_) {}
}

async function focusExistingWindow() {
  let win = null;
  try {
    win = await chrome.windows.getLastFocused({windowTypes: ['normal']});
  } catch (_) {}
  if (!win || win.id === undefined) {
    const windows = await chrome.windows.getAll({windowTypes: ['normal']});
    win = windows[0];
  }
  if (win) await focusWindow(win.id);
}

async function createTabInWindow(url) {
  const windows = await chrome.windows.getAll({windowTypes: ['normal']});
  if (!windows.length) {
    const win = await chrome.windows.create({url, focused: true});
    return win.tabs && win.tabs[0];
  }
  const tab = await chrome.tabs.create({url, active: true});
  await focusWindow(tab.windowId);
  return tab;
}

async function openOrFocus(url, matchPrefix = url) {
  const tabs = await chrome.tabs.query({});
  const existing = tabs.find(tab => tab.url && tab.url.startsWith(matchPrefix));
  if (existing) {
    await chrome.tabs.update(existing.id, {active: true});
    await focusWindow(existing.windowId);
    return existing;
  }
  return createTabInWindow(url);
}

async function rememberJobTab(jobId, tabId) {
  if (!jobId || tabId === undefined) return;
  const saved = await chrome.storage.local.get(['jobTabs']);
  const jobTabs = saved.jobTabs || {};
  jobTabs[jobId] = tabId;
  const keys = Object.keys(jobTabs);
  while (keys.length > 50) delete jobTabs[keys.shift()];
  await chrome.storage.local.set({jobTabs});
}

async function focusJobTab(command) {
  const saved = await chrome.storage.local.get(['jobTabs']);
  const jobTabs = saved.jobTabs || {};
  const tabId = jobTabs[command.job_id];
  if (tabId !== undefined) {
    try {
      const tab = await chrome.tabs.get(tabId);
      await chrome.tabs.update(tab.id, {active: true});
      await focusWindow(tab.windowId);
      return;
    } catch (_) {
      delete jobTabs[command.job_id];
      await chrome.storage.local.set({jobTabs});
    }
  }
  // 閉じられたタブは開き直さない（「前面」は表示操作であって
  // ページ再訪ではない）。窓だけ前面に出し、本体へ知らせる。
  await focusExistingWindow();
  await post({type: 'tab_closed', job_id: command.job_id});
}

async function handleCommand(command, expectedAgentId) {
  if (!command) return;
  await loadIdentity();
  // 解除・再登録を挟んだ旧ID向けコマンドは実行しない。
  if (expectedAgentId && expectedAgentId !== agentId) return;
  if (command.type === 'disable') {
    await setEnabled(false);
    return;
  }
  if (!enabled) return;
  if (command.type === 'focus') {
    await focusExistingWindow();
  } else if (command.type === 'focus_downloads') {
    await openOrFocus('edge://downloads', 'edge://downloads');
  } else if (command.type === 'focus_url' && command.url) {
    await focusJobTab(command);
  } else if (command.type === 'cancel_download'
             && Number.isInteger(command.download_id)) {
    try { await chrome.downloads.cancel(command.download_id); } catch (_) {}
  } else if (command.type === 'report_ip') {
    await reportIp();
  } else if (command.type === 'report_extensions') {
    await reportExtensions(true);
  } else if (command.type === 'open_url' && command.url) {
    try {
      const tab = await createTabInWindow(command.url);
      await rememberJobTab(command.job_id, tab && tab.id);
      await post({type: 'opened', job_id: command.job_id, url: command.url});
    } catch (error) {
      await post({type: 'open_failed', job_id: command.job_id,
                  url: command.url, error: error.message});
    }
  }
}

async function pollCommands() {
  await loadIdentity();
  if (BROWSER !== 'edge' || !enabled) return;
  if (pollState && pollState.agentId === agentId) return;
  stopPolling();
  const state = {agentId, controller: new AbortController()};
  pollState = state;
  try {
    while (pollState === state && enabled && agentId === state.agentId
           && BROWSER === 'edge') {
      try {
        const response = await fetch(
          BASE_URL + '/commands?agent_id=' +
          encodeURIComponent(state.agentId) + '&browser=' + BROWSER,
          {cache: 'no-store', signal: state.controller.signal});
        if (!response.ok) throw new Error(chrome.i18n.getMessage('vanneyStatus', [String(response.status)]));
        const data = await response.json();
        // 解除・再登録で状態が変わっていたら、旧ID向けの
        // コマンドは実行せずに抜ける。
        if (pollState !== state || agentId !== state.agentId) break;
        if (data.command) await handleCommand(data.command, state.agentId);
        if (pollState !== state || agentId !== state.agentId) break;
        await reportActiveDownloads();
      } catch (error) {
        if (error && error.name === 'AbortError') break;
        if (pollState !== state) break;
        console.warn('command poll failed', error);
        await new Promise(resolve => setTimeout(resolve, 3000));
      }
    }
  } finally {
    if (pollState === state) pollState = null;
  }
}

function startLoops() {
  if (!enabled || BROWSER !== 'edge') return;
  reportWindows();
  reportExtensions();
  reportIp();
  reportActiveDownloads();
  pollCommands();
  if (!loopsStarted) {
    loopsStarted = true;
    setInterval(reportWindows, 5000);
    setInterval(reportActiveDownloads, 2000);
  }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  // offscreen document宛てのメッセージはここでは扱わない。
  if (!message || message.type === 'vanney_load_icons') return false;
  (async () => {
    await loadIdentity();
    if (message.type === 'get_status') {
      sendResponse({agentId, enabled, browser: BROWSER});
    } else if (message.type === 'register') {
      await setEnabled(true, true);
      sendResponse({agentId, enabled, browser: BROWSER});
    } else if (message.type === 'unregister') {
      // 本体へ解除を通知してからローカルを止める。本体が起動して
      // いなければ通知は失敗するが、ローカル解除だけでよい。
      try {
        await post({type: 'unregister'});
      } catch (_) {}
      await setEnabled(false);
      sendResponse({agentId, enabled, browser: BROWSER});
    }
  })();
  return true;
});

chrome.runtime.onInstalled.addListener(async () => {
  await loadIdentity();
  await ensureIpAlarm();
  startLoops();
});
chrome.runtime.onStartup.addListener(async () => {
  await loadIdentity();
  startLoops();
});
async function ensureIpAlarm() {
  // Service Workerが起きるたびにタイマーを作り直さない。
  const existing = await chrome.alarms.get('ip-check').catch(() => null);
  if (!existing) {
    chrome.alarms.create('ip-check', {periodInMinutes: 5});
  }
}
ensureIpAlarm();
chrome.alarms.onAlarm.addListener(async () => {
  await loadIdentity();
  if (enabled) {
    reportIp();
    pollCommands();
  }
});

loadIdentity().then(startLoops);
