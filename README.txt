Vanney v1.11.0 (Agent registration)

A management tool for using several browser profiles side by
side to download files in parallel.

Create the profiles and install the extensions you need
beforehand. Vanney registers only Edge profiles that have the
Vanney Agent installed, and shows each registered browser's
exit IP and country, the processing state of each URL, and
download status on one screen.

The name is a coined word: "vanne", French for a valve or
sluice gate, plus "-ey".

Download Vanney-vX.Y.Z.zip from the Releases page on GitHub,
extract it, and run Vanney.exe in the Vanney folder. The
agent and sender folders in the same folder are loaded into
Edge as described below. The exe is not code-signed, so
Windows SmartScreen may show a warning on first run. You can
also run Vanney.py from source if Python and PySide6 are
installed.

First-time setup (once per profile)
1. Run Vanney.exe (or Vanney.py, if running from source).
2. Open the Edge profile you want to register. You can use a
   profile you already use.
3. Type edge://extensions in the address bar and open it.
4. Turn on "Developer mode" on the left.
5. Click "Load unpacked" and choose the agent folder.
6. When Vanney Agent appears in the list and its switch is on,
   the profile appears in Vanney under a temporary name
   (Temp 1, Temp 2, ...), and a profile selection dialog
   opens. Vanney first brings that browser to the front.
   Check the profile name shown in the browser that came
   forward, then choose that name from the list in the
   dialog and press OK.
7. The temporary name becomes the Edge profile name. From
   then on, the Edge profile name is shown as-is. Rename
   it in Edge and Vanney follows.

Registration in pictures (fictional data):
1. vanney-register-step1-20261229.png - the profile appears
   under a temporary name (Temp 3) with a "Register" button.
2. vanney-register-step2-20261229.png - pressing Register
   brings that browser to the front; check the profile name
   at the top right (Vanney3).
3. vanney-register-step3-20261229.png - choose that name
   from the list in Vanney's dialog and press OK.
4. vanney-register-step4-20261229.png - the temporary name
   becomes the profile name (Vanney3) and the button
   switches to "Unregister". Registration is complete.

About registration: installing the Agent is what registers a
profile. Vanney talks to each Agent by its ID, so the profile
name is only a name tag for you to tell the rows apart; the
The Agent installed in the browser does not have permission to read the browser's profile name. That is why you need to check the profile with your own eyes and register it. That is why
you confirm the name once, by eye, in step 6. If you pick
the wrong name, downloads still go to the right browser;
only the displayed name is wrong (and it then follows the
wrong profile's name if that profile is renamed in Edge).
To fix it, press "Unregister" on that row, then register
again from the Vanney Agent popup in that profile and
repeat the check in step 6.
8. Install VPN extensions in each profile as usual.

Installing the Agent is what registers a profile with Vanney.
Install the same agent folder into every Edge profile you want
to register; you do not need a separate Agent folder per
profile.

Dedicated URL sender profile (optional)
1. Prepare an Edge profile for finding URLs.
2. In that profile, open edge://extensions and use developer
   mode to "Load unpacked" the sender folder.
3. Right-click a link and choose "Send link to Vanney",
   right-click a page and choose "Send this page to Vanney",
   or send the current page from the Vanney Sender popup.
4. Sent URLs go into Vanney's unprocessed queue. The sender
   profile does not appear in the registered browser list.
5. A URL that is already unprocessed, processing or
   downloading is not added again as a duplicate. A completed,
   cancelled or failed URL can be sent again to add it.

Usage
- Use the JA / EN switch at the top right of the window to
  change the display language. The initial language follows
  the OS locale, and your choice is remembered. The Agent
  and Sender follow the browser's UI language.
- Start browsers normally in Edge. Vanney does not start them.
- The upper area shows each registered browser's state, exit
  IP and country. States are "Idle", "Processing",
  "Downloading" and "Offline".
- "Front" brings that browser to the front: the URL tab while
  processing, the downloads tab while downloading.
- "IP" re-checks the exit IP and country. The Agent also
  reports every 5 minutes.
- The top of the window shows the Global IP (IPv4 / IPv6) as
  seen from Vanney itself, checked at startup and every
  5 minutes.
- The dot on a profile row shows only the network state:
  green when normal, yellow when the exit IP matches the
  Global IP (tooltip: "This is the global address."), orange
  when the exit IP changed during a download, and red when
  the exit IP cannot be checked at all. An offline profile
  shows no IP, because its current address is unknown.
  The orange dot stays after a failure, so you can tell
  whether an IP change may have caused it; it clears when
  the next download starts in that profile. When the IP
  check fails, the IP column shows the kind of failure
  (timeout / connection / bad response); hover to see the
  detailed reason. Each lookup source times out after
  6 seconds, so a stuck check ends as a timeout instead
  of leaving the display unchanged.
- The dot on a URL row shows the job state: red when the
  download failed, orange when cancelled, and yellow while
  processing or downloading through the Global IP. A failed
  row can be returned to unprocessed with "Hold" and retried
  in another browser.
- Profile names are shown as they are in Edge. A browser that
  has not been matched yet shows a "Register" button.
  Pressing it brings that browser to the front first; check
  the profile name in the browser that came forward, then
  choose that name from the list.
- Drag a profile row by its dot or profile name to reorder
  the registered profiles. The order is remembered, and the
  assignment choices for unprocessed URLs follow the same
  order. The choices contain only idle profiles; "Idle
  available" / "No idle profile" is only the closed display,
  not a choice. The currently chosen profile is highlighted
  when the list opens.
- Drag an unprocessed URL row by its URL to reorder the
  queue. The order is remembered. Rows that are processing,
  downloading or finished keep their relative order.
- Once you choose a profile for an unprocessed URL, that
  profile is reserved: it disappears from the choices for
  the other unprocessed URLs until you clear the choice.
- "Unregister" unregisters the browser from Vanney. To register
  again, open the Vanney Agent icon at the top right of Edge
  and press "Register with Vanney".
- Adding a URL creates an unprocessed row. The choices show
  only profiles that are idle at that moment ("No idle
  profile" if none). Choose a profile and press "Start" to
  open the URL in that browser.
- If the page being processed changes, for example by a
  redirect, that row's "Front" button blinks. Pressing it
  shows the page and stops the blinking.
- Operate the page by hand.
- When a download starts, the same URL row becomes
  "Downloading". The progress cell shows a bar with the
  percentage and received / total size; the next cell shows
  speed, remaining time and expected finish time.
- Progress is shown to two decimal places, and GB sizes too.
- Speed is the average over the last 30 seconds.
- "Hold" returns the URL to unprocessed so it can be handled
  again in another browser. It does not close the open tab.
- "Cancel" stops the download itself through the Agent.
  It cannot be resumed. The row becomes "Cancelled" with
  an orange dot.
- "Cancel" asks for confirmation first, and so does
  deleting an unprocessed, failed or cancelled URL, since
  those may be run again. Deleting a completed URL needs
  no confirmation.
- In the URL list, only the URL and Progress columns can be
  resized by dragging their header borders; the other columns
  are fixed width, and the Actions column always reserves
  room for the largest set of buttons. The URL and Progress
  widths are remembered for the next start. The table always
  fits the window width: widening the window widens the URL
  column, and narrowing it shrinks the URL column first, so
  saved widths never overflow the window. Double-click a
  header to return to the default widths.
- Download history and completed URLs are kept for the last
  day only.
- Vanney does not pause or resume downloads.
- Downloads not handed over by Vanney also appear in the URL
  list if they start in a registered profile, marked
  "(External)" with the profile name and progress. They are
  display-only (no Start / Hold / Cancel / Delete buttons)
  and the row disappears when the download finishes.
- The browser row shows the icons of the extensions enabled
  in that profile next to the profile name, up to 3, with
  the rest shown as "+N". Hover to see the names. (v1.7.0)
  An offline profile shows no extension icons either, for
  the same reason as the IP column.
  For this, the Agent reads the list and icons of the other
  extensions enabled in the same profile. Vanney never
  operates other extensions (it does not enable, disable,
  or remove them). A hidden offscreen page is used only to
  convert the icons to images. The Sender is unchanged.

Keeping Edge memory use down (advice)
- Turn on Efficiency mode in Edge settings, and set sleeping
  tabs to sleep after a short time. Tabs that are
  downloading do not sleep, so Vanney's monitoring is not
  affected.
- Turn off "continue running background extensions and apps
  when Microsoft Edge is closed" and Startup boost, so Edge
  does not stay resident after its windows are closed.
- Keep the extensions in each download profile to the
  minimum (the Agent and a VPN extension). Turn off Edge
  features you do not use, such as the sidebar or shopping.

Upgrading from v1.10.0
- Overwrite Vanney.py only. The Agent and Sender are
  unchanged, so no extension reload is needed. settings.json
  can stay as it is.

Upgrading from v1.9.0
- Overwrite Vanney.py and the contents of the agent folder,
  and reload Vanney Agent in edge://extensions in each
  profile (the Agent gained a lookup timeout). The Sender
  is unchanged. settings.json can stay as it is; the
  profile order is added to it.

Upgrading from v1.8.x
- Overwrite Vanney.py and the contents of the agent folder,
  and reload Vanney Agent in edge://extensions in each
  profile. The Sender is unchanged.

Upgrading from v1.5.0
- Overwrite Vanney.py and the contents of the agent and sender
  folders, and reload Vanney Agent and Vanney Sender in
  edge://extensions in each profile. The main window now has
  a JA / EN language switch, and the Agent and Sender follow
  the browser's UI language.

Upgrading from older versions
- The old profiles folder is no longer used. If you do not
  need the VPN extensions, cookies and login state of the old
  Vanney-only profiles inside it, you can throw it away.
- extension-profile1 to extension-profile6, the launch batch
  files and the numbered-icon scripts are no longer used.
- Install the new agent folder's Vanney Agent into your
  existing Edge profiles.
- In profiles where the old Vanney Reporter remains, remove
  the old Reporter. The new Vanney does not accept reports
  from it.
- Do not move or rename the agent folder after loading it. If
  you move it, remove the Agent and load it again from the
  new location.

Requirements: Microsoft Edge (Python and PySide6 are also
needed to run from source)
Example: py Vanney.py

The IP check uses ipwho.is first, falling back to GeoJS,
ipinfo and ipapi.co in that order.

================================================================
Japanese / 日本語
================================================================

Vanney v1.11.0（Agent登録方式）

複数のプロファイルを使い分けて、並行してファイルのDLを進める
ための管理ツールです。

プロファイルの作成や、必要な拡張機能のインストールは事前に
行ってください。Vanneyは、Vanney Agentを入れたEdgeプロファイル
だけを登録し、登録されたブラウザの出口IPと国、URLの処理状態、
ダウンロード状況を見渡します。

名前は、フランス語でバルブ・水門を意味する vanne に -ey を
付けた造語です。

GitHubのReleasesページから Vanney-vX.Y.Z.zip をダウンロード
して展開し、Vanneyフォルダの中の Vanney.exe を起動して
ください。同じフォルダにある agent / sender フォルダは、
下の手順でEdgeへ読み込みます。exeにはコード署名がないため、
初回起動時にWindows SmartScreenの警告が出る場合があります。
PythonとPySide6が入っていれば、ソースの Vanney.py を
実行することもできます。

初回設定（プロファイルごとに一度だけ）
1. Vanney.exe を起動します（ソースから動かす場合は
   Vanney.py を実行します）。
2. 登録したいEdgeプロファイルを開きます。
   以前から使っているプロファイルをそのまま使えます。
3. アドレスバーに edge://extensions と入力して開きます。
4. 左側の「開発者モード」をオンにします。
5. 「展開して読み込み」を押し、agent フォルダを選びます。
6. 一覧に Vanney Agent が出て、スイッチがオンになると、Vanneyに
   仮の名前（仮1、仮2…）で表示され、プロファイル選択画面が
   出ます。Vanneyがまずそのブラウザを前面に出すので、前に出た
   ブラウザのプロファイル名を確認し、その名前を画面の一覧から
   選んでOKを押してください。
7. 仮の名前がEdgeのプロファイル名に変わります。以後は、Edgeの
   プロファイル名をそのまま表示します。Edge側で名前を変えれば、
   Vanney側も追随します。

登録手順の図（架空データ）:
1. vanney-register-step1-20261229.png - 仮の名前（仮3）で
   表示され、「登録」ボタンが出ます。
2. vanney-register-step2-20261229.png - 「登録」を押すと
   そのブラウザが前面に出ます。右上のプロファイル名
   （Vanney3）を確認します。
3. vanney-register-step3-20261229.png - 確認した名前を
   Vanneyの選択画面の一覧から選んでOKを押します。
4. vanney-register-step4-20261229.png - 仮の名前が
   プロファイル名（Vanney3）に変わり、ボタンは「登録解除」に
   切り替わります。これで登録完了です。

登録について：Agentを入れることが登録です。VanneyとAgentの
通信はIDで行うため、プロファイル名は行を見分けるための
人間の名札に過ぎません。ブラウザにインストールしたAgentは、ブラウザのプロファイル名を読む権限を持っていません。このため、利用者が自分の目で該当のプロファイルを確認して登録する必要があります。
6で一度だけ目で確認してもらいます。名前を
間違えて選んでも、ダウンロードは正しいブラウザへ行きます。
表示名だけが間違いになり、その後その（間違った）プロファイルの
名前をEdgeで変えると表示も追随して変わります。直すには、
その行の「登録解除」を押し、そのプロファイルのVanney Agent
ポップアップから登録し直して、6の確認をやり直してください。
8. VPN拡張は、各プロファイルで通常どおり入れてください。

Agentを入れることが、Vanneyへの登録です。同じ agent フォルダを、
登録したいすべてのEdgeプロファイルへ入れてください。
プロファイルごとのAgentフォルダは要りません。

URL送信専用プロファイル（任意）
1. Edgeで「送信専用」という名前のプロファイルを用意します。
2. そのプロファイルで edge://extensions を開き、開発者モードで
   sender フォルダを「展開して読み込み」します。
3. リンクを右クリックして「リンクをVanneyへ送る」、ページ上で
   右クリックして「このページをVanneyへ送る」、またはVanney Sender
   のポップアップから現在のページを送れます。
4. 送られたURLはVanneyの未処理キューへ入ります。送信専用
   プロファイルは登録プロファイル一覧には表示されません。
5. 同じURLが未処理・処理中・DL中の場合は、重複として追加しません。
   完了・中止・失敗したURLは、もう一度送れば追加します。

使い方
- 画面右上のJA / ENスイッチで表示言語を切り替えられます。
  初期値はOSの言語に合わせ、選択は保存されます。Agentと
  Senderはブラウザの表示言語に追随します。
- ブラウザの起動はEdge側で普通に行います。Vanneyからは起動しません。
- 上段には登録済みブラウザの状態、出口IP、国を表示します。
  状態は「空き」「処理中」「DL中」「未接続」です。
- 「前面」はそのブラウザを前面に出します。処理中ならURLのタブ、
  DL中ならダウンロードタブを表示します。
- 「IP」は出口IPと国を再確認します。Agentは5分ごとにも報告します。
- 画面上部に、Vanney本体から見たGlobal IP（IPv4／IPv6）を表示します。
  起動時と5分ごとに照会します。
- プロファイル行のポッチはネットワーク状態だけを表します。
  正常なら緑、出口IPがGlobal IPと一致すると黄色（ツールチップは
  「Globalアドレスです。」）、ダウンロード中に出口IPが変わると
  オレンジ、出口IPを確認できないと赤です。未接続のプロファイルは
  現在のIPが分からないため、IP欄は空欄になります。オレンジは
  失敗後も残るので、IP変化が原因かどうか切り分けられます。
  次にそのプロファイルでダウンロードが始まると消えます。
  IP確認に失敗したときは、IP欄に失敗の種類（時間切れ／
  接続失敗／応答エラー）を表示し、詳しい理由はツールチップで
  確認できます。照会先ごとに6秒の時間切れがあるため、
  応答が返らないまま止まっても「時間切れ」で終わります。
- URL行のポッチは仕事の状態を表します。失敗すると赤、中止すると
  オレンジ、処理中・DL中にGlobal IPで出ていると黄色です。
  失敗した行は「保留」で未処理へ戻し、別のブラウザで
  リトライできます。
- プロファイル名はEdge側の名前をそのまま表示します。対応付けが
  済んでいないブラウザには「登録」ボタンが出ます。押すとまず
  そのブラウザが前面に出るので、前に出たブラウザのプロファイル名を
  確認して、その名前を一覧から選んでください。
- 登録プロファイルの行は、ポッチかプロファイル名を掴んで
  ドラッグすると並び替えられます。順序は保存され、未処理URLの
  割り当て選択肢も同じ順で出ます。選択肢には空きのプロファイル
  だけが並び、「空きあり／空きなし」は閉じた状態の表示で
  選択肢には含まれません。開いたときは選択中のプロファイルが
  反転表示されます。
- 未処理URLの行は、URL表示を掴んでドラッグするとキューの
  順序を並び替えられます。順序は保存されます。処理中・DL中・
  完了などの行の相対順序は変わりません。
- 未処理URLでプロファイルを選択すると、そのプロファイルは
  予約済みになり、他の未処理URLの割り当て候補から外れます。
  選択を外すと候補に戻ります。
- 「登録解除」はVanneyへの登録を解除します。再登録するには、Edge右上の
  Vanney Agentアイコンを開き、「Vanneyへ登録する」を押してください。
- URLを追加すると、未処理の行になります。選択肢には、その時点で
  空きのプロファイルだけが出ます（空きがなければ「空きなし」）。
  プロファイルを選んで「処理」を押すと、そのブラウザでURLを開きます。
- 処理中の画面がリダイレクトなどで変わると、その行の「前面」
  ボタンが点滅します。押すと画面が出て点滅が止まります。
- ページ内の操作は人手で進めてください。
- ダウンロードが始まると、同じURLの行が「DL中」になります。
  進捗の枠には棒グラフと、％・受信量／全体量を表示します。
  隣の枠には速度・残り時間と、終了予定時刻を表示します。
- 進捗は小数点以下2桁まで表示し、GB表示も小数点以下2桁にします。
- 速度は直近30秒間の平均で計算します。
- 「保留」はURLを未処理へ戻し、別のブラウザで処理し直せるように
  します。開いているタブは閉じません。
- 「中止」はAgentを通じてダウンロード自体を止めます。
  再開はできません。行は「中止」になり、ポッチはオレンジです。
- 「中止」は押すと確認ダイアログが出ます。「削除」も、
  未処理・失敗・中止のURLでは確認ダイアログが出ます
  （再度実施する可能性があるためです）。完了したURLの
  削除は確認なしで消えます。
- URL一覧で幅を変えられるのはURL欄と進捗欄だけです。見出しの
  境界をドラッグして変え、幅は保存されて次回起動でも保たれます。
  他の欄は固定幅で、操作欄はボタンが一番多い状態の幅を常時
  確保します。表全体は常に窓の幅に収まります。窓を広げると
  URL欄が広がり、狭めるとURL欄から縮むので、保存された幅が
  窓からはみ出すことはありません。見出しをダブルクリック
  すると初期の幅に戻ります。
- ダウンロード履歴と完了したURLは直近1日分だけ残します。
- 一時停止・再開はしません。
- Vanneyから渡していないダウンロードも、登録プロファイルで
  始まればURL一覧へ表示します。ファイル名の横に「（Vanney外）」と
  付き、プロファイル名と進捗が出ます。表示専用で、処理・保留・
  中止・削除のボタンはなく、終わると行は消えます。
- ブラウザ行では、プロファイル名の横に、そのプロファイルで
  有効な拡張機能のアイコンが出ます。未接続のプロファイルでは、
  IP欄と同様にアイコンも空欄になります。最大3個までで、残りは
  「+N」と表示し、名前はツールチップで確認できます
  （v1.7.0）。このためAgentは、同じプロファイルで有効な
  他の拡張機能の一覧とアイコンを読み取ります。Vanneyが
  他の拡張機能を操作（有効化・無効化・削除）することは
  ありません。アイコンを画像へ変換するためだけに、非表示
  ページ（offscreen）を使います。Senderは変更ありません。

Edgeのメモリを抑える設定（アドバイス）
- Edgeの設定で効率モードをオンにし、スリープタブが寝るまでの
  時間を短くしてください。ダウンロード中のタブは寝ないため、
  Vanneyの監視には影響しません。
- 「Microsoft Edge を閉じたときにバックグラウンド拡張機能と
  アプリの実行を続ける」とスタートアップブーストをオフにすると、
  窓を閉じた後にEdgeが残らなくなります。
- ダウンロード用プロファイルの拡張機能は最小限（AgentとVPNだけ）
  にし、サイドバーやショッピングなど使わない機能は切って
  ください。

v1.10.0から入れ替える場合
- Vanney.py を上書きするだけです。AgentとSenderは変更
  ないため、拡張機能の再読み込みは不要です。
  settings.json はそのままで構いません。

v1.9.0から入れ替える場合
- Vanney.py と agent フォルダの中身を上書きし、各プロファイルの
  edge://extensions で Vanney Agent を再読み込みしてください
  （AgentにIP照会の時間切れが入りました）。Senderは変更
  ありません。settings.json はそのままで構いません。
  プロファイルの並び順が追加で保存されます。

v1.8.xから入れ替える場合
- Vanney.py と agent フォルダの中身を上書きし、各プロファイルの
  edge://extensions で Vanney Agent を再読み込みしてください。
  Senderは変更ありません。

v1.5.0から入れ替える場合
- Vanney.py と agent / sender フォルダの中身を上書きし、各
  プロファイルの edge://extensions で Vanney Agent と
  Vanney Sender を再読み込みしてください。本体にJA / ENの
  言語切り替えスイッチが付き、AgentとSenderはブラウザの
  表示言語に追随するようになりました。

v1.4.xから入れ替える場合
- Vanney.py と agent フォルダの中身を上書きし、各プロファイルの
  edge://extensions で Vanney Agent を再読み込みしてください。
  割り当て選択肢を空きのみ表示にし、処理中画面の変化で
  「前面」ボタンが点滅するようになりました。

v1.3.xから入れ替える場合
- Vanney.py を上書きするだけです。Global IP表示を追加し、
  黄色ポッチの意味を「出口IPがGlobalアドレスと一致」に変えました。

v1.3.1から入れ替える場合
- Vanney.py を上書きするだけです。ツールチップを自前表示にして、黄色地に黒文字で出るようにしました。

v1.3.0から入れ替える場合
- Vanney.py を上書きするだけです。ツールチップを黄色地に黒文字へ直しました。

v1.2.2から入れ替える場合
- Vanney.py と README.txt を上書きし、sender フォルダを追加して
  ください。settings.json はそのまま残してください。
- 処理用 agent フォルダはv1.2.2から変わっていないため、既存の
  Vanney Agentを再読み込みする必要はありません。
- Vanneyを終了しても、Edgeで進行中のダウンロードは切れません。
  新しいVanneyを起動すると、進行中のものは自動でDL中として
  リストへ戻ります。

旧版から入れ替える場合
- 旧版の profiles フォルダは使いません。中にあるVanney専用
  プロファイルのVPN拡張、Cookie、ログイン状態も使わないなら、
  ゴミ箱へ入れて構いません。
- extension-profile1〜extension-profile6、起動用バッチ、
  番号アイコン用スクリプトも使いません。
- 既存のEdgeプロファイルへ、新しい agent フォルダの
  Vanney Agent を入れてください。
- 旧Vanney Reporterが残っているプロファイルでは、旧Reporterを
  削除してください。新しいVanneyは旧Reporterの報告を受け付けません。
- agent フォルダは、読み込んだ後に移動したり名前を変えたり
  しないでください。別の場所へ移した場合は、Agentを削除して
  新しい場所から読み込み直してください。

必要なもの: Microsoft Edge（ソースから動かす場合は
PythonとPySide6も必要です）
実行例: py Vanney.py

IP確認先は ipwho.is を第一候補とし、失敗したら GeoJS、ipinfo、
ipapi.co の順に切り替えます。
