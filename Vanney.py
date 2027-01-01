import ipaddress, json, os, re, sys, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from PySide6.QtCore import QByteArray, QEvent, QLocale, Qt, Signal, QObject, QTimer
from PySide6.QtGui import QColor, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QTableWidget, QHeaderView, QMessageBox, QGridLayout,
    QComboBox, QProgressBar, QInputDialog, QSizePolicy, QToolTip,
    QDialog, QListWidget, QDialogButtonBox
)

VERSION = '1.11.2'
# 設定ファイル等の置き場所。exe化（PyInstaller）時はexeの隣、
# 通常実行時はスクリプトの隣にする。
BASE = (os.path.dirname(os.path.abspath(sys.executable))
        if getattr(sys, 'frozen', False)
        else os.path.dirname(os.path.abspath(__file__)))
PORT = 8765
HISTORY_FILE = os.path.join(BASE, 'download-history.json')
SETTINGS_FILE = os.path.join(BASE, 'settings.json')
HISTORY_SECONDS = 24 * 60 * 60
SPEED_WINDOW_SECONDS = 30
AGENT_ID_RE = re.compile(r'^[A-Za-z0-9-]{8,80}$')

# ---------- 言語 ----------
# UI文言はここへ集約する。キーは内部名、値は言語ごとの表示文。
# 既存の日本語表示は変えない。{name}などは tr() の引数で埋める。
STRINGS = {
    'status_unprocessed': {'ja': '未処理', 'en': 'Unprocessed'},
    'status_processing': {'ja': '処理中', 'en': 'Processing'},
    'status_downloading': {'ja': 'DL中', 'en': 'Downloading'},
    'status_completed': {'ja': '完了', 'en': 'Completed'},
    'status_cancelled': {'ja': '中止', 'en': 'Cancelled'},
    'status_failed': {'ja': '失敗', 'en': 'Failed'},
    'state_idle': {'ja': '空き', 'en': 'Idle'},
    'state_processing': {'ja': '処理中', 'en': 'Processing'},
    'state_downloading': {'ja': 'DL中', 'en': 'Downloading'},
    'state_offline': {'ja': '未接続', 'en': 'Offline'},
    'subtitle': {'ja': 'Agentを入れたEdgeプロファイルだけを管理',
                 'en': 'Manages only Edge profiles with the Agent installed'},
    'registered_browsers': {'ja': '登録プロファイル', 'en': 'Registered profiles'},
    'col_browser_profile': {'ja': 'ブラウザ（プロファイル）', 'en': 'Browser (profile)'},
    'col_extensions': {'ja': '拡張機能', 'en': 'Extensions'},
    'col_ip': {'ja': 'IP', 'en': 'IP'},
    'global_ip_checking': {'ja': 'Global IP: 確認中…',
                           'en': 'Global IP: checking…'},
    'global_ip_failed': {'ja': 'Global IP: 確認失敗',
                         'en': 'Global IP: check failed'},
    'ip_fetch_failed': {'ja': '取得失敗', 'en': 'failed'},
    'url_placeholder': {'ja': 'URLを貼り付けてEnter、または「追加」',
                        'en': 'Paste a URL and press Enter, or click Add'},
    'add': {'ja': '追加', 'en': 'Add'},
    'clear_finished': {'ja': '完了などを消す', 'en': 'Clear finished'},
    'col_status': {'ja': '状態', 'en': 'Status'},
    'col_browser': {'ja': 'プロファイル', 'en': 'Profile'},
    'col_progress': {'ja': '進捗', 'en': 'Progress'},
    'col_speed_eta': {'ja': '速度・終了', 'en': 'Speed / ETA'},
    'col_actions': {'ja': '操作', 'en': 'Actions'},
    'guidance': {
        'ja': '未処理のURLごとにプロファイルを選んで「処理」を押してください。'
              'ページ操作は人手で進めます。保留は未処理へ戻し、'
              '中止はダウンロード自体を止めます。',
        'en': 'For each unprocessed URL, choose a profile and press Start. '
              'Page actions are done by hand. Hold returns the URL to '
              'unprocessed; Cancel stops the download itself.'},
    'no_browsers': {
        'ja': 'まだ登録されたブラウザがありません。Edgeのプロファイルへ'
              ' agent フォルダの Vanney Agent を入れてください。',
        'en': 'No browsers are registered yet. Install the Vanney Agent '
              'from the agent folder into an Edge profile.'},
    'front': {'ja': '前面', 'en': 'Front'},
    'front_tip': {'ja': 'このブラウザを前面に出す',
                  'en': 'Bring this browser to the front'},
    'ip_tip': {'ja': '出口IPと国を再確認する',
               'en': 'Re-check the exit IP and country'},
    'mapping': {'ja': '登録', 'en': 'Register'},
    'mapping_tip': {'ja': 'Edgeのプロファイルを選んで対応付ける',
                    'en': 'Choose the Edge profile this Agent belongs to'},
    'unregister': {'ja': '登録解除', 'en': 'Unregister'},
    'unregister_tip': {'ja': 'Vanneyへの登録を解除する',
                       'en': 'Unregister from Vanney'},
    'alert_red': {
        'ja': 'ダウンロードが止まりました／失敗しました。\n'
              '「保留」で未処理へ戻すと、別のブラウザでリトライできます。',
        'en': 'The download stopped or failed.\n'
              'Use Hold to return it to unprocessed and retry in '
              'another browser.'},
    'alert_yellow': {'ja': 'Globalアドレスです。',
                     'en': 'This is your global address.'},
    'alert_orange': {
        'ja': 'ダウンロード中に出口IPが変わりました。\n'
              '失敗した場合は、これが原因の可能性があります。',
        'en': 'The exit IP changed during the download.\n'
              'If it failed, this may be the cause.'},
    'alert_network': {
        'ja': '出口IPを確認できません。\n'
              'ネットワーク接続を確認してください。',
        'en': 'Could not check the exit IP.\n'
              'Check the network connection.'},
    'profile_name_tip': {'ja': 'Edgeのプロファイル名',
                         'en': 'Edge profile name'},
    'extensions_tip': {'ja': '有効な拡張機能: {names}',
                       'en': 'Enabled extensions: {names}'},
    'temp_name_tip': {
        'ja': '対応付け前は仮名です。Edgeプロファイル名ではありません。',
        'en': 'Temporary name until mapped. Not the Edge profile name.'},
    'temp': {'ja': '仮', 'en': 'Temp '},
    'ip_check_failed': {'ja': 'IP確認失敗', 'en': 'IP check failed'},
    'ip_failed_timeout': {'ja': 'IP確認失敗（時間切れ）',
                          'en': 'IP check failed (timeout)'},
    'ip_failed_connect': {'ja': 'IP確認失敗（接続失敗）',
                          'en': 'IP check failed (connection)'},
    'ip_failed_response': {'ja': 'IP確認失敗（応答エラー）',
                           'en': 'IP check failed (bad response)'},
    'drag_tip': {'ja': 'ドラッグして並び替え',
                 'en': 'Drag to reorder'},
    'external_download': {'ja': 'Vanney外', 'en': 'External'},
    'register_guide_front': {
        'ja': 'そのブラウザを前面に出しました。前に出たブラウザの'
              'プロファイル名を確認してください。\n'
              '確認した名前を、下の一覧から選んでください。',
        'en': 'That browser has been brought to the front. Check the '
              'profile name shown in the browser that came forward.\n'
              'Then choose that name from the list below.'},
    'register_guide_offline': {
        'ja': 'このブラウザは未接続のため、前面に出せません。\n'
              'Agentを入れたEdgeプロファイルの名前を、下の一覧から'
              '選んでください。',
        'en': 'This browser is offline, so it cannot be brought to '
              'the front.\nChoose the name of the Edge profile where '
              'you installed the Agent from the list below.'},
    'ip_unchecked': {'ja': 'IP未確認', 'en': 'IP not checked'},
    'msg_fronted': {'ja': '{name} を前面に出しました。',
                    'en': 'Brought {name} to the front.'},
    'msg_ip_checking': {'ja': '{name} の出口IPを確認しています。',
                        'en': 'Checking the exit IP of {name}.'},
    'profile_list_error': {
        'ja': 'Edgeのプロファイル一覧を読めませんでした。'
              'Edgeを一度起動してから、もう一度お試しください。',
        'en': 'Could not read the Edge profile list. '
              'Start Edge once, then try again.'},
    'choose_profile_q': {
        'ja': '{name} は、どのEdgeプロファイルですか？\n'
              '一覧は、このPCのEdgeに作られているプロファイル名です。',
        'en': 'Which Edge profile is {name}?\n'
              'The list shows the profiles created in Edge on this PC.'},
    'msg_registered_as': {'ja': '{name} として登録しました。',
                          'en': 'Registered as {name}.'},
    'unregister_confirm': {
        'ja': '{name} の登録を解除しますか？\n'
              '処理中・DL中のURLは未処理へ戻ります。'
              '再登録するには、Agentのポップアップから登録し直してください。',
        'en': 'Unregister {name}?\n'
              'URLs being processed or downloaded return to unprocessed. '
              'To register again, use the Agent popup.'},
    'msg_unregistered': {'ja': '{name} の登録を解除しました。',
                         'en': 'Unregistered {name}.'},
    'url_scheme_error': {
        'ja': 'http:// または https:// で始まるURLを入れてください。',
        'en': 'Enter a URL starting with http:// or https://.'},
    'enqueue_url_error': {
        'ja': 'http:// または https:// のURLが必要です。',
        'en': 'An http:// or https:// URL is required.'},
    'msg_urls_added': {'ja': 'URLを{n}件追加しました。',
                       'en': 'Added {n} URL(s).'},
    'process': {'ja': '処理', 'en': 'Start'},
    'hold': {'ja': '保留', 'en': 'Hold'},
    'cancel': {'ja': '中止', 'en': 'Cancel'},
    'delete': {'ja': '削除', 'en': 'Delete'},
    'cancel_confirm': {
        'ja': 'このURLの処理を中止しますか？\n{target}\n'
              'ダウンロード中の場合はダウンロード自体を止めます。'
              '再開はできません。',
        'en': 'Cancel this URL?\n{target}\n'
              'If downloading, the download itself will be stopped. '
              'It cannot be resumed.'},
    'delete_confirm': {
        'ja': 'このURLを一覧から削除しますか？\n{target}',
        'en': 'Delete this URL from the list?\n{target}'},
    'idle_available': {'ja': '空きあり', 'en': 'Idle available'},
    'idle_none': {'ja': '空きなし', 'en': 'No idle profile'},
    'unknown_size': {'ja': '不明', 'en': 'unknown'},
    'waiting_page': {'ja': 'ページ操作待ち', 'en': 'Waiting for page action'},
    'choose_idle_tip': {'ja': '空きのプロファイルを選んでください。',
                        'en': 'Choose an idle profile.'},
    'attention_tip': {
        'ja': '画面が変わりました。前面に出して確認してください。',
        'en': 'The page changed. Bring it to the front and check.'},
    'msg_choose_idle_browser': {'ja': '空きのブラウザを選んでください。',
                                'en': 'Choose an idle browser.'},
    'msg_opening_url': {
        'ja': '{name} でURLを開いています。ページ操作を進めてください。',
        'en': 'Opening the URL in {name}. Continue with the page actions.'},
    'msg_downloads_tab': {'ja': 'ダウンロードタブを表示しました。',
                          'en': 'Showed the downloads tab.'},
    'msg_url_tab': {'ja': 'URLのタブを表示しました。',
                    'en': 'Showed the URL tab.'},
    'msg_held': {
        'ja': 'URLを未処理へ戻しました。別のブラウザでリトライできます。',
        'en': 'Returned the URL to unprocessed. '
              'You can retry it in another browser.'},
    'msg_cancelled': {
        'ja': '中止しました。ダウンロード中だった場合は、'
              'ダウンロード自体を止めました。',
        'en': 'Cancelled. If it was downloading, '
              'the download itself was stopped.'},
    'msg_agent_registered': {'ja': '{name} が登録されました。',
                             'en': '{name} has been registered.'},
    'msg_enqueued': {
        'ja': '送信専用ブラウザからURLを受け取り、未処理へ追加しました。',
        'en': 'Received a URL from the sender browser '
              'and added it to unprocessed.'},
    'msg_ip_is_global': {'ja': '{name} の出口IPはGlobalアドレスです。',
                         'en': 'The exit IP of {name} is your global address.'},
    'msg_ip_changed': {'ja': '{name} の出口IPが変わりました。',
                       'en': 'The exit IP of {name} changed.'},
    'msg_ip_confirmed': {'ja': '{name} のIPを確認しました。',
                         'en': 'Checked the IP of {name}.'},
    'msg_ip_changed_during_download': {
        'ja': '{name} の出口IPがダウンロード中に変わりました。',
        'en': 'The exit IP of {name} changed during the download.'},
    'msg_tab_closed': {
        'ja': '{name} のURLタブは閉じられています。',
        'en': 'The URL tab in {name} is closed.'},
    'msg_opened_waiting': {'ja': '{name} でURLを開きました。操作待ちです。',
                           'en': 'Opened the URL in {name}. Waiting for action.'},
    'msg_open_failed': {'ja': 'URLを開けませんでした: {error}',
                        'en': 'Could not open the URL: {error}'},
    'unknown_error': {'ja': '不明なエラー', 'en': 'unknown error'},
    'msg_screen_changed': {
        'ja': '{name} の画面が変わりました。「前面」で確認してください。',
        'en': 'The page in {name} changed. '
              'Press Front to check it.'},
    'download_placeholder': {'ja': '(ダウンロード)', 'en': '(download)'},
    'port_error': {
        'ja': '通信ポート {port} を開けませんでした。\n'
              'Vanneyが既に起動していないか確認してください。\n{error}',
        'en': 'Could not open communication port {port}.\n'
              'Check whether Vanney is already running.\n{error}'},
    'per_second': {'ja': '/秒', 'en': '/s'},
    'finishing': {'ja': '仕上げ中', 'en': 'Finishing'},
    'remaining_calc': {'ja': '残り 計算中', 'en': 'ETA calculating'},
    'remaining': {'ja': '残り {t}', 'en': 'ETA {t}'},
    'finish_none': {'ja': '終了予定 -', 'en': 'Finish -'},
    'finish': {'ja': '終了予定 {t}', 'en': 'Finish {t}'},
}


def default_language():
    """初期言語。OSロケールが日本語なら日本語、それ以外は英語。"""
    override = os.environ.get('VANNEY_LANG', '').strip().lower()
    if override in ('ja', 'en'):
        return override
    try:
        name = QLocale.system().name()
    except Exception:
        name = ''
    if not name:
        name = os.environ.get('LANG', '')
    return 'ja' if name.lower().startswith('ja') else 'en'


LANG = default_language()


def tr(key, **kwargs):
    text = STRINGS.get(key, {}).get(LANG) or STRINGS.get(key, {}).get('en') or key
    return text.format(**kwargs) if kwargs else text


def status_label(status):
    key = 'status_' + str(status or '')
    return tr(key) if key in STRINGS else str(status or '')


def normalize_ip(value):
    try:
        return ipaddress.ip_address(str(value).strip()).compressed
    except Exception:
        return str(value or '').strip()


def fetch_global_ips():
    """Vanney本体から見たGlobalアドレスをIPv4・IPv6の両方照会する。"""
    endpoints = {
        4: ('https://api4.ipify.org?format=json',
            'https://v4.ident.me/.json',
            'https://api.ipify.org?format=json'),
        6: ('https://api6.ipify.org?format=json',
            'https://v6.ident.me/.json'),
    }
    found = []
    for version, urls in endpoints.items():
        for url in urls:
            try:
                request = urllib.request.Request(
                    url, headers={'User-Agent': 'Vanney'})
                with urllib.request.urlopen(request, timeout=8) as response:
                    data = json.load(response)
                ip = normalize_ip(data.get('ip') or data.get('address', ''))
                if ip and ipaddress.ip_address(ip).version == version:
                    found.append(ip)
                    break
            except Exception:
                continue
    return found


def edge_local_state_path():
    override = os.environ.get('VANNEY_EDGE_LOCAL_STATE')
    if override:
        return override
    local_app_data = os.environ.get('LOCALAPPDATA')
    if not local_app_data:
        return ''
    return os.path.join(
        local_app_data, 'Microsoft', 'Edge', 'User Data', 'Local State')


def read_edge_profiles():
    """Edgeのプロファイル一覧を読み、[{dir, name}, ...] を返す。"""
    path = edge_local_state_path()
    if not path:
        return []
    try:
        with open(path, encoding='utf-8') as f:
            state = json.load(f)
    except Exception:
        return []
    profile = state.get('profile') if isinstance(state, dict) else None
    if not isinstance(profile, dict):
        return []
    info_cache = profile.get('info_cache')
    if not isinstance(info_cache, dict):
        return []
    profiles = []
    for directory, info in info_cache.items():
        if not isinstance(directory, str) or not isinstance(info, dict):
            continue
        name = str(info.get('name') or '').strip()
        if name:
            profiles.append({'dir': directory, 'name': name})
    order = profile.get('profiles_order')
    if isinstance(order, list):
        rank = {directory: index for index, directory in enumerate(order)}
        profiles.sort(key=lambda item: (rank.get(item['dir'], len(rank)),
                                        item['name'], item['dir']))
    else:
        profiles.sort(key=lambda item: (item['name'], item['dir']))
    return profiles


def allow_foreground():
    """Vanneyをクリックした直後の前面化許可を、次に前面へ出る窓へ渡す。"""
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
    except Exception:
        pass


def bring_edge_window_to_front(tab_title):
    """タブ名が一致するEdge窓を、Vanney本体からWindowsへ頼んで前面化する。"""
    if sys.platform != 'win32' or not tab_title:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        candidates = []

        enum_proc = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def process_name(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            handle = kernel32.OpenProcess(0x1000, False, pid.value)
            if not handle:
                return ''
            try:
                size = wintypes.DWORD(1024)
                buffer = ctypes.create_unicode_buffer(size.value)
                if kernel32.QueryFullProcessImageNameW(
                        handle, 0, buffer, ctypes.byref(size)):
                    return os.path.basename(buffer.value).lower()
            finally:
                kernel32.CloseHandle(handle)
            return ''

        def callback(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value
            if title.startswith(tab_title) and process_name(hwnd) == 'msedge.exe':
                candidates.append(hwnd)
            return True

        user32.EnumWindows(enum_proc(callback), 0)
        if len(candidates) != 1:
            return False
        hwnd = candidates[0]
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        foreground = user32.GetForegroundWindow()
        current_thread = kernel32.GetCurrentThreadId()
        foreground_thread = user32.GetWindowThreadProcessId(foreground, None)
        attached = False
        if foreground_thread and foreground_thread != current_thread:
            attached = bool(user32.AttachThreadInput(
                current_thread, foreground_thread, True))
        try:
            user32.BringWindowToTop(hwnd)
            result = bool(user32.SetForegroundWindow(hwnd))
        finally:
            if attached:
                user32.AttachThreadInput(
                    current_thread, foreground_thread, False)
        return result
    except Exception:
        return False


class Signals(QObject):
    event = Signal(dict)


signals = Signals()


class Store:
    """登録済みAgent、URL仕事、Agentへのコマンドを共有する。"""

    def __init__(self):
        self.lock = threading.RLock()
        self.condition = threading.Condition(self.lock)
        self.agents = {}
        # 登録プロファイルの表示順（agent_idの並び）。画面の行順と
        # 割り当てプルダウンの順序はこれに合わせ、settingsへ保存する。
        self.agent_order = []
        self.jobs = []
        self.blocked_agent_ids = set()
        self.commands = {}
        self.window_count = {}
        self.last_window_seen = {}
        # 拡張機能リストは保存せず、Agentからの報告で保持する。
        self.agent_extensions = {}
        # 本体起動後に各Agentへ一度だけ再送を求めるための集合。
        self.extensions_requested = set()
        self.next_agent_number = 1
        self.language = default_language()
        self.column_widths = None
        self.dirty = False
        self.load_settings()
        self.extensions_requested = set(self.agents)

    def load_settings(self):
        try:
            with open(SETTINGS_FILE, encoding='utf-8') as f:
                settings = json.load(f)
        except Exception:
            settings = {}
        if not isinstance(settings, dict):
            settings = {}
        for agent in settings.get('agents') or []:
            if isinstance(agent, dict) and AGENT_ID_RE.match(str(agent.get('id', ''))):
                # v1.8.xまでは失敗でプロファイルを赤くしていた。
                # プロファイルの色はネットワーク状態だけを表すため、
                # 旧い赤は読み込み時に捨てる。
                if agent.get('ip_alert') == 'red':
                    agent['ip_alert'] = ''
                self.agents[agent['id']] = agent
        saved_order = settings.get('agent_order') or []
        self.agent_order = [agent_id for agent_id in saved_order
                            if agent_id in self.agents]
        for agent_id in self.agents:
            if agent_id not in self.agent_order:
                self.agent_order.append(agent_id)
        # Vanney外ダウンロードの行は表示専用で保存しない。
        self.jobs = [job for job in settings.get('jobs') or []
                     if isinstance(job, dict) and job.get('id') and job.get('url')
                     and not job.get('standalone')]
        self.blocked_agent_ids = {
            agent_id for agent_id in settings.get('blocked_agent_ids') or []
            if isinstance(agent_id, str) and AGENT_ID_RE.match(agent_id)
        }
        if settings.get('language') in ('ja', 'en'):
            self.language = settings['language']
            globals()['LANG'] = self.language
        widths = settings.get('column_widths')
        if (isinstance(widths, list) and len(widths) == 6 and
                all(isinstance(w, (int, float)) and w > 0 for w in widths)):
            self.column_widths = [int(w) for w in widths]
        try:
            self.next_agent_number = max(1, int(settings.get('next_agent_number', 1)))
        except Exception:
            self.next_agent_number = len(self.agents) + 1

    def save_settings(self):
        with self.lock:
            settings = {
                'version': 2,
                'agents': [self.agents[agent_id]
                           for agent_id in self.ordered_agent_ids()],
                'agent_order': self.ordered_agent_ids(),
                'jobs': [job for job in self.jobs
                         if not job.get('standalone')],
                'blocked_agent_ids': sorted(self.blocked_agent_ids),
                'next_agent_number': self.next_agent_number,
                'language': self.language,
            }
            if self.column_widths:
                settings['column_widths'] = list(self.column_widths)
            self.dirty = False
        try:
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
                f.write('\n')
        except Exception:
            pass

    def ordered_agent_ids(self):
        with self.lock:
            ids = [agent_id for agent_id in self.agent_order
                   if agent_id in self.agents]
            for agent_id in self.agents:
                if agent_id not in ids:
                    ids.append(agent_id)
            return ids

    def ordered_agents(self):
        with self.lock:
            return [self.agents[agent_id]
                    for agent_id in self.ordered_agent_ids()]

    def move_agent(self, agent_id, target_index):
        """表示順の中でagent_idをtarget_indexの位置へ移す。"""
        with self.lock:
            ids = self.ordered_agent_ids()
            if agent_id not in ids:
                return False
            ids.remove(agent_id)
            target_index = max(0, min(target_index, len(ids)))
            ids.insert(target_index, agent_id)
            if ids == self.agent_order:
                return False
            self.agent_order = ids
            self.dirty = True
            return True

    def move_job(self, job_id, target_pos):
        """未処理キューの中でjob_idをtarget_posの位置へ移す。

        target_posは未処理行だけを数えた挿入位置。処理中・DL中・
        完了などの行の相対順序は変えず、未処理行の並びだけを
        入れ替える。順序はjobsの並びとしてsettingsへ保存される。
        """
        with self.lock:
            job = next((j for j in self.jobs if j.get('id') == job_id),
                       None)
            if not job or job.get('status') != 'unprocessed':
                return False
            before = list(self.jobs)
            self.jobs.remove(job)
            unprocessed = [j for j in self.jobs
                           if j.get('status') == 'unprocessed']
            target_pos = max(0, min(target_pos, len(unprocessed)))
            if target_pos == 0 and unprocessed:
                self.jobs.insert(
                    self.jobs.index(unprocessed[0]), job)
            elif unprocessed:
                # 直前の未処理行のすぐ後へ入れる。間に処理中・
                # 完了などの行があっても、それらを飛び越えて
                # 遠くへ行かないようにする。
                self.jobs.insert(
                    self.jobs.index(unprocessed[target_pos - 1]) + 1, job)
            else:
                self.jobs = before
                return False
            if self.jobs == before:
                return False
            self.dirty = True
            return True

    def enqueue_url(self, url):
        """送信専用Agentから受け取ったURLを未処理キューへ入れる。

        戻り値は (追加したか, 既に処理対象として存在したか)。
        完了・中止・失敗した同じURLは、もう一度送れば追加する。
        """
        with self.lock:
            for job in self.jobs:
                if (job.get('url') == url and job.get('status') in
                        ('unprocessed', 'processing', 'downloading')):
                    return False, True
            self.jobs.append({
                'id': uuid.uuid4().hex,
                'url': url,
                'status': 'unprocessed',
                'agent_id': '',
                'preferred_agent_id': '',
                'download_key': '',
                'filename': '',
                'created_at': time.time(),
                'started_at': 0,
                'finished_at': 0,
                'standalone': False,
                'ip_alert': '',
                'source': 'sender',
            })
            self.dirty = True
            return True, False

    def register_agent(self, agent_id):
        """Agentを登録する。戻り値は (agent, 新規登録か)。"""
        with self.lock:
            if agent_id in self.blocked_agent_ids:
                return None, False
            agent = self.agents.get(agent_id)
            created = agent is None
            if created:
                agent = {
                    'id': agent_id,
                    'name': f'Vanney {self.next_agent_number}',
                    'profile_dir': '',
                    'profile_name': '',
                    'created_at': time.time(),
                    'last_seen': time.time(),
                    'ip': '',
                    'country': '',
                    'ip_error': '',
                    'ip_updated_at': 0,
                    'ip_alert': '',
                    'ip_alert_ip': '',
                    'ip_alert_at': 0,
                    'dl_start_ip': '',
                    'ip_changed_during_dl': False,
                }
                self.next_agent_number += 1
                self.agents[agent_id] = agent
                self.agent_order.append(agent_id)
                self.extensions_requested.add(agent_id)
                self.dirty = True
            agent['last_seen'] = time.time()
            return agent, created

    def take_extensions_request(self, agent_id):
        """再送要求があれば取り出してTrueを返す（一度だけ）。"""
        with self.lock:
            if agent_id in self.extensions_requested:
                self.extensions_requested.discard(agent_id)
                return True
            return False

    def touch_window(self, agent_id, count):
        with self.lock:
            self.window_count[agent_id] = count
            self.last_window_seen[agent_id] = time.time()
            if agent_id in self.agents:
                self.agents[agent_id]['last_seen'] = time.time()

    def is_connected(self, agent_id):
        # Agentはウィンドウを閉じた後も裏で生き続けることがあるため、
        # 接続ではなく「ウィンドウがあるか」で起動中を判定する。
        with self.lock:
            return (time.time() - self.last_window_seen.get(agent_id, 0) < 15
                    and self.window_count.get(agent_id, 0) > 0)

    def send_command(self, agent_id, command):
        with self.condition:
            self.commands.setdefault(agent_id, []).append(command)
            self.condition.notify_all()

    def wait_command(self, agent_id, timeout=25):
        deadline = time.time() + timeout
        with self.condition:
            while not self.commands.get(agent_id):
                if agent_id in self.blocked_agent_ids:
                    return {'type': 'disable'}
                remaining = deadline - time.time()
                if remaining <= 0:
                    return None
                self.condition.wait(min(remaining, 1))
            return self.commands[agent_id].pop(0)


store = Store()


def valid_agent_id(value):
    value = str(value or '')
    return value if AGENT_ID_RE.match(value) else ''


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # Agentがブラウザ終了・再読み込み等で接続を切っただけの
        # 場合は、トレースバックを出さず静かに捨てる。
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError,
                            BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        try:
            self.send_response(status)
            self.send_header('Content-Type',
                             'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionAbortedError, ConnectionResetError,
                BrokenPipeError):
            pass

    def do_GET(self):
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path != '/commands':
            self.send_json({'ok': False, 'error': 'not found'}, 404)
            return
        if query.get('browser', [''])[0] != 'edge':
            self.send_json({'ok': True, 'command': None})
            return
        agent_id = valid_agent_id(query.get('agent_id', [''])[0])
        if not agent_id:
            self.send_json({'ok': False, 'error': 'unknown agent'}, 400)
            return
        agent, created = store.register_agent(agent_id)
        if agent is None:
            self.send_json({'ok': True, 'command': {'type': 'disable'}})
            return
        if created:
            signals.event.emit({'type': 'registered', 'agent_id': agent_id})
        if store.take_extensions_request(agent_id):
            # 本体再起動後や新規登録時に、拡張機能リストの再送を求める。
            # 旧Agentは未知のコマンドを無視するだけなので壊れない。
            self.send_json({'ok': True,
                            'command': {'type': 'report_extensions'},
                            'agent_name': agent.get('name', '')})
            return
        command = store.wait_command(agent_id)
        self.send_json({'ok': True, 'command': command,
                        'agent_name': agent.get('name', '')})

    def do_POST(self):
        if self.path not in ('/events', '/report', '/enqueue'):
            self.send_json({'ok': False, 'error': 'not found'}, 404)
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
        except Exception:
            length = 0
        if length < 0 or length > 1048576:
            self.send_json({'ok': False, 'error': 'invalid request'}, 400)
            return
        try:
            raw = self.rfile.read(length)
        except (ConnectionAbortedError, ConnectionResetError,
                BrokenPipeError):
            return
        try:
            data = json.loads(raw or b'{}')
        except Exception:
            data = {}
        if not isinstance(data, dict):
            data = {}
        if data.get('browser') != 'edge':
            self.send_json({'ok': True, 'ignored': True})
            return
        if self.path == '/enqueue':
            # 送信専用Agentは登録ブラウザではない。URLだけを受け取る。
            url = str(data.get('url') or '').strip()
            parsed = urlparse(url)
            if (len(url) > 8192 or parsed.scheme not in ('http', 'https')
                    or not parsed.netloc):
                self.send_json(
                    {'ok': False, 'error': tr('enqueue_url_error')},
                    400)
                return
            added, duplicate = store.enqueue_url(url)
            if added:
                store.save_settings()
                signals.event.emit({'type': 'enqueued', 'url': url})
            self.send_json({'ok': True, 'added': added,
                            'duplicate': duplicate})
            return
        agent_id = valid_agent_id(data.get('agent_id'))
        if not agent_id:
            self.send_json({'ok': False, 'error': 'unknown agent'}, 400)
            return
        if data.get('type') == 'unregister':
            # Agentポップアップからの登録解除通知。未登録のIDを
            # ここで新規登録してしまわないよう、登録処理より前に扱う。
            with store.lock:
                known = agent_id in store.agents
            if known:
                signals.event.emit({'type': 'agent_unregistered',
                                    'agent_id': agent_id})
            self.send_json({'ok': True})
            return
        agent, created = store.register_agent(agent_id)
        if agent is None:
            self.send_json({'ok': False, 'blocked': True})
            return
        data['agent_id'] = agent_id
        if created:
            signals.event.emit({'type': 'registered', 'agent_id': agent_id})
        if data.get('type') == 'window':
            try:
                count = int(data.get('windows', 0))
            except Exception:
                count = 0
            store.touch_window(agent_id, count)
            signals.event.emit({'type': 'window', 'agent_id': agent_id,
                                'windows': count})
        else:
            signals.event.emit(data)
        self.send_json({'ok': True, 'agent_name': agent.get('name', '')})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, *args):
        pass


def format_bytes(value):
    try:
        value = float(value or 0)
    except Exception:
        value = 0
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if value < 1024 or unit == 'TB':
            return f'{value:.2f} {unit}' if unit != 'B' else f'{int(value)} B'
        value /= 1024


def format_speed(bytes_per_second):
    if not bytes_per_second:
        return '-'
    return format_bytes(bytes_per_second) + tr('per_second')


def download_remaining_seconds(item):
    if not item or item.get('state') != 'in_progress':
        return None
    total = item.get('total_bytes') or 0
    received = item.get('bytes_received') or 0
    speed = item.get('speed_bps') or 0
    if not total or not speed:
        return None
    return max(0, int((total - received) / speed))


def format_remaining(item):
    seconds = download_remaining_seconds(item)
    if seconds is None:
        if item and item.get('state') == 'in_progress':
            total = item.get('total_bytes') or 0
            received = item.get('bytes_received') or 0
            if total and received >= total:
                return tr('finishing')
            return tr('remaining_calc')
        return '-'
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return tr('remaining', t=f'{hours}:{minutes:02d}:{secs:02d}')
    return tr('remaining', t=f'{minutes:02d}:{secs:02d}')


def format_finish(item):
    seconds = download_remaining_seconds(item)
    if seconds is None:
        return tr('finish_none')
    finish = time.strftime('%H:%M:%S', time.localtime(time.time() + seconds))
    return tr('finish', t=finish)


def format_clock(timestamp):
    if not timestamp:
        return '-'
    moment = time.localtime(timestamp)
    today = time.localtime()
    if (moment.tm_year, moment.tm_yday) == (today.tm_year, today.tm_yday):
        return time.strftime('%H:%M:%S', moment)
    return time.strftime('%m/%d %H:%M:%S', moment)




THEME = """
QWidget { background:#0F172A; color:#F8FAFC; font-size:13px; }
QLabel { background:transparent; }
QLabel#title { font-size:22px; font-weight:bold; color:#F8FAFC; }
QLabel#subtitle { color:#94A3B8; }
QLabel#section { font-size:15px; font-weight:bold; color:#E2E8F0; }
QFrame#panel { background:#162033; border:1px solid #334155; border-radius:8px; }
QFrame#browserRow { background:#1E293B; border:1px solid #334155; border-radius:0; }
QLabel#statePill { background:#334155; border-radius:8px; padding:2px 8px; color:#E2E8F0; }
QLineEdit, QComboBox { background:#0B1220; border:1px solid #475569; border-radius:5px; padding:6px; color:#F8FAFC; }
QComboBox QAbstractItemView { background:#1E293B; color:#F8FAFC; selection-background-color:#2563EB; selection-color:#FFFFFF; }
QPushButton { background:#334155; border:1px solid #475569; border-radius:5px; padding:5px 10px; color:#F8FAFC; }
QPushButton:hover { background:#3D4E68; }
QPushButton:disabled { background:#1E293B; color:#64748B; border-color:#334155; }
QPushButton#front { background:#2563EB; border-color:#3B82F6; }
QPushButton#front:hover { background:#1D4ED8; }
QPushButton#ip { background:#0F766E; border-color:#14B8A6; }
QPushButton#ip:hover { background:#115E59; }
QPushButton#mapping { background:#92400E; border-color:#D97706; }
QPushButton#unregister { background:#3B1D24; border-color:#7F1D2D; color:#FDA4AF; }
QPushButton#add { background:#15803D; border-color:#22C55E; font-weight:bold; }
QPushButton#add:hover { background:#166534; }
QPushButton#process { background:#0F766E; border-color:#14B8A6; }
QPushButton#hold { background:#92400E; border-color:#D97706; }
QPushButton#cancel { background:#7F1D2D; border-color:#E11D48; }
QPushButton#delete { background:#334155; }
QPushButton#process, QPushButton#hold, QPushButton#cancel, QPushButton#delete { padding:5px 4px; }
QPushButton#lang { padding:3px 10px; color:#94A3B8; }
QPushButton#lang:checked { background:#2563EB; border-color:#3B82F6; color:#F8FAFC; font-weight:bold; }
QTableWidget { background:#111C2E; alternate-background-color:#162033; border:1px solid #334155; }
QHeaderView::section { background:#1E293B; color:#CBD5E1; border:0; border-bottom:1px solid #334155; padding:6px; font-weight:bold; }
QProgressBar { background:#0B1220; border:1px solid #334155; border-radius:4px; }
QProgressBar::chunk { background:#14B8A6; border-radius:3px; }
QToolTip { background:#FACC15; color:#111827; border:1px solid #A16207; padding:5px; }
QMessageBox, QInputDialog { background:#1E293B; }
"""


class TooltipFilter(QObject):
    """標準ツールチップの代わりに、黄色地・黒文字の自前ラベルを出す。

    Windows実機では標準ツールチップの文字色指定が効かず、
    黄色地に白文字になって読めなかったため。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.label = QLabel(None, Qt.WindowType.ToolTip
                            | Qt.WindowType.FramelessWindowHint)
        self.label.setStyleSheet(
            'background:#FACC15;color:#111827;'
            'border:1px solid #A16207;padding:6px;font-size:13px;')
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.label.hide)

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.ToolTip:
            text = watched.toolTip() if hasattr(watched, 'toolTip') else ''
            if text:
                self.label.setText(text)
                self.label.adjustSize()
                pos = event.globalPos()
                self.label.move(pos.x() + 14, pos.y() + 18)
                self.label.show()
                self.timer.start(8000)
                return True
            return False
        if kind in (QEvent.Type.Leave, QEvent.Type.MouseButtonPress,
                    QEvent.Type.Wheel, QEvent.Type.KeyPress,
                    QEvent.Type.WindowDeactivate):
            self.label.hide()
            self.timer.stop()
        return False


class IdleComboBox(QComboBox):
    """開いた瞬間に、その時点で空きのプロファイルだけへ並べ直す選択肢。

    閉じた状態の「空きあり／空きなし」はプレースホルダ表示とし、
    選択肢には含めない。開いたときは選択中のプロファイルを
    反転表示する。
    """

    def __init__(self, rebuild):
        super().__init__()
        self._rebuild = rebuild

    def showPopup(self):
        self._rebuild(self)
        super().showPopup()
        index = self.currentIndex()
        if index >= 0:
            view = self.view()
            model_index = self.model().index(index, 0)
            view.setCurrentIndex(model_index)
            view.selectionModel().select(
                model_index,
                view.selectionModel().SelectionFlag.ClearAndSelect)


class DragHandle(QLabel):
    """プロファイル行の掴み場所（ポッチ・プロファイル名）。

    ボタン操作と競合しないよう、ドラッグ開始はここだけに限る。
    """

    def __init__(self, agent_id, window, text=''):
        super().__init__(text)
        self._agent_id = agent_id
        self._window = window
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip(tr('drag_tip'))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._window.drag_press(self._agent_id, event.globalPosition())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        self._window.drag_move(event.globalPosition())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._window.drag_release(event.globalPosition())
        super().mouseReleaseEvent(event)


class JobDragHandle(QLabel):
    """未処理URL行の掴み場所（URL・ファイル名の表示）。

    ボタンや割り当て選択と競合しないよう、ドラッグ開始は
    ここだけに限る。
    """

    def __init__(self, job_id, window, text=''):
        super().__init__(text)
        self._job_id = job_id
        self._window = window
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip(tr('drag_tip'))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._window.job_drag_press(self._job_id, event.globalPosition())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        self._window.job_drag_move(event.globalPosition())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._window.job_drag_release(event.globalPosition())
        super().mouseReleaseEvent(event)


def ip_failure_label(error):
    """IP確認失敗の種類を短く返す。詳しい理由はツールチップ側。"""
    text = str(error or '').lower()
    if 'timeout' in text or 'timed out' in text or 'abort' in text:
        return tr('ip_failed_timeout')
    if 'returned an error' in text or 'がエラー' in text or \
            'no ip' in text or 'ipがありません' in text:
        return tr('ip_failed_response')
    return tr('ip_failed_connect')


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'Vanney v{VERSION}')
        self.resize(1240, 820)
        for icon_name in ('Vanney.ico', 'assets/Vanney.ico'):
            icon_path = os.path.join(
                getattr(sys, '_MEIPASS', BASE), icon_name)
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
                break
        self.setStyleSheet(THEME)
        self.started_at = time.time()
        self.downloads = {}
        self.speed_samples = {}
        self.browser_widgets = {}
        self.row_widgets = {}
        self.browser_signature = None
        self.job_signature = None
        self.profile_prompt_queue = []
        self._drag = None
        self._job_drag = None
        self.profile_prompt_active = False
        self.tick_count = 0
        self.global_ips = set()
        self.load_history()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(7)

        head_row = QHBoxLayout()
        head = QLabel('Vanney')
        head.setObjectName('title')
        head_row.addWidget(head)
        self.global_ip_state = 'checking'
        self.global_ip_label = QLabel(tr('global_ip_checking'))
        self.global_ip_label.setStyleSheet('font-size:13px;color:#CBD5E1;')
        head_row.addWidget(self.global_ip_label)
        head_row.addStretch()
        self.subtitle_label = QLabel(tr('subtitle'))
        self.subtitle_label.setObjectName('subtitle')
        head_row.addWidget(self.subtitle_label)
        self.lang_buttons = {}
        for lang, label in (('ja', 'JA'), ('en', 'EN')):
            button = QPushButton(label)
            button.setObjectName('lang')
            button.setCheckable(True)
            button.setChecked(LANG == lang)
            button.setToolTip('日本語' if lang == 'ja' else 'English')
            button.clicked.connect(
                lambda _=False, code=lang: self.set_language(code))
            self.lang_buttons[lang] = button
            head_row.addWidget(button)
        layout.addLayout(head_row)

        self.browser_heading = QLabel(tr('registered_browsers'))
        self.browser_heading.setObjectName('section')
        layout.addWidget(self.browser_heading)
        self.browser_frame = QFrame()
        self.browser_frame.setObjectName('panel')
        self.browser_layout = QVBoxLayout(self.browser_frame)
        self.browser_layout.setContentsMargins(8, 6, 8, 6)
        # 行同士の上下の線を共有し、二重にしないため間隔は0。
        self.browser_layout.setSpacing(0)
        layout.addWidget(self.browser_frame)

        input_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(tr('url_placeholder'))
        self.url_input.setFixedHeight(40)
        self.url_input.setStyleSheet('font-size:14px;padding:8px 10px;')
        self.url_input.returnPressed.connect(self.add_urls)
        self.add_button = QPushButton(tr('add'))
        self.add_button.setObjectName('add')
        self.add_button.setFixedSize(118, 40)
        self.add_button.clicked.connect(self.add_urls)
        self.clear_button = QPushButton(tr('clear_finished'))
        self.clear_button.setFixedHeight(40)
        self.clear_button.clicked.connect(self.clear_finished_jobs)
        input_row.addWidget(self.url_input, 1)
        input_row.addWidget(self.add_button)
        input_row.addWidget(self.clear_button)
        layout.addLayout(input_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(self.table_headers())
        header = self.table.horizontalHeader()
        self._applying_widths = False
        self._table_viewport_width = None
        # 可変幅はURLと進捗のみ。他は固定幅とし、ボタン欄は
        # ボタンが一番多い状態の幅を常時予約する。
        for column in range(6):
            header.setSectionResizeMode(
                column,
                QHeaderView.Interactive if column in (0, 3)
                else QHeaderView.Fixed)
        self.apply_column_widths(self.initial_column_widths())
        self.update_minimum_width()
        header.sectionResized.connect(self.on_section_resized)
        header.sectionDoubleClicked.connect(self.reset_column_widths)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        # 縦線は出さない。行の区切りは各セルの上下の線だけで示す。
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)

        self.message = QLabel(tr('guidance'))
        self.message.setWordWrap(True)
        layout.addWidget(self.message)

        signals.event.connect(self.on_event)
        self.refresh_global_ip()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.refresh_profile_names()
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)
        unmapped = [agent['id'] for agent in store.ordered_agents()
                    if not agent.get('profile_dir')]
        if unmapped:
            self.profile_prompt_queue.extend(unmapped)
            QTimer.singleShot(300, self.prompt_next_profile)

    # ---------- 言語 ----------

    @staticmethod
    def table_headers():
        return ['URL', tr('col_status'), tr('col_browser'),
                tr('col_progress'), tr('col_speed_eta'), tr('col_actions')]

    @staticmethod
    def table_widths():
        if LANG == 'en':
            return ((1, 104), (2, 164), (3, 235), (4, 205), (5, 262))
        return ((1, 78), (2, 150), (3, 235), (4, 185), (5, 205))

    @staticmethod
    def column_min_widths():
        # 操作欄はボタン3個（前面・保留・中止 / Front・Hold・Cancel）が
        # 収まる幅を下限にする。英語の方が文言が長い分広い。
        if LANG == 'en':
            return (140, 104, 100, 140, 120, 200)
        return (140, 64, 100, 140, 120, 170)

    def update_minimum_width(self):
        # 表全体が窓に入る下限。固定欄＋可変欄の下限＋余白と
        # 縦スクロールバーの分を確保する。
        mins = self.column_min_widths()
        fixed = sum(self.fixed_column_widths().values())
        self.setMinimumWidth(fixed + mins[0] + mins[3] + 40)

    def table_viewport_width(self):
        viewport = self.table.viewport().width()
        if viewport < 400:  # 起動直後はまだ実寸でない
            viewport = self.width() - 22
        return max(viewport, 0)

    def fixed_column_widths(self):
        # 可変欄（URL・進捗）以外の固定幅。操作欄はボタンが
        # 一番多い状態の幅を常時予約する。
        widths = {column: width for column, width in self.table_widths()
                  if column != 3}
        return widths

    def fit_column_widths(self, widths, viewport=None):
        """表全体が窓（ビューポート）の幅にちょうど入るよう整える。

        固定欄は言語ごとの既定幅にそろえ、余り・不足は可変欄
        （URL・進捗）で吸収する。広げる場合はURL欄へ足し、
        狭める場合はURL欄から先に削って進捗欄を守る。保存幅が
        窓より広くても、はみ出したままにはしない。
        """
        if viewport is None:
            viewport = self.table_viewport_width()
        widths = list(widths)
        for column, width in self.fixed_column_widths().items():
            widths[column] = width
        mins = self.column_min_widths()
        for column in (0, 3):
            widths[column] = max(int(widths[column]), mins[column])
        available = viewport - sum(widths[c] for c in (1, 2, 4, 5))
        if available <= mins[0] + mins[3]:
            # 窓が極端に狭い場合は可変欄を下限にそろえる。
            # 窓の最小幅で通常はここへ来ない。
            widths[0], widths[3] = mins[0], mins[3]
            return widths
        total = widths[0] + widths[3]
        if total < available:
            widths[0] += available - total
        elif total > available:
            excess = total - available
            shrink_url = min(excess, widths[0] - mins[0])
            widths[0] -= shrink_url
            excess -= shrink_url
            if excess:
                widths[3] = max(mins[3], widths[3] - excess)
        return widths

    def default_column_widths(self):
        widths = [0] * 6
        for column, width in self.table_widths():
            widths[column] = width
        widths[0] = self.column_min_widths()[0]
        return self.fit_column_widths(widths)

    def initial_column_widths(self):
        widths = self.default_column_widths()
        if store.column_widths:
            # 保存値からは可変欄（URL・進捗）だけを引き継ぐ。
            # 固定欄は言語ごとの既定幅にそろえる（v1.6.2の全欄
            # ドラッグで変えた固定欄の幅は引き継がない）。
            # 保存幅が今の窓より広ければ、表示は窓に収める。
            mins = self.column_min_widths()
            for column in (0, 3):
                widths[column] = max(store.column_widths[column],
                                     mins[column])
            widths = self.fit_column_widths(widths)
        return widths

    def apply_column_widths(self, widths):
        self._applying_widths = True
        try:
            for column, width in enumerate(widths):
                self.table.setColumnWidth(column, int(width))
        finally:
            self._applying_widths = False

    def current_column_widths(self):
        return [self.table.columnWidth(c) for c in range(6)]

    def on_section_resized(self, column, old_width, new_width):
        if self._applying_widths:
            return
        if column not in (0, 3):
            # 固定欄はドラッグで変えられない（原則の二重防御）。
            widths = self.current_column_widths()
            widths[column] = old_width
            self.apply_column_widths(
                self.fit_column_widths(widths))
            return
        # URLと進捗で増減を吸収し合い、表全体を窓の幅に保つ。
        # 相手が下限に達したら、ドラッグした欄もそこで止まる。
        viewport = self.table_viewport_width()
        widths = self.current_column_widths()
        for fixed_column, width in self.fixed_column_widths().items():
            widths[fixed_column] = width
        mins = self.column_min_widths()
        other = 3 if column == 0 else 0
        available = viewport - sum(widths[c] for c in (1, 2, 4, 5))
        widths[column] = max(mins[column],
                             min(new_width, available - mins[other]))
        widths[other] = available - widths[column]
        if widths[other] < mins[other]:
            widths[other] = mins[other]
            widths[column] = max(mins[column],
                                 available - widths[other])
        self.apply_column_widths(widths)
        store.column_widths = self.current_column_widths()
        store.dirty = True
        store.save_settings()

    def reset_column_widths(self, _column=None):
        store.column_widths = None
        store.dirty = True
        store.save_settings()
        self.apply_column_widths(self.default_column_widths())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, 'table') or not hasattr(self, '_table_viewport_width'):
            return
        # 表の実寸はレイアウト確定後でないと読めないので、少し遅らせる
        if not getattr(self, '_width_sync_pending', False):
            self._width_sync_pending = True
            QTimer.singleShot(0, self.sync_table_width)

    def sync_table_width(self):
        """窓の幅に合わせて列幅を収める（自動調整）。

        窓を広げればURL欄が広がり、狭めればURL欄から縮む。
        保存値は書き換えないので、次に広い窓で開けば保存幅が
        そのまま使われる。
        """
        self._width_sync_pending = False
        viewport = self.table.viewport().width()
        if viewport <= 0:
            return
        self._table_viewport_width = viewport
        widths = self.fit_column_widths(
            self.current_column_widths(), viewport)
        if widths != self.current_column_widths():
            self.apply_column_widths(widths)

    def render_global_ip(self):
        if self.global_ip_state == 'checking':
            self.global_ip_label.setText(tr('global_ip_checking'))
        elif self.global_ip_state == 'failed':
            self.global_ip_label.setText(tr('global_ip_failed'))
        else:
            ips = self.global_ip_state
            v4 = next((ip for ip in ips if ':' not in ip),
                      tr('ip_fetch_failed'))
            v6 = next((ip for ip in ips if ':' in ip),
                      tr('ip_fetch_failed'))
            self.global_ip_label.setText(f'Global IP: {v4} / {v6}')
            self.global_ip_label.setToolTip(' / '.join(ips))

    def set_language(self, lang):
        if lang not in ('ja', 'en'):
            return
        globals()['LANG'] = lang
        store.language = lang
        store.dirty = True
        store.save_settings()
        for code, button in self.lang_buttons.items():
            button.setChecked(code == lang)
        self.subtitle_label.setText(tr('subtitle'))
        self.browser_heading.setText(tr('registered_browsers'))
        self.url_input.setPlaceholderText(tr('url_placeholder'))
        self.add_button.setText(tr('add'))
        self.clear_button.setText(tr('clear_finished'))
        self.table.setHorizontalHeaderLabels(self.table_headers())
        # 固定欄は新しい言語の既定幅にそろえ、可変欄（URL・進捗）
        # の幅は保ちながら、表全体を窓の幅に収める。
        self.update_minimum_width()
        widths = self.fit_column_widths(self.current_column_widths())
        self.apply_column_widths(widths)
        if store.column_widths:
            store.column_widths = widths
            store.save_settings()
        self.render_global_ip()
        self.message.setText(tr('guidance'))
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)

    # ---------- 基本データ ----------

    def load_history(self):
        try:
            with open(HISTORY_FILE, encoding='utf-8') as f:
                items = json.load(f)
        except Exception:
            items = []
        cutoff = time.time() - HISTORY_SECONDS
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            if not item.get('agent_id') or not item.get('key'):
                continue
            if item.get('started_at', 0) < cutoff:
                continue
            if item.get('state') == 'in_progress':
                item['state'] = 'unknown'
                item['speed_bps'] = 0
            if item.get('state') == 'complete' and not item.get('completed_at'):
                item['completed_at'] = item.get('updated_at')
            self.downloads[item['key']] = item

    def save_history(self):
        cutoff = time.time() - HISTORY_SECONDS
        items = [item for item in self.downloads.values()
                 if item.get('started_at', 0) >= cutoff]
        items.sort(key=lambda item: item.get('started_at', 0), reverse=True)
        try:
            with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
                f.write('\n')
        except Exception:
            pass

    def agent_name(self, agent_id):
        with store.lock:
            agent = store.agents.get(agent_id) or {}
            return self.agent_display_name(agent)

    @staticmethod
    def agent_display_name(agent):
        if agent.get('profile_dir') and agent.get('profile_name'):
            return agent['profile_name']
        name = agent.get('name') or ''
        match = re.search(r'(\d+)\s*$', name)
        return f"{tr('temp')}{match.group(1)}" if match else (name or tr('temp').strip())

    def jobs_for_agent(self, agent_id, statuses=None):
        return [job for job in store.jobs
                if job.get('agent_id') == agent_id
                and (statuses is None or job.get('status') in statuses)]

    def agent_state(self, agent_id):
        if not store.is_connected(agent_id):
            return 'offline'
        if self.jobs_for_agent(agent_id, {'downloading'}):
            return 'downloading'
        if self.jobs_for_agent(agent_id, {'processing'}):
            return 'processing'
        return 'idle'

    def agent_is_idle(self, agent_id):
        return self.agent_state(agent_id) == 'idle'

    def find_job(self, job_id):
        for job in store.jobs:
            if job.get('id') == job_id:
                return job
        return None

    # ---------- ブラウザ表示 ----------

    def refresh_global_ip(self):
        def worker():
            ips = fetch_global_ips()
            signals.event.emit({'type': 'global_ip', 'ips': ips})
        threading.Thread(target=worker, daemon=True).start()

    def is_global_ip(self, ip):
        return bool(ip) and normalize_ip(ip) in self.global_ips

    def agent_alert(self, agent):
        # プロファイルのポッチはネットワーク状態だけを表す。
        # ダウンロードの失敗では色を変えない（それはURL行の赤）。
        # 優先順位: 赤（IP確認不可）> 黄（Global一致）
        #           > オレンジ（DL中にIP変化）
        if not store.is_connected(agent['id']):
            return ''
        if agent.get('ip_error'):
            return 'red'
        if self.is_global_ip(agent.get('ip')):
            return 'yellow'
        if agent.get('ip_changed_during_dl'):
            return 'orange'
        if agent.get('ip_recheck_pending'):
            return 'grey'
        return ''

    def refresh_browsers(self, force=False):
        agents = store.ordered_agents()
        signature = tuple(agent['id'] for agent in agents)
        if force or signature != self.browser_signature:
            self.browser_signature = signature
            while self.browser_layout.count():
                item = self.browser_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
            self.browser_widgets = {}
            if agents:
                self.browser_layout.addWidget(self.make_browser_header())
            if not agents:
                label = QLabel(tr('no_browsers'))
                label.setWordWrap(True)
                self.browser_layout.addWidget(label)
            for index, agent in enumerate(agents):
                widget = self.make_browser_widget(agent['id'], index)
                self.browser_widgets[agent['id']] = widget
                self.browser_layout.addWidget(widget['frame'])
        for agent in agents:
            self.update_browser_widget(agent)

    def make_browser_header(self):
        frame = QFrame()
        row = QHBoxLayout(frame)
        row.setContentsMargins(8, 0, 6, 0)
        row.setSpacing(8)
        widths = (18, 150, 84, 104 if LANG == 'en' else 58)
        labels = ('', tr('col_browser_profile'), tr('col_extensions'),
                  tr('col_status'))
        for text, width in zip(labels, widths):
            label = QLabel(text)
            label.setFixedWidth(width)
            label.setStyleSheet('color:#94A3B8;font-size:11px;')
            row.addWidget(label)
        ip_label = QLabel(tr('col_ip'))
        ip_label.setStyleSheet('color:#94A3B8;font-size:11px;')
        ip_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row.addWidget(ip_label)
        # ボタン欄の見出しは出さない。幅だけ確保して列をそろえる。
        spacer = QWidget()
        spacer.setFixedWidth(58 + 44 + 84 + 16 if LANG == 'en'
                             else 54 + 54 + 84 + 16)
        row.addWidget(spacer)
        return frame

    def make_browser_widget(self, agent_id, index=0):
        frame = QFrame()
        frame.setObjectName('browserRow')
        # 行は長方形の枠のみで囲む。上下の線は隣の行と共有し、
        # 二重にしない（2行目以降は上の線を引かない）。
        base_style = (
            'QFrame#browserRow { background:#1E293B;'
            ' border:1px solid #334155; border-radius:0;'
            + ('' if index == 0 else ' border-top:0;') + ' }')
        frame.setStyleSheet(base_style)
        row = QHBoxLayout(frame)
        row.setContentsMargins(8, 3, 6, 3)
        row.setSpacing(8)
        dot = DragHandle(agent_id, self, '●')
        dot.setFixedWidth(18)
        dot.setAlignment(Qt.AlignCenter)
        name = DragHandle(agent_id, self)
        name.setStyleSheet('font-weight:bold;')
        # 名前の長さで後ろの表示の頭がずれないよう固定幅にする。
        name.setFixedWidth(150)
        ext_box = QWidget()
        # アイコン3個＋「+N」が収まる幅を常時確保し、アイコンが
        # 無い行・旧Agentの行でも後ろの表示の頭をそろえる。
        ext_box.setFixedWidth(84)
        ext_layout = QHBoxLayout(ext_box)
        ext_layout.setContentsMargins(0, 0, 0, 0)
        ext_layout.setSpacing(3)
        ext_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        state = QLabel()
        state.setObjectName('statePill')
        state.setAlignment(Qt.AlignCenter)
        state.setFixedWidth(104 if LANG == 'en' else 58)
        address = QLabel()
        address.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        front = QPushButton(tr('front'))
        front.setObjectName('front')
        front.setToolTip(tr('front_tip'))
        front.clicked.connect(lambda _=False, aid=agent_id: self.focus_agent(aid))
        ip_button = QPushButton('IP')
        ip_button.setObjectName('ip')
        ip_button.setToolTip(tr('ip_tip'))
        ip_button.clicked.connect(lambda _=False, aid=agent_id: self.refresh_ip(aid))
        mapping = QPushButton(tr('mapping'))
        mapping.setObjectName('mapping')
        mapping.setToolTip(tr('mapping_tip'))
        mapping.clicked.connect(
            lambda _=False, aid=agent_id: self.choose_profile(aid))
        unregister = QPushButton(tr('unregister'))
        unregister.setObjectName('unregister')
        unregister.setToolTip(tr('unregister_tip'))
        unregister.clicked.connect(
            lambda _=False, aid=agent_id: self.unregister_agent(aid))
        if LANG == 'en':
            front.setFixedWidth(58)
            ip_button.setFixedWidth(44)
            mapping.setFixedWidth(84)
            unregister.setFixedWidth(84)
        else:
            for button in (front, ip_button):
                button.setFixedWidth(54)
            mapping.setFixedWidth(84)
            unregister.setFixedWidth(84)
        # 「登録」と「登録解除」は同じ枠で切り替える。
        reg_box = QWidget()
        reg_box.setFixedWidth(84)
        reg_layout = QHBoxLayout(reg_box)
        reg_layout.setContentsMargins(0, 0, 0, 0)
        reg_layout.setSpacing(0)
        reg_layout.addWidget(mapping)
        reg_layout.addWidget(unregister)
        for widget in (dot, name, ext_box, state, address, front, ip_button, reg_box):
            row.addWidget(widget)
        return {'frame': frame, 'dot': dot, 'name': name, 'state': state,
                'address': address, 'front': front, 'ip': ip_button,
                'mapping': mapping, 'unregister': unregister, 'ext_box': ext_box,
                'ext_layout': ext_layout, 'ext_signature': None,
                'base_style': base_style}

    # ---------- プロファイル行のドラッグ並び替え ----------

    def drag_press(self, agent_id, global_pos):
        self._drag = {'agent_id': agent_id, 'start_y': global_pos.y(),
                      'active': False, 'target': None}

    def _drag_target_index(self, global_pos):
        ids = store.ordered_agent_ids()
        local_y = self.browser_frame.mapFromGlobal(
            global_pos.toPoint()).y()
        target = len(ids) - 1
        for index, agent_id in enumerate(ids):
            widgets = self.browser_widgets.get(agent_id)
            if not widgets:
                continue
            frame = widgets['frame']
            if local_y < frame.y() + frame.height() / 2:
                target = index
                break
        return target

    def _highlight_drag(self):
        drag = self._drag or {}
        for agent_id, widgets in self.browser_widgets.items():
            if drag.get('active') and agent_id == drag.get('agent_id'):
                widgets['frame'].setStyleSheet(
                    'QFrame#browserRow { background:#1E3A5F;'
                    ' border:2px solid #3B82F6; border-radius:0; }')
            elif drag.get('active') and drag.get('target') is not None and \
                    store.ordered_agent_ids().index(agent_id) == drag['target']:
                widgets['frame'].setStyleSheet(
                    'QFrame#browserRow { background:#1E293B;'
                    ' border:2px solid #FACC15; border-radius:0; }')
            else:
                widgets['frame'].setStyleSheet(widgets['base_style'])

    def drag_move(self, global_pos):
        if not self._drag:
            return
        if not self._drag['active']:
            if abs(global_pos.y() - self._drag['start_y']) < 6:
                return
            self._drag['active'] = True
        self._drag['target'] = self._drag_target_index(global_pos)
        self._highlight_drag()

    def drag_release(self, global_pos):
        drag, self._drag = self._drag, None
        if not drag or not drag.get('active'):
            return
        target = self._drag_target_index(global_pos)
        for widgets in self.browser_widgets.values():
            widgets['frame'].setStyleSheet(widgets['base_style'])
        if store.move_agent(drag['agent_id'], target):
            store.save_settings()
            self.refresh_browsers(force=True)
            self.refresh_jobs(force=True)

    # ---------- 未処理キューのドラッグ並び替え ----------

    def job_drag_press(self, job_id, global_pos):
        self._job_drag = {'job_id': job_id, 'start_y': global_pos.y(),
                          'active': False, 'target': None}

    def _job_drag_target_pos(self, global_pos):
        """未処理行だけを数えた挿入位置を返す。"""
        viewport = self.table.viewport()
        local_y = viewport.mapFromGlobal(global_pos.toPoint()).y()
        pos = 0
        for row, job in enumerate(store.jobs):
            if job.get('status') != 'unprocessed':
                continue
            # rowViewportPositionはスクロール込みの表示位置。
            center = self.table.rowViewportPosition(row) \
                + self.table.rowHeight(row) / 2
            if local_y >= center:
                pos += 1
        return pos

    def _highlight_job_drag(self):
        drag = self._job_drag or {}
        unprocessed = [job for job in store.jobs
                       if job.get('status') == 'unprocessed']
        target_id = None
        if drag.get('active') and drag.get('target') is not None \
                and unprocessed:
            index = min(drag['target'], len(unprocessed) - 1)
            target_id = unprocessed[index]['id']
        for job in store.jobs:
            widgets = self.row_widgets.get(job.get('id'))
            if not widgets or 'cells' not in widgets:
                continue
            row = widgets.get('row', 0)
            if drag.get('active') and job.get('id') == drag.get('job_id'):
                style = [self.job_cell_style(row, column, '#3B82F6', 2)
                         for column in range(6)]
            elif drag.get('active') and job.get('id') == target_id:
                style = [self.job_cell_style(row, column, '#FACC15', 2)
                         for column in range(6)]
            else:
                style = [self.job_cell_style(row, column)
                         for column in range(6)]
            for cell, cell_style in zip(widgets['cells'], style):
                cell.setStyleSheet(cell_style)

    def job_drag_move(self, global_pos):
        if not self._job_drag:
            return
        if not self._job_drag['active']:
            if abs(global_pos.y() - self._job_drag['start_y']) < 6:
                return
            self._job_drag['active'] = True
        self._job_drag['target'] = self._job_drag_target_pos(global_pos)
        self._highlight_job_drag()

    def job_drag_release(self, global_pos):
        drag, self._job_drag = self._job_drag, None
        if not drag or not drag.get('active'):
            return
        target = self._job_drag_target_pos(global_pos)
        # 掴んだ行自身を数えた挿入位置から、取り除いた後の
        # 位置へ直す。
        unprocessed = [job for job in store.jobs
                       if job.get('status') == 'unprocessed']
        own_index = next(
            (i for i, job in enumerate(unprocessed)
             if job.get('id') == drag['job_id']), None)
        if own_index is not None and target > own_index:
            target -= 1
        self._highlight_job_drag()
        if store.move_job(drag['job_id'], target):
            store.save_settings()
            self.refresh_jobs(force=True)

    def ip_alert_tooltip(self, level, job_status=''):
        # URL行の赤は失敗、プロファイル行の赤はネットワーク致命時。
        # 呼び出し側は job_status の有無で区別する。
        if level == 'red':
            return tr('alert_red') if job_status else tr('alert_network')
        if level == 'orange':
            return tr('alert_orange')
        return tr('alert_yellow')

    def update_browser_widget(self, agent):
        widgets = self.browser_widgets.get(agent['id'])
        if not widgets:
            return
        state = self.agent_state(agent['id'])
        colors = {'idle': '#94A3B8', 'processing': '#38BDF8',
                  'downloading': '#22C55E', 'offline': '#475569'}
        alert = self.agent_alert(agent)
        if alert:
            dot_color = {'yellow': '#FACC15', 'orange': '#F97316',
                         'red': '#EF4444', 'grey': '#94A3B8'}[alert]
        elif agent.get('ip') and state != 'offline':
            dot_color = '#22C55E'
        else:
            dot_color = colors.get(state, '#64748B')
        widgets['dot'].setStyleSheet(f'color:{dot_color};font-size:16px;')
        widgets['dot'].setToolTip(
            self.ip_alert_tooltip(alert) if alert and alert != 'grey'
            else tr('state_' + state))
        display_name = self.agent_display_name(agent)
        # 固定幅の中で省略表示し、全文はツールチップで見られるようにする。
        widgets['name'].setText(widgets['name'].fontMetrics().elidedText(
            display_name, Qt.ElideRight, widgets['name'].width()))
        widgets['name'].setToolTip(
            display_name + '\n' + (
                tr('profile_name_tip') if agent.get('profile_dir')
                else tr('temp_name_tip'))
            + '\n' + tr('drag_tip'))
        widgets['mapping'].setVisible(not agent.get('profile_dir'))
        widgets['unregister'].setVisible(bool(agent.get('profile_dir')))
        self.update_extension_icons(agent, widgets)
        widgets['state'].setText(tr('state_' + state))
        if state == 'offline':
            # 未接続では現在のIPは分からない。古い値を現在値の
            # ように見せないため空欄にする。
            address = ''
        elif agent.get('ip_error'):
            address = ip_failure_label(agent['ip_error'])
        elif agent.get('ip'):
            address = agent['ip']
            if agent.get('country'):
                address += f" · {agent['country']}"
        else:
            address = tr('ip_unchecked')
        widgets['address'].setText(address)
        # IP確認失敗の詳しい理由はツールチップで見られるようにする。
        widgets['address'].setToolTip(
            str(agent.get('ip_error')) if agent.get('ip_error')
            and state != 'offline' else address)
        connected = store.is_connected(agent['id'])
        widgets['front'].setEnabled(connected)
        widgets['ip'].setEnabled(connected)

    def update_extension_icons(self, agent, widgets):
        """プロファイル名の横に有効な拡張機能のアイコンを並べる。

        最大3個まで表示し、残りは「+N」と畳む。旧Agentなど
        報告が無い場合は何も表示しない。
        """
        connected = store.is_connected(agent['id'])
        with store.lock:
            extensions = list(store.agent_extensions.get(agent['id']) or [])
        if not connected:
            # 未接続では現在の拡張機能は分からない。IP欄と同様、
            # 古いアイコンを現在値のように見せないため空欄にする。
            extensions = []
        signature = (connected,) + tuple(
            (item.get('name', ''), len(item.get('icon') or ''))
            for item in extensions)
        if signature == widgets.get('ext_signature'):
            return
        widgets['ext_signature'] = signature
        layout = widgets['ext_layout']
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        if not extensions:
            # 固定幅の空きとして残し、後ろの表示の頭をそろえる。
            widgets['ext_box'].setToolTip('')
            return
        tooltip = tr('extensions_tip',
                     names=', '.join(item.get('name', '')
                                     for item in extensions))
        widgets['ext_box'].setToolTip(tooltip)
        for item in extensions[:3]:
            label = QLabel()
            label.setFixedSize(16, 16)
            label.setToolTip(tooltip)
            pixmap = QPixmap()
            icon = item.get('icon') or ''
            if icon:
                pixmap.loadFromData(QByteArray.fromBase64(icon.encode()))
            if not pixmap.isNull():
                label.setPixmap(pixmap.scaled(
                    16, 16, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                # アイコンが無い場合は名前の頭文字で代用する。
                label.setText((item.get('name') or '?')[:1])
                label.setAlignment(Qt.AlignCenter)
                label.setStyleSheet(
                    'background:#334155; border-radius:3px;'
                    ' color:#CBD5E1; font-size:10px;')
            layout.addWidget(label)
        if len(extensions) > 3:
            more = QLabel(f"+{len(extensions) - 3}")
            more.setFixedWidth(24)
            more.setToolTip(tooltip)
            more.setStyleSheet('color:#94A3B8; font-size:11px;')
            layout.addWidget(more)

    def focus_agent(self, agent_id):
        if store.is_connected(agent_id):
            allow_foreground()
            store.send_command(agent_id, {'type': 'focus'})
            self.message.setText(tr('msg_fronted', name=self.agent_name(agent_id)))

    def refresh_ip(self, agent_id):
        if store.is_connected(agent_id):
            with store.lock:
                agent = store.agents.get(agent_id)
                if agent:
                    agent['ip_ack_pending'] = True
            store.send_command(agent_id, {'type': 'report_ip'})
            self.message.setText(tr('msg_ip_checking', name=self.agent_name(agent_id)))

    def refresh_profile_names(self):
        profiles = {profile['dir']: profile['name']
                    for profile in read_edge_profiles()}
        if not profiles:
            return False
        changed = False
        with store.lock:
            for agent in store.agents.values():
                profile_dir = agent.get('profile_dir') or ''
                profile_name = profiles.get(profile_dir)
                if profile_name and agent.get('profile_name') != profile_name:
                    agent['profile_name'] = profile_name
                    agent['name'] = profile_name
                    changed = True
            if changed:
                store.dirty = True
        return changed

    def prompt_next_profile(self):
        if self.profile_prompt_active:
            return
        while self.profile_prompt_queue:
            agent_id = self.profile_prompt_queue.pop(0)
            with store.lock:
                agent = store.agents.get(agent_id)
            if agent and not agent.get('profile_dir'):
                self.choose_profile(agent_id)
                return
        self.refresh_browsers()
        self.refresh_jobs(force=True)

    def choose_profile(self, agent_id):
        with store.lock:
            agent = store.agents.get(agent_id)
            if not agent:
                return False
            mapped_dirs = {
                other.get('profile_dir')
                for other_id, other in store.agents.items()
                if other_id != agent_id and other.get('profile_dir')
            }
            current_name = agent.get('profile_name') or ''
            temporary_name = self.agent_display_name(agent)
        profiles = [profile for profile in read_edge_profiles()
                    if profile['dir'] not in mapped_dirs]
        if not profiles:
            QMessageBox.warning(self, 'Vanney', tr('profile_list_error'))
            return False
        name_counts = {}
        for profile in profiles:
            name_counts[profile['name']] = name_counts.get(profile['name'], 0) + 1
        labels = [
            profile['name'] if name_counts[profile['name']] == 1
            else f"{profile['name']}（{profile['dir']}）"
            for profile in profiles
        ]
        current_index = 0
        for index, profile in enumerate(profiles):
            if profile['name'] == current_name:
                current_index = index
                break
        # まずそのブラウザを前面に出し、人間がプロファイル名を
        # 目で確認してから一覧で選ぶ流れにする。入れた直後なら
        # そのブラウザは必ず開いているので、間違えにくい。
        connected = store.is_connected(agent_id)
        if connected:
            self.focus_agent(agent_id)
        dialog = QDialog(self)
        dialog.setWindowTitle('Vanney')
        # 前面に出たブラウザに隠れないよう最前面に置く。
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        dialog.setMinimumWidth(420)
        dialog_layout = QVBoxLayout(dialog)
        guide = QLabel(tr('choose_profile_q', name=temporary_name)
                       + '\n\n'
                       + tr('register_guide_front' if connected
                            else 'register_guide_offline'))
        guide.setWordWrap(True)
        dialog_layout.addWidget(guide)
        profile_list = QListWidget()
        profile_list.addItems(labels)
        profile_list.setCurrentRow(current_index)
        profile_list.itemDoubleClicked.connect(
            lambda _item: dialog.accept())
        dialog_layout.addWidget(profile_list)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        dialog_layout.addWidget(buttons)
        # 非モーダル: 表示中も本体の前面ボタンでブラウザを
        # 前に出してプロファイル名を確認できるようにする。
        dialog.setModal(False)
        self._register_dialog = dialog
        def on_finished(result):
            self._register_dialog = None
            if result != QDialog.DialogCode.Accepted:
                return
            row = profile_list.currentRow()
            if row < 0:
                return
            profile = profiles[row]
            with store.lock:
                agent = store.agents.get(agent_id)
                if not agent:
                    return
                agent['profile_dir'] = profile['dir']
                agent['profile_name'] = profile['name']
                agent['name'] = profile['name']
                store.dirty = True
            store.save_settings()
            self.refresh_browsers(force=True)
            self.refresh_jobs(force=True)
            self.message.setText(tr('msg_registered_as', name=profile['name']))
        dialog.finished.connect(on_finished)
        dialog.show()
        dialog.raise_()
        return True

    def unregister_agent(self, agent_id):
        name = self.agent_name(agent_id)
        answer = QMessageBox.question(
            self, 'Vanney', tr('unregister_confirm', name=name))
        if answer != QMessageBox.Yes:
            return
        self.remove_agent(agent_id)

    def remove_agent(self, agent_id):
        # 本体の「登録解除」とAgentポップアップからの解除通知で共通。
        name = self.agent_name(agent_id)
        for job in self.jobs_for_agent(agent_id, {'processing', 'downloading'}):
            job['status'] = 'unprocessed'
            job['agent_id'] = ''
            job['preferred_agent_id'] = ''
            job['started_at'] = 0
        with store.condition:
            store.blocked_agent_ids.add(agent_id)
            store.agents.pop(agent_id, None)
            if agent_id in store.agent_order:
                store.agent_order.remove(agent_id)
            store.agent_extensions.pop(agent_id, None)
            store.extensions_requested.discard(agent_id)
            store.commands.setdefault(agent_id, []).append({'type': 'disable'})
            store.condition.notify_all()
            store.dirty = True
        store.save_settings()
        self.refresh_profile_names()
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)
        unmapped = [agent['id'] for agent in store.ordered_agents()
                    if not agent.get('profile_dir')]
        if unmapped:
            self.profile_prompt_queue.extend(unmapped)
            QTimer.singleShot(300, self.prompt_next_profile)
        self.message.setText(tr('msg_unregistered', name=name))


    # ---------- URL仕事 ----------

    def add_urls(self):
        text = self.url_input.text().strip()
        if not text:
            return
        urls = [part for part in re.split(r'\s+', text) if part]
        added = 0
        for url in urls:
            parsed = urlparse(url)
            if parsed.scheme not in ('http', 'https') or not parsed.netloc:
                QMessageBox.warning(self, 'Vanney', tr('url_scheme_error'))
                return
            store.jobs.append({
                'id': uuid.uuid4().hex,
                'url': url,
                'status': 'unprocessed',
                'agent_id': '',
                'preferred_agent_id': '',
                'download_key': '',
                'filename': '',
                'created_at': time.time(),
                'started_at': 0,
                'finished_at': 0,
                'standalone': False,
                'ip_alert': '',
            })
            added += 1
        self.url_input.clear()
        store.dirty = True
        store.save_settings()
        self.refresh_jobs(force=True)
        self.message.setText(tr('msg_urls_added', n=added))

    def clear_ip_changed_latch(self, agent_id):
        # オレンジ保持の解除。対象プロファイルに、IP変化を記録した
        # 仕事が残っていなければラッチを下ろす。
        if not agent_id:
            return
        if any(job.get('agent_id') == agent_id
               and job.get('ip_changed_during_dl')
               for job in store.jobs):
            return
        with store.lock:
            agent = store.agents.get(agent_id)
            if agent and agent.get('ip_changed_during_dl'):
                agent['ip_changed_during_dl'] = False
                store.dirty = True

    def finish_ip_changed(self, agent_id):
        # DL終了・中止後: オレンジを下ろし、IP再取得までグレー。
        if not agent_id:
            return
        if any(job.get('agent_id') == agent_id
               and job.get('status') == 'downloading'
               and job.get('ip_changed_during_dl')
               for job in store.jobs):
            return
        with store.lock:
            agent = store.agents.get(agent_id)
            if agent and agent.get('ip_changed_during_dl'):
                agent['ip_changed_during_dl'] = False
                agent['ip_recheck_pending'] = True
                store.dirty = True

    def clear_finished_jobs(self):
        before = len(store.jobs)
        removed_agents = {job.get('agent_id') for job in store.jobs
                          if job.get('status') in
                          ('completed', 'cancelled', 'failed')}
        store.jobs = [job for job in store.jobs
                      if job.get('status') not in ('completed', 'cancelled', 'failed')]
        for agent_id in removed_agents:
            self.clear_ip_changed_latch(agent_id)
        if len(store.jobs) != before:
            store.dirty = True
            store.save_settings()
            self.refresh_jobs(force=True)

    def job_signature_value(self):
        with store.lock:
            agents = tuple((agent['id'],
                            self.agent_display_name(agent),
                            self.agent_state(agent['id']))
                           for agent in store.ordered_agents())
        jobs = tuple((job.get('id'), job.get('status'), job.get('agent_id'),
                      job.get('filename'), job.get('ip_alert')) for job in store.jobs)
        return agents, jobs

    @staticmethod
    def job_cell_style(row, column, color='#334155', width=1):
        """キュー行の縁取り。縦線は引かず、行の長方形の枠だけにする。

        上下の線は隣の行と共有する（各行は下の線だけを引き、
        最初の行だけ上の線も引く）。左右の線は行の両端だけ。
        進捗バーが上の行のものに見えないよう、行の区切りは
        この横線で示す。
        """
        parts = [f'border-bottom:{width}px solid {color};']
        if row == 0:
            parts.append(f'border-top:{width}px solid {color};')
        if column == 0:
            parts.append(f'border-left:{width}px solid {color};')
        if column == 5:
            parts.append(f'border-right:{width}px solid {color};')
        return 'QFrame#jobCell { ' + ' '.join(parts) + ' }'

    def refresh_jobs(self, force=False):
        signature = self.job_signature_value()
        if not force and signature == self.job_signature:
            self.update_job_rows()
            return
        self.job_signature = signature
        # 全行を作り直しても表示位置がずれないよう、
        # スクロール位置を保存して後で戻す。
        scroll_y = self.table.verticalScrollBar().value()
        scroll_x = self.table.horizontalScrollBar().value()
        self.row_widgets = {}
        # 列幅が変わる言語切替時に旧セルが残像にならないよう、先に破棄する。
        for row in range(self.table.rowCount()):
            for column in range(self.table.columnCount()):
                old_widget = self.table.cellWidget(row, column)
                if old_widget is not None:
                    self.table.removeCellWidget(row, column)
                    old_widget.hide()
                    old_widget.deleteLater()
        self.table.setRowCount(len(store.jobs))
        for row, job in enumerate(store.jobs):
            self.table.setRowHeight(row, 46)
            widgets = {}

            cells = []
            url_frame = QFrame()
            url_frame.setObjectName('jobCell')
            url_layout = QVBoxLayout(url_frame)
            url_layout.setContentsMargins(4, 2, 4, 2)
            url_layout.setSpacing(1)
            if job.get('status') == 'unprocessed':
                # 未処理行はURL表示を掴んでドラッグ並び替えできる。
                url_label = JobDragHandle(job['id'], self, job.get('url', ''))
                filename_label = JobDragHandle(
                    job['id'], self, job.get('filename', ''))
            else:
                url_label = QLabel(job.get('url', ''))
                filename_label = QLabel(job.get('filename', ''))
            url_label.setToolTip(
                job.get('url', '') + (
                    '\n' + tr('drag_tip')
                    if job.get('status') == 'unprocessed' else ''))
            filename_label.setStyleSheet('color:#94A3B8;font-size:11px;')
            filename_label.setToolTip(job.get('filename', ''))
            url_layout.addWidget(url_label)
            url_layout.addWidget(filename_label)
            self.table.setCellWidget(row, 0, url_frame)
            cells.append(url_frame)
            widgets['filename'] = filename_label

            status_frame = QFrame()
            status_frame.setObjectName('jobCell')
            status_layout = QHBoxLayout(status_frame)
            status_layout.setContentsMargins(2, 2, 2, 2)
            status_layout.setSpacing(3)
            alert_dot = QLabel('●')
            alert_dot.setStyleSheet('color:transparent;font-size:15px;')
            # ポッチと状態文字の領域を固定し、状態が変わっても
            # 頭の位置がずれないようにする。
            alert_dot.setFixedWidth(16)
            alert_dot.setAlignment(Qt.AlignCenter)
            status_widget = QLabel(status_label(job.get('status')))
            status_widget.setFixedWidth(80 if LANG == 'en' else 40)
            status_widget.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            status_layout.addWidget(alert_dot)
            status_layout.addWidget(status_widget)
            status_layout.addStretch()
            self.table.setCellWidget(row, 1, status_frame)
            cells.append(status_frame)
            widgets['status'] = status_widget
            widgets['alert_dot'] = alert_dot

            if job.get('status') == 'unprocessed':
                combo = IdleComboBox(
                    lambda box, job_id=job['id']:
                    self.rebuild_idle_combo(box, job_id))
                self.rebuild_idle_combo(combo, job['id'])
                combo.currentIndexChanged.connect(
                    lambda _index, job_id=job['id'], box=combo:
                    self.preferred_agent_changed(job_id, box.currentData() or ''))
                browser_frame = QFrame()
                browser_frame.setObjectName('jobCell')
                browser_layout = QHBoxLayout(browser_frame)
                browser_layout.setContentsMargins(2, 4, 2, 4)
                browser_layout.setSpacing(0)
                browser_layout.addWidget(combo)
                self.table.setCellWidget(row, 2, browser_frame)
                cells.append(browser_frame)
                widgets['combo'] = combo
            else:
                browser_label = QLabel(self.agent_name(job.get('agent_id', '')))
                # 選択欄（コンボ）の文字の頭とそろうよう左寄せにする。
                browser_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                browser_label.setIndent(8)
                browser_frame = QFrame()
                browser_frame.setObjectName('jobCell')
                browser_layout = QHBoxLayout(browser_frame)
                browser_layout.setContentsMargins(2, 2, 2, 2)
                browser_layout.setSpacing(0)
                browser_layout.addWidget(browser_label)
                self.table.setCellWidget(row, 2, browser_frame)
                cells.append(browser_frame)
                widgets['browser'] = browser_label

            progress_frame = QFrame()
            progress_frame.setObjectName('jobCell')
            progress_layout = QVBoxLayout(progress_frame)
            progress_layout.setContentsMargins(4, 8, 4, 2)
            progress_layout.setSpacing(3)
            bar = QProgressBar()
            bar.setRange(0, 10000)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(9)
            progress_label = QLabel('-')
            progress_layout.addWidget(bar)
            progress_layout.addWidget(progress_label)
            self.table.setCellWidget(row, 3, progress_frame)
            cells.append(progress_frame)
            widgets['bar'] = bar
            widgets['progress'] = progress_label

            rate_frame = QFrame()
            rate_frame.setObjectName('jobCell')
            rate_layout = QVBoxLayout(rate_frame)
            rate_layout.setContentsMargins(4, 4, 4, 2)
            rate_layout.setSpacing(3)
            rate_top = QLabel('-')
            rate_bottom = QLabel('-')
            rate_bottom.setStyleSheet('color:#94A3B8;')
            rate_layout.addWidget(rate_top)
            rate_layout.addWidget(rate_bottom)
            self.table.setCellWidget(row, 4, rate_frame)
            cells.append(rate_frame)
            widgets['rate_top'] = rate_top
            widgets['rate_bottom'] = rate_bottom

            actions = QFrame()
            actions.setObjectName('jobCell')
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(2, 4, 2, 4)
            action_layout.setSpacing(4)
            widgets['buttons'] = {}
            for key, handler in (
                    ('process', self.process_job),
                    ('front', self.front_job),
                    ('hold', self.hold_job),
                    ('cancel', self.cancel_job),
                    ('delete', self.delete_job)):
                label = tr(key)
                button = QPushButton(label)
                button.setObjectName(key)
                # 状態で出るボタンが変わっても、1・2・3個目の頭が
                # 全行でそろうよう、全ボタン同幅に固定する。
                button.setFixedWidth(62 if LANG == 'en' else 52)
                button.clicked.connect(
                    lambda _=False, job_id=job['id'], fn=handler: fn(job_id))
                action_layout.addWidget(button)
                widgets['buttons'][key] = button
            action_layout.addStretch()
            self.table.setCellWidget(row, 5, actions)
            cells.append(actions)
            # 行の縁取りを各セルへ当てる。上下は隣行と共有し、
            # 縦線は行の両端だけにする。
            for column, cell in enumerate(cells):
                cell.setStyleSheet(self.job_cell_style(row, column))
            widgets['cells'] = cells
            widgets['row'] = row
            self.row_widgets[job['id']] = widgets
        self.update_job_rows()
        # 作り直し前のスクロール位置へ戻す。レイアウト確定後にも
        # 同じ位置を当てる（範囲が後から広がる場合に備える）。
        self.table.verticalScrollBar().setValue(scroll_y)
        self.table.horizontalScrollBar().setValue(scroll_x)
        QTimer.singleShot(
            0, lambda y=scroll_y, x=scroll_x: (
                self.table.verticalScrollBar().setValue(y),
                self.table.horizontalScrollBar().setValue(x)))
        # スクロールバーの出入りでビューポート幅が変わることが
        # あるため、列幅も窓に収め直す。
        QTimer.singleShot(0, self.sync_table_width)

    def idle_agents(self, job_id=None):
        # 割り当てプルダウンは画面の並び順で出す。
        # 他の未処理URLに指名されたプロファイルは予約済みとして
        # 候補から外す。自分の指名は候補に残る。
        reserved = set()
        own_preferred = ''
        seen_own = job_id is None
        for job in store.jobs:
            if job.get('status') != 'unprocessed':
                continue
            preferred = job.get('preferred_agent_id') or ''
            if job.get('id') == job_id:
                own_preferred = preferred
                seen_own = True
                continue
            if not preferred:
                continue
            # 旧設定で同じプロファイルが重複指名されていたら、
            # キューの先にある行の指名を優先し、後ろの行では
            # 候補から外して指名を解く。
            if preferred == own_preferred and not seen_own:
                continue
            reserved.add(preferred)
        return [agent for agent in store.ordered_agents()
                if self.agent_state(agent['id']) == 'idle'
                and agent['id'] not in reserved]

    def rebuild_idle_combo(self, combo, job_id):
        job = self.find_job(job_id)
        preferred = (job or {}).get('preferred_agent_id') or ''
        idle = self.idle_agents(job_id)
        if preferred and preferred not in {a['id'] for a in idle}:
            preferred = ''
            if job:
                job['preferred_agent_id'] = ''
        combo.blockSignals(True)
        combo.clear()
        # 「空きあり／空きなし」は閉じた状態の表示だけにし、
        # 選択肢には含めない。
        combo.setPlaceholderText(
            tr('idle_available') if idle else tr('idle_none'))
        for agent in idle:
            combo.addItem(self.agent_display_name(agent), agent['id'])
        index = combo.findData(preferred) if preferred else -1
        combo.setCurrentIndex(index)
        combo.setEnabled(bool(idle))
        combo.blockSignals(False)

    def preferred_agent_changed(self, job_id, agent_id):
        job = self.find_job(job_id)
        if job:
            job['preferred_agent_id'] = agent_id
            store.dirty = True
            # 指名されたプロファイルは他の行の候補から外れ、
            # 指名を外せば候補に戻る。
            self.update_job_rows()

    def download_for_job(self, job):
        return self.downloads.get(job.get('download_key') or '')

    def update_job_rows(self):
        for job in store.jobs:
            widgets = self.row_widgets.get(job.get('id'))
            if not widgets:
                continue
            status = job.get('status')
            widgets['status'].setText(status_label(status))
            alert = ''
            if status in ('processing', 'downloading', 'completed'):
                with store.lock:
                    job_agent = store.agents.get(job.get('agent_id')) or {}
                if self.is_global_ip(job_agent.get('ip')):
                    alert = 'yellow'
            status_colors = {
                'unprocessed': '#64748B', 'processing': '#38BDF8',
                'downloading': '#22C55E', 'completed': '#22C55E',
                'cancelled': '#F97316', 'failed': '#EF4444',
            }
            alert_color = {'yellow': '#FACC15', 'red': '#EF4444'}.get(
                alert, status_colors.get(status, '#64748B'))
            widgets['alert_dot'].setStyleSheet(
                f'color:{alert_color};font-size:15px;')
            widgets['alert_dot'].setToolTip(
                self.ip_alert_tooltip(alert, status) if alert else '')
            filename_text = job.get('filename', '')
            if job.get('standalone'):
                # Vanneyで割り当てていないダウンロードであることを示す。
                filename_text = (f"{filename_text} （{tr('external_download')}）"
                                 if filename_text
                                 else f"（{tr('external_download')}）")
            widgets['filename'].setText(filename_text)
            item = self.download_for_job(job)
            bar = widgets['bar']
            chunk_color = '#475569' if status == 'completed' else '#14B8A6'
            bar.setStyleSheet(
                'QProgressBar { background:#0B1220; border:1px solid #334155;'
                ' border-radius:4px; }'
                f'QProgressBar::chunk {{ background:{chunk_color};'
                ' border-radius:3px; }')
            if item and (item.get('total_bytes') or 0):
                received = item.get('bytes_received') or 0
                total = item.get('total_bytes') or 0
                percent = min(100.0, received / total * 100) if total else 0
                bar.setRange(0, 10000)
                bar.setValue(int(percent * 100))
                widgets['progress'].setText(
                    f'{percent:.2f}%　{format_bytes(received)} / {format_bytes(total)}')
            elif item and status in ('downloading', 'completed', 'cancelled', 'failed'):
                received = item.get('bytes_received') or 0
                if status == 'downloading':
                    bar.setRange(0, 0)
                else:
                    bar.setRange(0, 10000)
                    bar.setValue(10000 if status == 'completed' else 0)
                widgets['progress'].setText(f"{format_bytes(received)} / {tr('unknown_size')}")
            elif status == 'processing':
                bar.setRange(0, 10000)
                bar.setValue(0)
                widgets['progress'].setText(tr('waiting_page'))
            else:
                bar.setRange(0, 10000)
                bar.setValue(0)
                widgets['progress'].setText('-')

            if status == 'downloading' and item:
                widgets['rate_top'].setText(
                    f"{format_speed(item.get('speed_bps'))}　{format_remaining(item)}")
                widgets['rate_bottom'].setText(format_finish(item))
            elif status == 'completed':
                finished = job.get('finished_at') or (item or {}).get('completed_at')
                widgets['rate_top'].setText(status_label('completed'))
                widgets['rate_bottom'].setText(format_clock(finished))
            elif status == 'failed':
                widgets['rate_top'].setText(status_label('failed'))
                widgets['rate_bottom'].setText((item or {}).get('error') or '-')
            elif status == 'cancelled':
                widgets['rate_top'].setText(status_label('cancelled'))
                widgets['rate_bottom'].setText(format_clock(job.get('finished_at')))
            else:
                widgets['rate_top'].setText('-')
                widgets['rate_bottom'].setText('-')

            combo = widgets.get('combo')
            if status == 'unprocessed' and combo is not None:
                if not combo.view().isVisible():
                    self.rebuild_idle_combo(combo, job['id'])
            buttons = widgets['buttons']
            preferred = job.get('preferred_agent_id') or ''
            can_process = bool(preferred) and self.agent_is_idle(preferred)
            buttons['process'].setVisible(status == 'unprocessed')
            buttons['process'].setEnabled(can_process)
            buttons['process'].setToolTip(
                '' if can_process else tr('choose_idle_tip'))
            attention = bool(job.get('attention')) and status == 'processing'
            if attention and self.tick_count % 2 == 0:
                buttons['front'].setStyleSheet(
                    'background:#F59E0B;color:#111827;font-weight:bold;')
            else:
                buttons['front'].setStyleSheet('')
            buttons['front'].setToolTip(
                tr('attention_tip') if attention else '')
            external = bool(job.get('standalone'))
            buttons['front'].setVisible(status in ('processing', 'downloading'))
            buttons['front'].setEnabled(store.is_connected(job.get('agent_id', '')))
            # Vanney外ダウンロードは表示専用。処理・保留・中止・
            # 削除のボタンは付けない。
            buttons['hold'].setVisible(
                not external
                and status in ('processing', 'cancelled', 'failed'))
            buttons['cancel'].setVisible(
                not external and status in ('processing', 'downloading'))
            buttons['delete'].setVisible(
                not external
                and status in ('unprocessed', 'completed',
                               'cancelled', 'failed'))

    def process_job(self, job_id):
        job = self.find_job(job_id)
        if not job or job.get('status') != 'unprocessed':
            return
        agent_id = job.get('preferred_agent_id') or ''
        if not agent_id or not self.agent_is_idle(agent_id):
            self.message.setText(tr('msg_choose_idle_browser'))
            self.refresh_jobs(force=True)
            return
        job['status'] = 'processing'
        job['agent_id'] = agent_id
        job['started_at'] = time.time()
        job['finished_at'] = 0
        job['download_key'] = ''
        job['filename'] = ''
        job['current_url'] = job['url']
        job['attention'] = False
        job['dl_start_ip'] = ''
        job['ip_changed_during_dl'] = False
        job['ip_alert'] = ''
        store.dirty = True
        store.save_settings()
        allow_foreground()
        store.send_command(agent_id, {
            'type': 'open_url', 'job_id': job_id, 'url': job['url']})
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(
            tr('msg_opening_url', name=self.agent_name(agent_id)))

    def front_job(self, job_id):
        job = self.find_job(job_id)
        if job and job.get('attention'):
            job['attention'] = False
            store.dirty = True
        if not job or not store.is_connected(job.get('agent_id', '')):
            return
        if job.get('status') == 'downloading':
            command = {'type': 'focus_downloads'}
            text = tr('msg_downloads_tab')
        else:
            command = {'type': 'focus_url', 'job_id': job_id, 'url': job['url']}
            text = tr('msg_url_tab')
        allow_foreground()
        store.send_command(job['agent_id'], command)
        self.message.setText(text)

    def hold_job(self, job_id):
        job = self.find_job(job_id)
        if not job:
            return
        previous_agent_id = job.get('agent_id', '')
        job['status'] = 'unprocessed'
        job['agent_id'] = ''
        job['preferred_agent_id'] = ''
        job['started_at'] = 0
        job['finished_at'] = 0
        # 中止・失敗したダウンロードとの結び付きは外し、別のブラウザで
        # 処理し直せるようにする。
        job['download_key'] = ''
        job['filename'] = ''
        job['ip_alert'] = ''
        job['ip_changed_during_dl'] = False
        job['dl_start_ip'] = ''
        self.clear_ip_changed_latch(previous_agent_id)
        store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(tr('msg_held'))

    def job_target_label(self, job):
        return job.get('filename') or job.get('url') or ''

    def cancel_job(self, job_id):
        job = self.find_job(job_id)
        if not job:
            return
        answer = QMessageBox.question(
            self, 'Vanney',
            tr('cancel_confirm', target=self.job_target_label(job)))
        if answer != QMessageBox.Yes:
            return
        if job.get('status') == 'downloading' and job.get('agent_id'):
            download_key = job.get('download_key') or ''
            download_id = download_key.rsplit(':', 1)[-1]
            if download_id.isdigit():
                store.send_command(job['agent_id'], {
                    'type': 'cancel_download',
                    'download_id': int(download_id),
                })
        job['status'] = 'cancelled'
        job['finished_at'] = time.time()
        self.finish_ip_changed(job.get('agent_id', ''))
        store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(tr('msg_cancelled'))

    def delete_job(self, job_id):
        job = self.find_job(job_id)
        if not job:
            return
        # 完了行は確認なしで消してよい。未処理・失敗・中止は
        # 再度実施する可能性があるため、確認を挟む。
        if job.get('status') in ('unprocessed', 'failed', 'cancelled'):
            answer = QMessageBox.question(
                self, 'Vanney',
                tr('delete_confirm', target=self.job_target_label(job)))
            if answer != QMessageBox.Yes:
                return
        removed_agent_id = job.get('agent_id', '')
        store.jobs = [job for job in store.jobs if job.get('id') != job_id]
        self.clear_ip_changed_latch(removed_agent_id)
        store.dirty = True
        store.save_settings()
        self.refresh_jobs(force=True)


    # ---------- Agentからの報告 ----------

    def on_event(self, data):
        agent_id = data.get('agent_id', '')
        event_type = data.get('type')
        if event_type == 'registered':
            store.save_settings()
            self.refresh_browsers(force=True)
            self.refresh_jobs(force=True)
            self.message.setText(
                tr('msg_agent_registered', name=self.agent_name(agent_id)))
            if agent_id not in self.profile_prompt_queue:
                self.profile_prompt_queue.append(agent_id)
            QTimer.singleShot(100, self.prompt_next_profile)
            return
        if event_type == 'agent_unregistered':
            # Agentポップアップから解除された。本体の登録解除と同じ
            # 後始末（仕事を未処理へ戻し、旧IDをブロック）をする。
            if agent_id in store.agents:
                self.remove_agent(agent_id)
            return
        if event_type == 'tab_closed':
            self.message.setText(tr(
                'msg_tab_closed', name=self.agent_name(agent_id)))
            return
        if event_type == 'extensions':
            cleaned = []
            for item in (data.get('extensions') or [])[:10]:
                if not isinstance(item, dict):
                    continue
                name = str(item.get('name') or '')[:100]
                icon = item.get('icon') or ''
                if not isinstance(icon, str) or len(icon) > 100000:
                    icon = ''
                if name:
                    cleaned.append({'name': name, 'icon': icon})
            with store.lock:
                store.agent_extensions[agent_id] = cleaned
            self.refresh_browsers()
            return
        if event_type == 'window':
            self.refresh_browsers()
            self.refresh_jobs()
            return
        if event_type == 'enqueued':
            self.refresh_jobs(force=True)
            self.message.setText(tr('msg_enqueued'))
            return
        if event_type == 'global_ip':
            ips = [normalize_ip(ip) for ip in data.get('ips') or [] if ip]
            if ips:
                self.global_ips = set(ips)
                self.global_ip_state = ips
            else:
                self.global_ip_state = 'failed'
            self.render_global_ip()
            self.refresh_browsers()
            self.refresh_jobs(force=True)
            return
        if event_type == 'ip':
            changed = False
            changed_during_dl = False
            acknowledged = False
            with store.lock:
                agent = store.agents.get(agent_id)
                if agent:
                    if data.get('error'):
                        agent['ip_error'] = str(data['error'])
                        agent['ip_ack_pending'] = False
                    else:
                        old_ip = normalize_ip(agent.get('ip') or '')
                        new_ip = data.get('ip', '')
                        changed = bool(old_ip and new_ip
                                       and old_ip != normalize_ip(new_ip))
                        if agent.get('ip_ack_pending'):
                            acknowledged = True
                            agent['ip_ack_pending'] = False
                        # 黄色は保存せず、Globalアドレスとの一致で表示時に判定する。
                        if agent.get('ip_alert') == 'yellow':
                            agent['ip_alert'] = ''
                        agent['ip'] = new_ip
                        agent['country'] = data.get('country', '')
                        agent['ip_error'] = ''
                        agent['ip_recheck_pending'] = False
                        # DL中の仕事について、開始時の出口IPと比較する。
                        # 変わっていたらプロファイルをオレンジにし、
                        # 失敗後も原因切り分けのため保持する（解除は
                        # 次のDL開始・保留・削除・完了などの掃除時）。
                        for job in self.jobs_for_agent(
                                agent_id, {'downloading'}):
                            start_ip = normalize_ip(
                                job.get('dl_start_ip') or '')
                            if not start_ip:
                                # 開始時にIP未確認だった場合は、
                                # 最初の報告を開始時IPとして記録する。
                                job['dl_start_ip'] = new_ip
                            elif normalize_ip(new_ip) != start_ip:
                                if not job.get('ip_changed_during_dl'):
                                    changed_during_dl = True
                                job['ip_changed_during_dl'] = True
                                agent['ip_changed_during_dl'] = True
                    agent['ip_updated_at'] = time.time()
                    store.dirty = True
            if changed_during_dl:
                self.message.setText(tr(
                    'msg_ip_changed_during_download',
                    name=self.agent_name(agent_id)))
                self.refresh_jobs(force=True)
            elif changed:
                with store.lock:
                    current_ip = (store.agents.get(agent_id) or {}).get('ip', '')
                if self.is_global_ip(current_ip):
                    self.message.setText(tr(
                        'msg_ip_is_global', name=self.agent_name(agent_id)))
                else:
                    self.message.setText(tr(
                        'msg_ip_changed', name=self.agent_name(agent_id)))
                self.refresh_jobs(force=True)
            elif acknowledged:
                self.message.setText(tr(
                    'msg_ip_confirmed', name=self.agent_name(agent_id)))
                self.refresh_jobs(force=True)
            self.refresh_browsers()
            return
        if event_type == 'focus_result':
            title = str(data.get('title') or '')
            if title:
                QTimer.singleShot(
                    120, lambda title=title: bring_edge_window_to_front(title))
            return
        if event_type == 'opened':
            job = self.find_job(data.get('job_id', ''))
            if job and job.get('status') == 'processing':
                self.message.setText(tr(
                    'msg_opened_waiting', name=self.agent_name(agent_id)))
            return
        if event_type == 'open_failed':
            job = self.find_job(data.get('job_id', ''))
            if job and job.get('status') == 'processing':
                job['status'] = 'unprocessed'
                job['agent_id'] = ''
                job['started_at'] = 0
                store.dirty = True
                store.save_settings()
                self.refresh_browsers()
                self.refresh_jobs(force=True)
                self.message.setText(tr(
                    'msg_open_failed',
                    error=data.get('error') or tr('unknown_error')))
            return
        if event_type == 'url_changed':
            job = self.find_job(data.get('job_id', ''))
            new_url = str(data.get('url') or '')
            if (job and job.get('status') == 'processing' and new_url
                    and new_url != job.get('current_url')):
                job['current_url'] = new_url
                job['attention'] = True
                store.dirty = True
                self.message.setText(tr(
                    'msg_screen_changed', name=self.agent_name(agent_id)))
                self.refresh_jobs()
            return
        if event_type == 'download':
            self.on_download(agent_id, data.get('download') or {})

    def on_download(self, agent_id, download):
        download_id = download.get('id')
        if download_id is None:
            return
        key = f'{agent_id}:{download_id}'
        try:
            started_at = float(download.get('started_at') or time.time())
        except Exception:
            started_at = time.time()
        if started_at < time.time() - HISTORY_SECONDS:
            return
        previous = self.downloads.get(key) or {}
        now = time.time()
        received = download.get('bytes_received') or 0
        speed = 0
        if download.get('state') == 'in_progress':
            samples = self.speed_samples.setdefault(key, [])
            if samples and received < samples[-1][1]:
                samples.clear()
            if not samples or samples[-1] != (now, received):
                samples.append((now, received))
            cutoff = now - SPEED_WINDOW_SECONDS
            while len(samples) > 1 and samples[1][0] <= cutoff:
                samples.pop(0)
            start_time, start_received = samples[0]
            if start_time < cutoff and len(samples) > 1:
                next_time, next_received = samples[1]
                if next_time > start_time:
                    ratio = (cutoff - start_time) / (next_time - start_time)
                    start_received += (next_received - start_received) * ratio
                    start_time = cutoff
            elapsed = now - start_time
            delta = received - start_received
            if elapsed >= 2 and delta >= 0:
                speed = delta / elapsed
        else:
            self.speed_samples.pop(key, None)

        completed_at = None
        if download.get('state') == 'complete':
            try:
                completed_at = float(download.get('ended_at') or 0) or None
            except Exception:
                completed_at = None
            completed_at = completed_at or previous.get('completed_at') or now

        item = {
            'key': key,
            'agent_id': agent_id,
            'id': download_id,
            'filename': download.get('filename') or '',
            'path': download.get('path') or '',
            'url': download.get('url') or '',
            'bytes_received': received,
            'speed_bps': speed,
            'total_bytes': download.get('total_bytes') or 0,
            'state': download.get('state') or '',
            'error': download.get('error') or '',
            'started_at': started_at,
            'completed_at': completed_at,
            'updated_at': now,
        }
        self.downloads[key] = item

        job = next((candidate for candidate in store.jobs
                    if candidate.get('download_key') == key), None)
        structural_change = False
        if job is None:
            job = next((candidate for candidate in store.jobs
                        if candidate.get('agent_id') == agent_id
                        and candidate.get('status') == 'processing'
                        and started_at >= (candidate.get('started_at') or 0) - 2),
                       None)
            if job is not None:
                job['download_key'] = key
                structural_change = True
        if job is None and item['state'] == 'in_progress':
            # Vanneyから渡していないダウンロードも、URL仕事として表示する。
            job = {
                'id': uuid.uuid4().hex,
                'url': item['url'] or item['filename'] or tr('download_placeholder'),
                'status': 'downloading',
                'agent_id': agent_id,
                'preferred_agent_id': '',
                'download_key': key,
                'filename': item['filename'],
                'created_at': started_at,
                'started_at': started_at,
                'finished_at': 0,
                'standalone': True,
                'ip_alert': '',
                'dl_start_ip': '',
                'ip_changed_during_dl': False,
            }
            store.jobs.append(job)
            structural_change = True

        if job is not None and job.get('standalone') and \
                item['state'] in ('complete', 'interrupted'):
            # Vanney外ダウンロードは表示専用で、終わったら行を消す。
            store.jobs = [candidate for candidate in store.jobs
                          if candidate.get('id') != job.get('id')]
            self.finish_ip_changed(agent_id)
            store.dirty = True
            job = None
            structural_change = True
        if job is not None:
            job['filename'] = item['filename'] or job.get('filename', '')
            if job.get('status') != 'cancelled':
                if item['state'] == 'in_progress':
                    if job.get('status') != 'downloading':
                        structural_change = True
                        # 新しいDLの開始。開始時の出口IPを記録し、
                        # 前回のIP変化オレンジはここで解除する。
                        with store.lock:
                            agent = store.agents.get(agent_id) or {}
                            job['dl_start_ip'] = agent.get('ip') or ''
                            if agent.get('ip_changed_during_dl'):
                                agent['ip_changed_during_dl'] = False
                        job['ip_changed_during_dl'] = False
                    job['status'] = 'downloading'
                elif item['state'] == 'complete':
                    if job.get('status') != 'completed':
                        structural_change = True
                    job['status'] = 'completed'
                    job['finished_at'] = completed_at or now
                    self.finish_ip_changed(agent_id)
                elif item['state'] == 'interrupted':
                    if job.get('status') != 'failed':
                        structural_change = True
                    job['status'] = 'failed'
                    job['finished_at'] = now
                    self.finish_ip_changed(agent_id)
                    job['ip_alert'] = ''
                    structural_change = True
                    # プロファイルは失敗では赤くしない。IP変化が
                    # あった場合はオレンジを保持し、原因切り分けに使う。
            store.dirty = True

        self.save_history()
        self.refresh_browsers()
        if structural_change:
            store.save_settings()
            self.refresh_jobs(force=True)
        else:
            self.update_job_rows()

    def tick(self):
        self.tick_count += 1
        if self.tick_count % 300 == 0:
            self.refresh_global_ip()
        if self.tick_count % 5 == 0 and self.refresh_profile_names():
            self.refresh_browsers()
            self.refresh_jobs(force=True)
        cutoff = time.time() - HISTORY_SECONDS
        old_downloads = [key for key, item in self.downloads.items()
                         if item.get('started_at', 0) < cutoff]
        if old_downloads:
            for key in old_downloads:
                del self.downloads[key]
            self.save_history()
        before = len(store.jobs)
        store.jobs = [
            job for job in store.jobs
            if job.get('status') not in ('completed', 'cancelled', 'failed')
            or (job.get('finished_at') or job.get('created_at') or 0) >= cutoff
        ]
        if len(store.jobs) != before:
            store.dirty = True
            self.refresh_jobs(force=True)
        if store.dirty:
            store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs()

    def closeEvent(self, event):
        store.save_settings()
        self.save_history()
        super().closeEvent(event)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    # ツールチップは別ウィンドウなので、テーマはアプリ全体へ当てる。
    # Windowsの標準描画でも読めるよう、パレット側も黄色地・黒文字にする。
    app.setStyleSheet(THEME)
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor('#FACC15'))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor('#111827'))
    app.setPalette(palette)
    QToolTip.setPalette(palette)
    tooltip_filter = TooltipFilter(app)
    app.installEventFilter(tooltip_filter)
    window = Window()
    try:
        server = Server(('127.0.0.1', PORT), Handler)
    except OSError as error:
        QMessageBox.critical(
            window, 'Vanney', tr('port_error', port=PORT, error=error))
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window.show()
    sys.exit(app.exec())
