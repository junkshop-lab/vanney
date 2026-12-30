<img src="docs/images/vanney-logo.png" width="720" alt="Vanney">

[English](README.md) | 日本語

# Vanney

## 1. Vanneyの機能

複数のEdgeプロファイルを使って、並行してダウンロードを進めるための管理ツール。

本体と2種類の拡張機能（AgentとSender）で構成される。
Agentは実際にダウンロードを実行するプロファイルにインストールする。
SenderはURLをVanneyに送信するためのプロファイルにインストールする。

ここでいうプロファイルは、Edgeの中に作る環境の単位で、Vanneyへの登録単位でもある。ブラウザは、そのプロファイルで開いている窓のこと。

各プロファイルの状態、出口IPと国、ダウンロードの進捗・速度・残り時間・終了予定を、一つの画面で見渡せる。ダウンロードそのものは各プロファイルのブラウザが行い、ページ内の操作は人手で進める。

<img src="docs/images/vanney-architecture-ja.png" width="900" alt="Vanneyの仕組み">

詳しい背景は[Vanney解説](docs/EXPLANATION.md)をご覧ください。

## 2. 展開と起動

[Releases](https://github.com/junkshop-lab/vanney/releases)から `Vanney-vX.Y.Z.zip` をダウンロードして展開すると、本体と必要なパッケージ、2種類の拡張機能（`agent`と`sender`のフォルダ）ができる。

起動は `Vanney\Vanney.exe` から。exeにはコード署名がないため、初回起動時にWindows SmartScreenの警告が出る場合がある。

拡張機能は、Edgeの拡張機能画面（`edge://extensions`）で開発者モードをオンにし、「展開して読み込み」からフォルダを選んで読み込む。読み込んだ後に `agent` / `sender` フォルダを移動したり名前を変えたりしないこと。移した場合は、拡張機能を削除して新しい場所から読み込み直す。

## 3. 使い方

### (1) 登録作業

使うEdgeプロファイルを先に作り、Vanneyを起動しておく。

プロファイルに `agent` を拡張機能として読み込み、Agentのポップアップで「Vanneyへ登録する」を押すと、Vanneyに新しくAgentが追加される。前面ボタンで該当のブラウザが前面に出るので、プロファイル名を確認して、リストから名前を選択して登録する。使用するプロファイル一つずつについて、この作業を繰り返す。

同じ `agent` フォルダを、登録したいすべてのプロファイルへ読み込む。VPN拡張機能は、各プロファイルで通常どおり入れる。

Senderの導入は任意。URL探し用のプロファイルに `sender` を拡張機能として読み込む。Senderを入れたプロファイルは、Vanneyの登録一覧には表示されない。

### (2) 使用方法

Senderを入れたプロファイルのブラウザでダウンロードしたいURLを見つけて、右クリックメニューから「リンクをVanneyへ送る」または「このページをVanneyへ送る」を選ぶと、Vanneyのキューの一番最後にURLが登録される。Senderを使わない場合は、Vanneyの入力欄へURLを貼って追加する。

Vanneyでは、キューに登録されたURLについてプロファイルを選んで「処理」ボタンを押すと、該当のプロファイルのブラウザでそのURLが開くので、マニュアルでダウンロードの開始まで進める。

ダウンロードが始まると、キューの行がDL中の表示に変わり、進捗・速度・残り時間・終了予定が出る。

<img src="docs/images/vanney-screenshot-ja.png" width="900" alt="Vanney本体画面（日本語UI）">

ブラウザの起動はEdge側で普通に行う。Vanneyからは起動しない。

ダウンロードの一時停止・再開はしない。サイト側の待機、Captcha、ダウンロード制限を自動で進める機能もない。

## 4. 注意

AgentとSenderは、Edgeの開発者モードで読み込む未パッケージ拡張機能で、Microsoft Edge Add-onsの審査、署名、自動更新は通っていない。

Agentの権限は、タブ、ダウンロード、保存領域、アラーム、同じプロファイルで有効な他の拡張機能の一覧とアイコンの読み取り、そのアイコンを画像へ変換するためだけの非表示ページ（offscreen）と、IP確認サイトおよび `127.0.0.1` 上のVanney本体への通信に限る。ページの中身を読む権限はない。ただし、タブのURL、ダウンロード先、ファイル名は扱う。Senderの権限は、現在のタブと右クリックメニュー、`127.0.0.1` 上のVanney本体への通信だけである。

開発者モードで拡張機能を入れる意味とリスクを理解し、ソースを確認したうえで使うこと。入手先が分からないコピーは使わないこと。

## 5. 必要なもの・ライセンス

- Windowsパソコン
- Microsoft Edge（当面はEdge専用）

Windows用。無料・無保証・サポートなしで自由に使える。本ソフトは、ほとんどAIで作成した。

ソースから動かす場合はPython 3.12とPySide6が必要で、`py Vanney.py` で起動する。exeのビルドはWindows上で `py -m PyInstaller Vanney.spec` を実行する。

Qt / PySide6はLGPL。詳しくは `docs/licenses/LICENSE-NOTICE.txt` と `docs/licenses/LGPL-3.0.txt` をお読みください。
