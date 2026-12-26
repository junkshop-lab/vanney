<img src="vanney-logo.png" width="720" alt="Vanney">

A management tool for using several browser profiles side by side to download files in parallel.

Create the profiles and install the extensions you need beforehand. Vanney registers only Microsoft Edge profiles that have the Vanney Agent installed, and shows each browser's exit IP and country, the processing state of each URL, and download progress, speed, remaining time and expected finish time on one screen.

Enter the URL of a file you want to download and choose the profile that should handle it, and the page opens in that browser. Operate the page by hand, as usual. Vanney itself does not download files: each browser does the downloading, and Vanney is a tool for watching it all on one screen.

<img src="vanney-architecture.png" width="900" alt="How Vanney works">

For a detailed explanation, see [Vanney Explanation](EXPLANATION.md).

For Windows. Free to use, with no warranty and no support.
This software was made almost entirely with AI.

Download `Vanney-vX.Y.Z.zip` from the [Releases](https://github.com/junkshop-lab/vanney/releases) page, extract it, and run `Vanney\Vanney.exe`. The ZIP also contains the `agent` and `sender` folders to load into Edge (see "First-time setup" below). The exe is not code-signed, so Windows SmartScreen may show a warning on first run. You can also run it from source; see "Running from source" below.

The main window has a JA / EN language switch (v1.6.0). The initial language follows the OS locale, and your choice is remembered. The Agent and Sender extensions follow the browser's UI language.

<img src="vanney_demo_screenshot.png" width="900" alt="Vanney main window (English UI)">

## What it does

- Registers Edge profiles that have the Agent installed, and shows the Edge profile name as-is
- Shows the exit IP and country of each registered browser
- Shows the icons of the extensions enabled in each profile next to the profile name (up to 3, the rest as "+N"; hover for names) (v1.7.0)
- Lets you choose which browser handles each URL
- Page operations are done by hand
- Shows download progress, speed, remaining time and expected finish time
- Brings the URL tab to the front while processing, and the downloads tab while downloading
- Keeps download history and completed URLs for the last day only
- Sends URLs to the unprocessed queue from a dedicated sender profile, via right-click menu or popup (optional)

Vanney does not pause or resume downloads. It has no feature to automatically get through site-side waiting, Captcha, or download limits.

## First-time setup

Do this once for each profile.

1. Start Vanney.
2. Open the Edge profile you want to register. You can use a profile you already use.
3. Type `edge://extensions` in the address bar and open it.
4. Turn on "Developer mode" on the left.
5. Click "Load unpacked" and choose the `agent` folder.
6. When **Vanney Agent** appears in the list and its switch is on, a profile selection dialog appears in Vanney. Choose the Edge profile you just installed the Agent into.
7. From then on, the Edge profile name is shown as-is. Rename it in Edge and Vanney follows.
8. Install VPN extensions in each profile as usual.

Installing the Agent is what registers a profile with Vanney. Install the same `agent` folder into every Edge profile you want to register; you do not need a separate Agent folder per profile.

Do not move or rename the `agent` folder after loading it. If you move it, remove the Agent and load it again from the new location.

### Dedicated URL sender profile (optional)

Prepare an Edge profile for finding URLs and load **Vanney Sender** from the `sender` folder into it the same way. You can then send URLs to Vanney's unprocessed queue from the right-click menu on a link or page, or from the popup. The sender profile does not appear in the registered browser list. A URL that is already unprocessed, processing or downloading is not added again as a duplicate.

There are two extensions: Vanney Agent in the `agent` folder for processing, and Vanney Sender in the `sender` folder for sending only.

## Security notes

Vanney Agent is an unpacked extension loaded through Edge's developer mode. It has not gone through Microsoft Edge Add-ons review, signing, or automatic updates.

Vanney Agent's permissions are limited to tabs, downloads, storage, alarms, reading the list and icons of the other extensions enabled in the same profile, a hidden offscreen page used only to convert those icons to images, and communication with IP-check sites and with Vanney itself on `127.0.0.1`. The extension list is read only to show the icons next to the profile name; Vanney never operates other extensions (it does not enable, disable, or remove them). It has no permission to read page contents. It does, however, handle tab URLs, download destinations and file names. Vanney Sender's permissions are only the current tab, the right-click menu, and communication with Vanney on `127.0.0.1`.

Use it only if you understand what installing an extension in developer mode means and what the risks are, and after checking the source. Do not use copies whose origin you do not know.

## Usage

- Start browsers normally in Edge. Vanney does not start them.
- The upper area shows each registered browser's state, exit IP and country. States are "Idle", "Processing", "Downloading" and "Offline".
- Adding a URL creates an unprocessed row. Choose a browser and press "Start" to open the URL in that browser.
- Operate the page by hand.
- When a download starts, the same URL row becomes "Downloading".
- Progress is shown to two decimal places; speed is the average over the last 30 seconds.
- "Hold" returns the URL to unprocessed. It does not close the open tab.
- "Cancel" stops handling the URL in Vanney. It does not stop the browser tab or the download itself.
- "Cancel" and deleting an unprocessed URL ask for confirmation first, so a stray click does not lose a URL. Deleting a finished URL needs no confirmation. (v1.6.1)
- Column widths in the URL list can be changed by dragging the header borders. They are remembered for the next start. Double-click a header to return to the default widths. The Actions column cannot be made so narrow that its buttons no longer fit. (v1.6.2)
- Downloads not handed over by Vanney also appear in the URL list if they start in a registered browser.
- The browser row shows the icons of the extensions enabled in that profile next to the profile name. (v1.7.0) The Sender is unchanged.

For details, see the bundled `README.txt`.

## Requirements

- A Windows PC
- Microsoft Edge

Edge only, for now.

## Running from source

Python 3.12 and PySide6 are required.

```powershell
py Vanney.py
```

To build an exe, run this on Windows:

```powershell
py -m PyInstaller Vanney.spec
```

The result is `dist\Vanney\Vanney.exe`. When distributing, hand over the whole `dist\Vanney` folder; copying the exe alone will not work without the `_internal` folder next to it.

## License and disclaimer

- Vanney is free to use, but there is no support, and the author is not liable for any damage.
- Qt / PySide6 are LGPL. See `LICENSE-NOTICE.txt` and `LGPL-3.0.txt` for details.

---

# 日本語

複数のプロファイルを使い分けて、並行してファイルのDLを進めるための管理ツールです。

プロファイルの作成や、必要な拡張機能のインストールは事前に行ってください。Vanneyは、Vanney Agentを入れたMicrosoft Edgeのプロファイルだけを登録し、各ブラウザの出口IPと国、URLの処理状態、ダウンロードの進捗・速度・残り時間・終了予定を一つの画面で見渡します。

DLしたいファイルのURLを入力して、処理させるプロファイルを選ぶと、そのブラウザでページが開きます。ページ内の操作は、普段どおり人手で進めてください。Vanney自体がファイルをダウンロードするわけではありません。ダウンロードは各ブラウザが行い、Vanneyはその状況を一つの画面で見渡すための道具です。

詳しい解説は[Vanney解説](EXPLANATION.md)をご覧ください。

Windows用。無料・無保証・サポートなしで自由にお使いください。
本ソフトは、ほとんどAIで作成しました。

[Releases](https://github.com/junkshop-lab/vanney/releases) ページから `Vanney-vX.Y.Z.zip` をダウンロードして展開し、`Vanney\Vanney.exe` を起動してください。ZIPには、Edgeへ読み込む `agent` / `sender` フォルダも入っています（下の「初回設定」参照）。exeにはコード署名がないため、初回起動時にWindows SmartScreenの警告が出る場合があります。ソースから動かすこともできます（下の「ソースから動かす場合」参照）。

本体画面にはJA / ENの言語切り替えスイッチがあります（v1.6.0）。初期値はOSの言語に合わせ、選択は保存されます。AgentとSenderはブラウザの表示言語に追随します。

## できること

- Agentを入れたEdgeプロファイルをVanneyへ登録し、Edgeのプロファイル名をそのまま表示する
- 登録ブラウザごとの出口IPと国を表示する
- プロファイル名の横に、そのプロファイルで有効な拡張機能のアイコンを表示する（最大3個、残りは「+N」、名前はツールチップで確認）（v1.7.0）
- URLごとに処理するブラウザを指定する
- ページ内の操作は人手で進める
- ダウンロードの進捗、速度、残り時間、終了予定を表示する
- 処理中はURLのタブ、ダウンロード中はダウンロードタブを前面に出す
- ダウンロード履歴と完了したURLを直近1日分だけ残す
- 送信専用プロファイルから、右クリック／ポップアップでURLを未処理キューへ送る（任意）

ダウンロードの一時停止・再開はしません。サイト側の待機、Captcha、ダウンロード制限を自動で進める機能もありません。

## 初回設定

プロファイルごとに一度だけ設定します。

1. Vanneyを起動します。
2. 登録したいEdgeプロファイルを開きます。以前から使っているプロファイルをそのまま使えます。
3. アドレスバーに `edge://extensions` と入力して開きます。
4. 左側の「開発者モード」をオンにします。
5. 「展開して読み込み」を押し、`agent` フォルダを選びます。
6. 一覧に **Vanney Agent** が出て、スイッチがオンになると、Vanneyにプロファイル選択画面が出ます。このAgentを入れたEdgeプロファイルを選んでください。
7. 以後はEdgeのプロファイル名をそのまま表示します。Edge側で名前を変えれば、Vanney側も追随します。
8. VPN拡張機能は、各プロファイルで通常どおり入れてください。

Agentを入れることが、Vanneyへの登録です。同じ `agent` フォルダを、登録したいすべてのEdgeプロファイルへ入れてください。プロファイルごとのAgentフォルダは要りません。

`agent` フォルダは、読み込んだ後に移動したり名前を変えたりしないでください。別の場所へ移した場合は、Agentを削除して新しい場所から読み込み直してください。

### URL送信専用プロファイル（任意）

URL探し用のEdgeプロファイルを用意し、そこへ `sender` フォルダの **Vanney Sender** を同じ手順で読み込むと、リンク／ページの右クリックやポップアップからURLをVanneyの未処理キューへ送れます。送信専用プロファイルは登録ブラウザ一覧には表示されません。同じURLが未処理・処理中・DL中の場合は、重複として追加しません。

処理用は `agent` フォルダの Vanney Agent、送信専用は `sender` フォルダの Vanney Sender と、拡張機能は2種類に分かれています。

## セキュリティ上の注意

Vanney Agentは、Edgeの開発者モードで読み込む未パッケージ拡張機能です。Microsoft Edge Add-onsの審査、署名、自動更新は通っていません。

Vanney Agentの権限は、タブ、ダウンロード、保存領域、アラーム、同じプロファイルで有効な他の拡張機能の一覧とアイコンの読み取り、そのアイコンを画像へ変換するためだけの非表示ページ（offscreen）と、IP確認サイトおよび `127.0.0.1` 上のVanney本体への通信に限っています。拡張機能の一覧は、プロファイル名の横にアイコンを表示するためだけに読み取ります。Vanneyが他の拡張機能を操作（有効化・無効化・削除）することはありません。ページの中身を読む権限はありません。ただし、タブのURL、ダウンロード先、ファイル名は扱います。Vanney Senderの権限は、現在のタブと右クリックメニュー、`127.0.0.1` 上のVanney本体への通信だけです。

開発者モードで拡張機能を入れる意味とリスクを理解し、ソースを確認したうえで使ってください。入手先が分からないコピーは使わないでください。

## 使い方

- ブラウザの起動はEdge側で普通に行います。Vanneyからは起動しません。
- 上段には登録済みブラウザの状態、出口IP、国を表示します。状態は「空き」「処理中」「DL中」「未接続」です。
- URLを追加すると未処理の行になります。ブラウザを選んで「処理」を押すと、そのブラウザでURLを開きます。
- ページ内の操作は人手で進めてください。
- ダウンロードが始まると、同じURLの行が「DL中」になります。
- 進捗は小数点以下2桁まで表示し、速度は直近30秒間の平均で計算します。
- 「保留」はURLを未処理へ戻します。開いているタブは閉じません。
- 「中止」はVanneyでの処理をやめます。ブラウザ側のタブやダウンロード自体は止めません。
- 「中止」と未処理URLの「削除」は、押すと確認ダイアログが出ます。誤って押してもURLは消えません。完了したURLの削除は確認なしで消えます（v1.6.1）。
- URL一覧の欄の幅は、見出しの境界をドラッグして変えられます。幅は保存され、次回起動でも保たれます。見出しをダブルクリックすると初期の幅に戻ります。操作欄はボタンが収まらなくなるほど狭くはできません（v1.6.2）。
- Vanneyから渡していないダウンロードも、登録済みブラウザで始まればURL一覧へ表示します。
- ブラウザ行では、プロファイル名の横に、そのプロファイルで有効な拡張機能のアイコンが出ます（v1.7.0）。Senderは変更ありません。

詳しくは、同梱の `README.txt` をお読みください。

## 必要なもの

- Windowsパソコン
- Microsoft Edge

当面はEdge専用です。

## ソースから動かす場合

Python 3.12とPySide6が必要です。

```powershell
py Vanney.py
```

exeのビルドは、Windows上で次を実行します。

```powershell
py -m PyInstaller Vanney.spec
```

出来上がりは `dist\Vanney\Vanney.exe` です。配布するときは `dist\Vanney` フォルダごと渡してください。exeだけコピーしても、隣の `_internal` が無いと動きません。

## ライセンスと免責

- Vanneyは無料で自由に使えますが、サポートはありません。また、いかなる損害についても作者は責任を負いません。
- Qt / PySide6はLGPLです。詳しくは `LICENSE-NOTICE.txt` と `LGPL-3.0.txt` をお読みください。
