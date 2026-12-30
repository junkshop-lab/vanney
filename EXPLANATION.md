# Vanney Explanation

## 1. What is a browser profile?

The idea is the same in Chrome, but the steps below assume Edge. Note that in Japanese, Chrome calls it 「プロフィール」 while Edge calls it 「プロファイル」; in English, both are simply "profile".

As you use a browser, favorites, history, extensions, sign-in state, and so on keep piling up. These are recorded as a "profile" for each user. Think of a profile as a persona within the browser.

Clicking the round icon at the top right of the browser shows the profile you are currently using.

But have you ever wanted to use the same browser separately for work and for personal use?

If you use one profile for both work and personal use, sign-in states get mixed up. You want to sign in with your personal account, but you get signed in automatically with your work account. Favorites and history get mixed together too. "Wait, am I signed in as work or as personal right now?" is a common story.

## 2. Creating multiple profiles

Clicking the icon at the top right shows a list, with an item "Set up new profile" below it. You can create a profile separate from the one you are using now.

Let's create a personal one. You will be asked to choose between "Sign in to sync data" and "Start without your data". If you sign in and turn sync on, favorites, passwords, settings, extensions, and so on will be aligned with other profiles and other PCs. If you want a different environment per profile, separating them becomes almost meaningless. For a profile whose environment you want to change, choose "Start without your data" and do not sign in. Install the extensions you need individually, afterwards.

Once a profile is created, you can later launch the browser, click the icon at the top right, and call up that profile from the list shown.

However, more profiles means more windows. The taskbar fills with identical Edge icons, and it gradually becomes unclear which window belongs to which profile.

In particular, when downloading files in parallel, you lose track of what you were downloading in which window.

## 3. The Vanney concept

Vanney is a tool for downloading files in parallel across multiple profiles at the same time.

Vanney does not replace the browser. Profile creation, extension management, and the downloads themselves are all done by the browser. Vanney is a dashboard for managing them.

You put the URL of a file you want to download into Vanney's queue. Next, you specify a free profile and hand the URL to it. The page then opens in that profile's browser. Proceed with the actions on the page manually, as usual. Once the download starts, its progress, speed, and expected finish are listed in Vanney.

The IP of each profile is also shown together. For a profile using a VPN extension, its exit IP is shown.

Even if you no longer know which window is which profile, you can bring the browser you want to the front from Vanney.

## 4. Vanney features

Vanney consists of the main app and extensions installed in the browser.

Vanney uses two kinds of profiles: a profile for finding URLs and sending them to Vanney, and profiles that actually do the downloading. In the former, you install the "Vanney Sender" extension. In the latter, you install the "Vanney Agent".

![How Vanney works](vanney-architecture.png)

In a profile with Sender installed, right-click a link you want to download and choose "Send link to Vanney", and the URL goes into Vanney's queue.

A profile with Agent installed is registered in Vanney and shown in the list. Profile name, status (offline / idle / processing / downloading), exit IP, and country are lined up.

In Vanney, select a URL in the queue, specify a free profile, and press the Start button. The URL is sent to the Agent, and the Agent that receives it opens a window. After that, proceed with your usual download steps manually. If you have installed a VPN extension yourself, do that handling here.

When a download starts, Vanney shows a progress bar and percentage, speed, remaining time, and expected finish. A failed URL can be returned to unprocessed and retried in another profile. Even if you quit Vanney while downloads are running, the downloads in each browser do not stop.

At the top of the Vanney window, the Global IP as seen from the main app is shown. The dot on a profile row shows only the network state. If a profile's exit IP matches the Global IP, the dot is yellow: traffic is going out with your plain address, not through a VPN. If it does not match, the dot is green. If the exit IP changes during a download, the dot turns orange and stays orange after a failure, so you can tell whether the IP change may have caused it. If the exit IP cannot be checked at all, the dot is red. An offline profile shows no IP, because its current address is unknown. The dot on a URL row shows the job state instead: red for a failed download, orange for a cancelled one.

Pressing the "Front" button brings that profile's browser to the front. While processing, the opened page is shown; while downloading, the download tab is shown. If the screen being processed changes, for example due to a redirect, the "Front" button on that row blinks to let you know. Pressing it brings the screen up and stops the blinking.

"Cancel" and deleting an unprocessed URL ask for confirmation first, so a stray click does not lose a URL. Deleting a finished URL needs no confirmation. (v1.6.1)

In the URL list, only the URL and Progress columns can be resized by dragging their header borders; the other columns are fixed width, and the Actions column always reserves room for the largest set of buttons. The URL and Progress widths are remembered for the next start. Double-click a header to return to the default widths.

To keep Edge's memory use down when many profiles are open, turn on Efficiency mode and set sleeping tabs to sleep after a short time (tabs that are downloading do not sleep, so Vanney's monitoring is not affected), turn off background running and Startup boost so Edge does not stay resident after its windows are closed, keep each download profile's extensions to the minimum (the Agent and a VPN extension), and turn off Edge features you do not use, such as the sidebar or shopping.

Next to the profile name in the browser row, the icons of the extensions enabled in that profile are shown, up to 3, with the rest shown as "+N". Hovering shows the names. If a profile has only a VPN extension besides the Agent, you can tell at a glance which VPN that profile uses. For this, the Agent reads the list and icons of the other extensions enabled in the same profile. This is read-only: Vanney never operates other extensions (it does not enable, disable, or remove them). A hidden offscreen page is used only to convert the icons to images. The Sender is unchanged. (v1.7.0)

## 5. Using Vanney

Download `Vanney-vX.Y.Z.zip` from the Releases page on GitHub, extract it, and run `Vanney\Vanney.exe` to open the dashboard. The `agent` and `sender` folders in the same folder are loaded into Edge as described below. The exe is not code-signed, so Windows SmartScreen may show a warning on first run. If Python and PySide6 are installed, you can also run the main app `Vanney.py` from source.

Install Agent into the profiles used for downloading. The initial setup is done once per profile.

The main window can be switched between Japanese and English with the JA/EN toggle at the top right. The Agent and Sender displays follow the browser's language.

1. Start Vanney.
2. Open the Edge profile you want to register. You can use a profile you have been using as is.
3. Type `edge://extensions` in the address bar and open it.
4. Turn on "Developer mode" on the left.
5. Press "Load unpacked" and choose the `agent` folder.
6. A profile selection screen appears in Vanney, so choose the profile into which you installed this Agent.

Registration is now complete. From then on, the Edge profile name is shown as is. If you change the name on the Edge side, Vanney follows. Install the same `agent` folder into every profile you want to register.

Install Sender into the profile used to find URLs and send them to Vanney. The steps are the same as for Agent, loading the `sender` folder. Sender is not required. You can also register URLs in the queue by copying and pasting them by hand. The Sender profile is not shown in Vanney's list.

Browsers are launched on the Edge side, as usual. Vanney does not launch them. After that, it is a repetition of putting URLs into the queue and handing them to a free profile in Vanney.

Neither of these two extensions has passed store review. They have no signature and no automatic updates. That is why they must be installed in developer mode. This is also a security concern, so please use them at your own risk. Do not move or rename the `agent` and `sender` folders after loading them.

---

# Vanney解説

## 1. ブラウザのプロファイルとは

考え方はChromeでも同様ですが、手順はEdgeを前提に説明していきます。なお、Chromeでは「プロフィール」と表示されます。

ブラウザを使っていると、お気に入りや履歴、拡張機能、ログイン状態などがどんどん増えていきます。これらは、利用者ごとの「プロファイル」として記録されています。プロファイルは、ブラウザ上での人格みたいなものだと思ってください。

ブラウザの右上にある丸いアイコンをクリックすると、現在使っているプロファイルが表示されます。

でも、同じ環境で、仕事用と個人用にブラウザを使い分けたいと思ったことはありませんか。

一つのプロファイルで仕事用と個人用を併用していると、ログイン状態が混ざってしまいます。個人用でログインしたいのに、仕事用のアカウントで自動的にログインされてしまう。お気に入りや履歴も一緒になってしまう。「あれ、自分は今、仕事用と個人用のどっちでログインしてたっけ？」なんて話はしょっちゅうあります。

## 2. マルチプロファイルを作る

右上のアイコンをクリックすると、リストが表示され、その下に「新しいプロファイルの設定」という項目があります。今使っているプロファイルとは別のプロファイルが作れます。

個人用を作ってみましょう。「サインインしてデータを同期する」と「データなしで開始する」のどちらかを選択することになります。サインインして同期をオンにすると、お気に入りやパスワード、設定、拡張機能などが、他のプロファイルや他のパソコンとそろってしまいます。プロファイルごとに環境を変えたい場合には、せっかく分けた意味がほとんどなくなってしまいます。環境を変えたいプロファイルでは、「データなしで開始する」を選んで、サインインしないでください。必要な拡張機能は、後から個別に入れてください。

一度プロファイルを作成すれば、以後はブラウザを立ち上げて、右上のアイコンをクリックして、表示されるプロファイルのリストから、そのプロファイルを呼び出すことができます。

ただし、プロファイルを増やすと窓も増えます。タスクバーには同じEdgeのアイコンが並び、どの窓がどのプロファイルなのか、だんだん分からなくなってきます。

特に、ファイルを並行してダウンロードしていると、どの窓で何をダウンロードしていたかわからなくなってきます。

## 3. Vanneyのコンセプト

Vanneyは、複数のプロファイルで同時に並行してファイルをダウンロードする際に使うツールです。

Vanneyはブラウザの代わりをしません。プロファイルの作成も、拡張機能の管理も、ダウンロードそのものも、すべてブラウザが行います。Vanneyは、それらを管理するためのダッシュボードです。

ダウンロードしたいファイルのURLをVanneyのキューに入れます。次に、空いているプロファイルを指定してURLを渡します。すると、そのプロファイルのブラウザでページが開きます。ページ内の操作は、普段どおりマニュアルで進めてください。ダウンロードが始まれば、進捗や速度、終了予定がVanneyに一覧表示されます。

各プロファイルのIPも、まとめて表示します。VPN拡張機能を使っているプロファイルでは、その出口のIPが表示されます。

どの窓がどのプロファイルか分からなくなっても、Vanneyから、目的のブラウザを前面に出すことができます。

## 4. Vanneyの機能

Vanneyは、本体と、ブラウザに入れる拡張機能でできています。

Vanneyでは、URLを探してVanneyに送るためのプロファイルと、実際にDLを行うプロファイルの2種類のプロファイルを使います。前者のプロファイルには、拡張機能として「Vanney Sender」をインストールします。後者には、「Vanney Agent」をインストールします。

![Vanneyの仕組み](vanney-architecture.png)

Senderを入れたプロファイルで、DLしたいリンクを右クリックして「リンクをVanneyへ送る」を選ぶと、URLがVanneyのキューに入ります。

Agentを入れたプロファイルは、Vanneyに登録されて一覧に表示されます。プロファイル名、状態（未接続・空き・処理中・DL中）、出口IPと国が並びます。行はポッチかプロファイル名を掴んでドラッグすると並び替えられ、順序は保存されます。未処理URLの割り当て選択肢も、画面の並び順で出ます。選択肢には空きのプロファイルだけが並び、「空きあり／空きなし」は閉じた状態の表示で選択肢には含まれません。開いたときは選択中のプロファイルが反転表示されます。未処理URLの行も、URL表示を掴んでドラッグするとキューの順序を並び替えられ、順序は保存されます。処理中・DL中・完了などの行の相対順序は変わりません。未処理URLでプロファイルを選択すると、そのプロファイルは予約済みになり、他の未処理URLの割り当て候補から外れます。選択を外すと候補に戻ります。

Vanneyで、キューに入っているURLを選んで、空いているプロファイルを指定して、処理のボタンを押します。AgentにURLが送られ、URLを受け取ったAgentではウィンドウが開きます。あとはいつものDLの手順をマニュアルで進めてください。自分でVPN拡張機能をインストールしている場合は、ここでその処理をしてください。

ダウンロードが始まると、進捗の棒グラフとパーセント、速度、残り時間、終了予定がVanneyに表示されます。失敗したURLは未処理に戻して、別のプロファイルで処理し直すことができます。DL実行中にVanneyを終了しても、各ブラウザのDLは終了しません。

Vanneyの画面上部には、本体から見たGlobal IPが表示されます。プロファイル行のポッチはネットワーク状態だけを表します。プロファイルの出口IPがGlobal IPと一致すると黄色のポッチが付きます。VPNを通っていない、素のアドレスで出ているという目印です。一致しなければ緑です。ダウンロード中に出口IPが変わるとオレンジになり、失敗後も残るので、IP変化が原因かどうか切り分けられます。出口IPを確認できないときは赤です。IP欄には失敗の種類（時間切れ／接続失敗／応答エラー）が出て、詳しい理由はツールチップで確認できます。照会先ごとに6秒の時間切れがあるため、応答が返らないまま止まっても「時間切れ」で終わります。未接続のプロファイルは現在のIPが分からないため、IP欄は空欄になります。URL行のポッチは仕事の状態を表し、失敗すると赤、中止するとオレンジです。

「前面」ボタンを押すと、そのプロファイルのブラウザが前面に出ます。処理中なら開いたページ、DL中ならダウンロードのタブが表示されます。処理中の画面がリダイレクトなどで変わると、その行の「前面」ボタンが点滅して知らせます。押すと画面が出て点滅が止まります。

「中止」は押すと確認ダイアログが出ます。「削除」も、未処理・失敗・中止のURLでは確認ダイアログが出ます。再度実施する可能性があるためです。完了したURLの削除は確認なしで消えます。

Vanneyから渡していないダウンロードも、登録プロファイルで始まればURL一覧に表示されます。ファイル名の横に「（Vanney外）」と付き、プロファイル名と進捗が出ます。表示専用で、処理・保留・中止・削除のボタンはなく、終わると行は消えます。

URL一覧で幅を変えられるのはURL欄と進捗欄だけです。見出しの境界をドラッグして変え、幅は保存されて次回起動でも保たれます。他の欄は固定幅で、操作欄はボタンが一番多い状態の幅を常時確保します。表全体は常に窓の幅に収まります。窓を広げるとURL欄が広がり、狭めるとURL欄から縮むので、保存された幅が窓からはみ出すことはありません。見出しをダブルクリックすると初期の幅に戻ります。プロファイル行とURL行は、縦線のない長方形の枠で囲まれ、上下の線は隣の行と共有します。状態が変わって一覧を作り直しても、スクロール位置は保たれます。

プロファイルをたくさん開くときは、Edgeのメモリを抑える設定が効きます。効率モードをオンにしてスリープタブが寝るまでの時間を短くする（ダウンロード中のタブは寝ないため、Vanneyの監視には影響しません）、バックグラウンド実行とスタートアップブーストをオフにして窓を閉じた後にEdgeを残さない、ダウンロード用プロファイルの拡張機能は最小限（AgentとVPNだけ）にする、サイドバーやショッピングなど使わない機能を切る、といったあたりです。

ブラウザ行のプロファイル名の横には、そのプロファイルで有効な拡張機能のアイコンが出ます。未接続のプロファイルでは、IP欄と同様にアイコンも空欄になります。最大3個までで、残りは「+N」と表示し、名前はツールチップで確認できます。Agentの他にVPN拡張機能だけを入れているプロファイルなら、どのVPNを使っているかが一目で分かります。このためAgentは、同じプロファイルで有効な他の拡張機能の一覧とアイコンを読み取ります。読み取りだけで、Vanneyが他の拡張機能を操作（有効化・無効化・削除）することはありません。アイコンを画像へ変換するためだけに、非表示ページ（offscreen）を使います。Senderは変更ありません（v1.7.0）。

## 5. Vanneyの利用

GitHubのReleasesページから `Vanney-vX.Y.Z.zip` をダウンロードして展開し、`Vanney\Vanney.exe` を起動するとダッシュボードが開きます。同じフォルダにある `agent` / `sender` フォルダは、下の手順でEdgeへ読み込みます。exeにはコード署名がないため、初回起動時にWindows SmartScreenの警告が出る場合があります。PythonとPySide6が入っていれば、ソースの本体 `Vanney.py` を実行することもできます。

DLに使うプロファイルにはAgentをインストールします。初回設定は、プロファイルごとに一度だけ行います。

本体の画面は右上のJA/ENトグルで日本語と英語を切り替えられます。AgentとSenderの表示は、ブラウザの言語に追随します。

1. Vanneyを起動します。
2. 登録したいEdgeプロファイルを開きます。以前から使っているプロファイルをそのまま使えます。
3. アドレスバーに `edge://extensions` と入力して開きます。
4. 左側の「開発者モード」をオンにします。
5. 「展開して読み込み」を押し、`agent` フォルダを選びます。
6. Vanneyに仮の名前（仮1、仮2…）で表示され、プロファイル選択画面が出ます。Vanneyがまずそのブラウザを前面に出すので、前に出たブラウザのプロファイル名を確認し、その名前を画面の一覧から選んでOKを押してください。

これで登録完了です。仮の名前がEdgeのプロファイル名に変わり、以後はそのまま表示されます。Edge側で名前を変えれば、Vanney側も追随します。同じ `agent` フォルダを、登録したいすべてのプロファイルへ入れてください。

登録手順を図で示します（画面は架空データです）。

1. Agentを入れると、仮の名前（仮3）で表示され、「登録」ボタンが出ます。

![登録手順1：仮の行](vanney-register-step1-20261229.png)

2. 「登録」を押すと、そのブラウザが前面に出ます。右上のプロファイル名（Vanney3）を確認します。

![登録手順2：前面に出たブラウザでプロファイル名を確認](vanney-register-step2-20261229.png)

3. 確認した名前を、Vanneyの選択画面の一覧から選んでOKを押します。

![登録手順3：リストから選択](vanney-register-step3-20261229.png)

4. 仮の名前がプロファイル名（Vanney3）に変わり、ボタンは「登録解除」に切り替わります。これで登録完了です。

![登録手順4：登録完了](vanney-register-step4-20261229.png)

登録について少し説明します。Agentを入れることが登録です。VanneyとAgentの通信はIDで行うため、プロファイル名は行を見分けるための人間の名札に過ぎません。ブラウザにインストールしたAgentは、ブラウザのプロファイル名を読む権限を持っていません。このため、利用者が自分の目で該当のプロファイルを確認して登録する必要があります。手順6で一度だけ、前面に出たブラウザの名前を目で確認してもらいます。入れた直後ならそのブラウザは必ず開いているので、間違えにくい形です。名前を間違えて選んでも、ダウンロードは正しいブラウザへ行きます。表示名だけが間違いになり、その後その（間違った）プロファイルの名前をEdgeで変えると表示も追随して変わります。直すには、その行の「登録解除」を押し、そのプロファイルのVanney Agentポップアップから登録し直して、手順6の確認をやり直してください。

URLを探して、Vanneyに送るプロファイルには、Senderをインストールします。手順はAgentと同じで、`sender` フォルダを読み込みます。Senderは必須ではありません。手作業でURLをコピー＆ペーストしても、キューにURLを登録することはできます。Senderプロファイルは、Vanneyの一覧には表示されません。

ブラウザの起動は、普段どおりEdge側で行います。Vanneyからは起動しません。あとは、URLをキューへ入れ、Vanneyで空いているプロファイルへ渡す、という繰り返しです。

以上2種類の拡張機能は、ストアの審査も通っていません。署名も自動更新もありません。このため開発者モードにしてインストールしないといけません。セキュリティ上の問題にもなりますので、ここは、自己責任でお願いします。`agent` フォルダと `sender` フォルダは、読み込んだ後に移動したり名前を変えたりしないでください。
