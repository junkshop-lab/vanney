// 拡張機能アイコン（edge://extension-icon/... 等）を画像として読み込み、
// 32pxのPNG dataURLに変換して返す。Service Workerではfetchできない
// スキームのため、この非表示ページでImage要素を使って読み込む。
// 読み込み・変換に失敗したものはnullを返し、本体側で頭文字表示に落ちる。

function loadIconDataUrl(url) {
  return new Promise(resolve => {
    if (!url || typeof url !== 'string') {
      resolve(null);
      return;
    }
    const image = new Image();
    const timer = setTimeout(() => resolve(null), 3000);
    image.onload = () => {
      clearTimeout(timer);
      try {
        const canvas = document.createElement('canvas');
        canvas.width = 32;
        canvas.height = 32;
        const context = canvas.getContext('2d');
        if (!context) {
          resolve(null);
          return;
        }
        context.drawImage(image, 0, 0, 32, 32);
        resolve(canvas.toDataURL('image/png'));
      } catch (_) {
        resolve(null);
      }
    };
    image.onerror = () => {
      clearTimeout(timer);
      resolve(null);
    };
    image.src = url;
  });
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (!message || message.type !== 'vanney_load_icons') return false;
  const urls = Array.isArray(message.urls) ? message.urls.slice(0, 10) : [];
  Promise.all(urls.map(url => loadIconDataUrl(url)))
    .then(icons => sendResponse({icons}))
    .catch(() => sendResponse({icons: urls.map(() => null)}));
  return true;
});
