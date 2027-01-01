# Vanney Explanation

## 1. What is a browser profile?

An Edge profile is a unit of environment that keeps favorites, history, extensions, sign-in state, and so on separate. Separating work and personal use keeps sign-in states and history from getting mixed up.

But more profiles means more windows. The taskbar fills with identical Edge icons, and it becomes unclear which window belongs to which profile. When downloading in parallel, you also lose track of what you were downloading in which window.


## 2. The Vanney concept

Vanney is a management tool for downloading in parallel across multiple Edge profiles. Profile creation, extension management, and the downloads themselves are done in Edge; Vanney is the dashboard for managing them.

Here, a profile is the unit of environment created inside Edge, and also the unit of registration in Vanney. The browser is the window open in that profile.

Vanney consists of the main app and two kinds of extensions, Agent and Sender. Agent goes into the profiles that actually do the downloading. Sender goes into a profile used to send URLs to Vanney.

![How Vanney works](images/vanney-architecture-en.png)

## 3. Vanney features

The state of each profile, its exit IP and country, and the progress, speed, remaining time, and expected finish of downloads can all be seen on one screen.

URLs line up in a queue. Choose a free profile and hand a URL to it. The page opens in that profile's browser, so proceed by hand until the download starts. Once it starts, progress is shown in Vanney.

Vanney uses `127.0.0.1:8765` on this PC for communication between the main app and the extensions; if another program uses port 8765, stop it first.

The dot on a profile row shows only the network state. If the exit IP matches the Global IP as seen from the main app, the dot is yellow: a sign that traffic is going out with your plain address, not through a VPN. If it does not match, the dot is green. If the exit IP changes during a download, it turns orange. When that download ends or is cancelled, the dot turns grey until the exit IP is checked again, then returns to green (or yellow if it matches the Global IP). If it cannot be checked, it is red. The dot on a URL row shows the job state: green when completed, red when failed, and orange when cancelled.

The "Front" button brings that profile's browser to the front. Even if you no longer know which window is which profile, you can call it up from Vanney.

Profile rows and URL rows can be reordered by dragging, and the order is saved. Selecting a profile for an unprocessed URL reserves that profile and removes it from the candidates for other unprocessed URLs.

Even downloads that Vanney did not hand out appear in the list while they are running in a registered profile.

There is no pause or resume feature for downloads. Operations needed before a download starts, such as site-side waiting, Captcha, getting around download restrictions, and logging in, must be done manually by a human.

## 4. Using Vanney

Download the ZIP from [Releases](https://github.com/junkshop-lab/vanney/releases), extract it, and run `Vanney\Vanney.exe`. Load the extensions by turning on Developer mode at `edge://extensions` in Edge and choosing the `agent` / `sender` folders with "Load unpacked". Do not move or rename the folders after loading them.

Registration is done for each profile you use. Load `agent` into a profile and press "Register with Vanney" in the Agent popup, and it appears in Vanney with a provisional name. The Front button brings that browser to the front, so check the profile name, select it from the list, and register. Load the same `agent` folder into every profile you want to register.

![Registration step 1: provisional row](images/vanney-register-step1-20261229.png)

![Registration step 2: check the profile name in the browser brought to the front](images/vanney-register-step2-20261229.png)

![Registration step 3: select from the list](images/vanney-register-step3-20261229.png)

![Registration step 4: registration complete](images/vanney-register-step4-20261229.png)

Installing the Agent is the registration. Vanney and the Agent communicate by ID, so the profile name is only a human name tag for telling rows apart. The Agent does not have permission to read the profile name, so the user has to check it with their own eyes and select it. Even if you select the wrong name, downloads still go to the correct browser. Only the displayed name is wrong.

Sender is optional. Load `sender` into a profile used for finding URLs. Choosing "Send link to Vanney" or "Send this page to Vanney" from the right-click menu registers the URL at the very end of the queue. Sender can be installed in multiple profiles, and URLs sent from any of them go into the same queue. Profiles with Sender installed are not shown in Vanney's registered list. Without Sender, paste URLs into Vanney's input field to add them.

Browsers are launched on the Edge side, as usual. Vanney does not launch them.

## 5. Notes

Agent and Sender are unpacked extensions loaded in Edge's developer mode. They have not passed Microsoft Edge Add-ons review, signing, or automatic updates. Understand what it means to install an extension in developer mode and the risks involved, check the source, and then use them.

When many profiles are open, turning on Edge's Efficiency mode, shortening the time before sleeping tabs sleep, and keeping each download profile's extensions down to the Agent and a VPN helps keep memory use down.

---

# Vanney解説

## 1. ブラウザのプロファイルとは

Edgeのプロファイルは、お気に入り、履歴、拡張機能、ログイン状態などを分けて持つ環境の単位である。仕事用と個人用を分ければ、ログイン状態や履歴が混ざらない。

ただし、プロファイルを増やすと窓も増える。タスクバーに同じEdgeのアイコンが並び、どの窓がどのプロファイルか分からなくなる。並行してダウンロードしていると、どの窓で何を落としていたかも分からなくなる。


## 2. Vanneyのコンセプト

Vanneyは、複数のEdgeプロファイルを使って並行してダウンロードを進めるための管理ツールである。プロファイルの作成、拡張機能の管理、ダウンロードそのものはEdgeで行い、Vanneyはそれらを管理するダッシュボードである。

ここでいうプロファイルは、Edgeの中に作る環境の単位で、Vanneyへの登録単位でもある。ブラウザは、そのプロファイルで開いている窓のことである。

本体と2種類の拡張機能（AgentとSender）で構成される。Agentは実際にダウンロードを実行するプロファイルに入れる。SenderはURLをVanneyに送信するためのプロファイルに入れる。

![Vanneyの仕組み](images/vanney-architecture-ja.png)

## 3. Vanneyの機能

各プロファイルの状態、出口IPと国、ダウンロードの進捗・速度・残り時間・終了予定を、一つの画面で見渡せる。

URLはキューに並び、空いているプロファイルを選んで渡す。ページがそのプロファイルのブラウザで開くので、ダウンロードの開始までは人手で進める。始まれば、進捗はVanneyに表示される。

Vanneyは本体と拡張機能の通信にこのPCの `127.0.0.1:8765` を使う。他のプログラムが8765番ポートを使っている場合は先に止めること。

プロファイル行のポッチはネットワーク状態だけを表す。出口IPが本体から見たGlobal IPと一致すれば黄色で、VPNを通っていない素のアドレスで出ている目印になる。一致しなければ緑、ダウンロード中に出口IPが変わればオレンジになる。そのダウンロードが終了・中止すると、出口IPを再確認するまでグレーになり、確認できれば緑（Global IPと一致すれば黄）に戻る。確認できなければ赤である。URL行のポッチは仕事の状態で、完了は緑、失敗は赤、中止はオレンジである。

「前面」ボタンで、そのプロファイルのブラウザを前面に出せる。どの窓がどのプロファイルか分からなくなっても、Vanneyから呼び出せる。

プロファイル行とURL行はドラッグで並び替えられ、順序は保存される。未処理URLにプロファイルを選ぶと、そのプロファイルは予約済みになり、他の未処理URLの候補から外れる。

Vanneyから渡していないダウンロードでも、登録プロファイルで実行中のダウンロードは、一覧に表示される。

ダウンロードの一時停止・再開の機能はない。サイト側の待機、Captcha、ダウンロードの制限回避やログイン操作など、ダウンロードまでに必要な操作はマニュアルで人間が進めなくてはならない。

## 4. Vanneyの利用

[Releases](https://github.com/junkshop-lab/vanney/releases)からZIPをダウンロードして展開し、`Vanney\Vanney.exe` を起動する。拡張機能は、Edgeの `edge://extensions` で開発者モードをオンにし、「展開して読み込み」から `agent` / `sender` フォルダを選んで読み込む。読み込んだ後にフォルダを移動したり名前を変えたりしないこと。

登録は、使うプロファイル一つずつについて行う。プロファイルに `agent` を読み込み、Agentのポップアップで「Vanneyへ登録する」を押すと、Vanneyに仮の名前で表示される。前面ボタンで該当のブラウザが前面に出るので、プロファイル名を確認して、リストから名前を選択して登録する。同じ `agent` フォルダを、登録したいすべてのプロファイルへ読み込む。

![登録手順1：仮の行](images/vanney-register-step1-20261229.png)

![登録手順2：前面に出たブラウザでプロファイル名を確認](images/vanney-register-step2-20261229.png)

![登録手順3：リストから選択](images/vanney-register-step3-20261229.png)

![登録手順4：登録完了](images/vanney-register-step4-20261229.png)

Agentを入れることが登録である。VanneyとAgentの通信はIDで行うため、プロファイル名は行を見分けるための人間の名札に過ぎない。Agentはプロファイル名を読む権限を持っていないので、利用者が自分の目で確認して選ぶ必要がある。名前を間違えて選んでも、ダウンロードは正しいブラウザへ行く。表示名だけが間違いになる。

Senderの導入は任意である。URL探し用のプロファイルに `sender` を読み込む。右クリックメニューから「リンクをVanneyへ送る」または「このページをVanneyへ送る」を選ぶと、キューの一番最後にURLが登録される。Senderは複数のプロファイルに入れることもでき、どのSenderから送っても同じキューに入る。Senderを入れたプロファイルは、Vanneyの登録一覧には表示されない。Senderを使わない場合は、Vanneyの入力欄へURLを貼って追加する。

ブラウザの起動はEdge側で普通に行う。Vanneyからは起動しない。

## 5. 注意

AgentとSenderは、Edgeの開発者モードで読み込む未パッケージ拡張機能で、Microsoft Edge Add-onsの審査、署名、自動更新は通っていない。開発者モードで拡張機能を入れる意味とリスクを理解し、ソースを確認したうえで使うこと。

プロファイルをたくさん開くときは、Edgeの効率モードをオンにしてスリープタブが寝るまでの時間を短くし、ダウンロード用プロファイルの拡張機能はAgentとVPNだけに絞ると、メモリを抑えられる。
