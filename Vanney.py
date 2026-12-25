import ipaddress, json, os, re, sys, threading, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from PySide6.QtCore import QEvent, Qt, Signal, QObject, QTimer
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QTableWidget, QHeaderView, QMessageBox, QGridLayout,
    QComboBox, QProgressBar, QInputDialog, QSizePolicy, QToolTip
)

VERSION = '1.5.0'
BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
HISTORY_FILE = os.path.join(BASE, 'download-history.json')
SETTINGS_FILE = os.path.join(BASE, 'settings.json')
HISTORY_SECONDS = 24 * 60 * 60
SPEED_WINDOW_SECONDS = 30
AGENT_ID_RE = re.compile(r'^[A-Za-z0-9-]{8,80}$')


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


STATUS_LABELS = {
    'unprocessed': '未処理',
    'processing': '処理中',
    'downloading': 'DL中',
    'completed': '完了',
    'cancelled': '中止',
    'failed': '失敗',
}


class Signals(QObject):
    event = Signal(dict)


signals = Signals()


class Store:
    """登録済みAgent、URL仕事、Agentへのコマンドを共有する。"""

    def __init__(self):
        self.lock = threading.RLock()
        self.condition = threading.Condition(self.lock)
        self.agents = {}
        self.jobs = []
        self.blocked_agent_ids = set()
        self.commands = {}
        self.window_count = {}
        self.last_window_seen = {}
        self.next_agent_number = 1
        self.dirty = False
        self.load_settings()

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
                self.agents[agent['id']] = agent
        self.jobs = [job for job in settings.get('jobs') or []
                     if isinstance(job, dict) and job.get('id') and job.get('url')]
        self.blocked_agent_ids = {
            agent_id for agent_id in settings.get('blocked_agent_ids') or []
            if isinstance(agent_id, str) and AGENT_ID_RE.match(agent_id)
        }
        try:
            self.next_agent_number = max(1, int(settings.get('next_agent_number', 1)))
        except Exception:
            self.next_agent_number = len(self.agents) + 1

    def save_settings(self):
        with self.lock:
            settings = {
                'version': 2,
                'agents': list(self.agents.values()),
                'jobs': self.jobs,
                'blocked_agent_ids': sorted(self.blocked_agent_ids),
                'next_agent_number': self.next_agent_number,
            }
            self.dirty = False
        try:
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
                f.write('\n')
        except Exception:
            pass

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
                }
                self.next_agent_number += 1
                self.agents[agent_id] = agent
                self.dirty = True
            agent['last_seen'] = time.time()
            return agent, created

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


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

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
        if length < 0 or length > 65536:
            self.send_json({'ok': False, 'error': 'invalid request'}, 400)
            return
        try:
            data = json.loads(self.rfile.read(length) or b'{}')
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
                    {'ok': False, 'error': 'http:// または https:// のURLが必要です。'},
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
    return format_bytes(bytes_per_second) + '/秒'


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
                return '仕上げ中'
            return '残り 計算中'
        return '-'
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f'残り {hours}:{minutes:02d}:{secs:02d}'
    return f'残り {minutes:02d}:{secs:02d}'


def format_finish(item):
    seconds = download_remaining_seconds(item)
    if seconds is None:
        return '終了予定 -'
    finish = time.strftime('%H:%M:%S', time.localtime(time.time() + seconds))
    return f'終了予定 {finish}'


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
QFrame#browserRow { background:#1E293B; border:1px solid #334155; border-radius:6px; }
QLabel#statePill { background:#334155; border-radius:8px; padding:2px 8px; color:#E2E8F0; }
QLineEdit, QComboBox { background:#0B1220; border:1px solid #475569; border-radius:5px; padding:6px; color:#F8FAFC; }
QComboBox QAbstractItemView { background:#1E293B; color:#F8FAFC; selection-background-color:#2563EB; }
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
QTableWidget { background:#111C2E; alternate-background-color:#162033; border:1px solid #334155; gridline-color:#263449; }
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
    """開いた瞬間に、その時点で空きのプロファイルだけへ並べ直す選択肢。"""

    def __init__(self, rebuild):
        super().__init__()
        self._rebuild = rebuild

    def showPopup(self):
        self._rebuild(self)
        super().showPopup()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'Vanney v{VERSION}')
        self.resize(1240, 820)
        for icon_name in ('Vanney.png', 'Vanney.ico'):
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
        self.global_ip_label = QLabel('Global IP: 確認中…')
        self.global_ip_label.setStyleSheet('font-size:13px;color:#CBD5E1;')
        head_row.addWidget(self.global_ip_label)
        head_row.addStretch()
        subtitle = QLabel('Agentを入れたEdgeプロファイルだけを管理')
        subtitle.setObjectName('subtitle')
        head_row.addWidget(subtitle)
        layout.addLayout(head_row)

        browser_heading = QLabel('登録ブラウザ')
        browser_heading.setObjectName('section')
        layout.addWidget(browser_heading)
        self.browser_frame = QFrame()
        self.browser_frame.setObjectName('panel')
        self.browser_layout = QVBoxLayout(self.browser_frame)
        self.browser_layout.setContentsMargins(8, 6, 8, 6)
        self.browser_layout.setSpacing(4)
        layout.addWidget(self.browser_frame)

        input_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('URLを貼り付けてEnter、または「追加」')
        self.url_input.setFixedHeight(40)
        self.url_input.setStyleSheet('font-size:14px;padding:8px 10px;')
        self.url_input.returnPressed.connect(self.add_urls)
        add_button = QPushButton('追加')
        add_button.setObjectName('add')
        add_button.setFixedSize(118, 40)
        add_button.clicked.connect(self.add_urls)
        clear_button = QPushButton('完了などを消す')
        clear_button.setFixedHeight(40)
        clear_button.clicked.connect(self.clear_finished_jobs)
        input_row.addWidget(self.url_input, 1)
        input_row.addWidget(add_button)
        input_row.addWidget(clear_button)
        layout.addLayout(input_row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ['URL', '状態', 'ブラウザ', '進捗', '速度・終了', '操作'])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column, width in ((1, 78), (2, 150), (3, 235), (4, 185), (5, 205)):
            header.setSectionResizeMode(column, QHeaderView.Fixed)
            self.table.setColumnWidth(column, width)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)

        self.message = QLabel(
            '未処理のURLごとにブラウザを選んで「処理」を押してください。'
            'ページ操作は人手で進めます。保留は未処理へ戻し、'
            '中止はVanneyでの処理をやめます。')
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
        unmapped = [agent_id for agent_id, agent in store.agents.items()
                    if not agent.get('profile_dir')]
        if unmapped:
            self.profile_prompt_queue.extend(unmapped)
            QTimer.singleShot(300, self.prompt_next_profile)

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
        return f"仮{match.group(1)}" if match else (name or '仮')

    def jobs_for_agent(self, agent_id, statuses=None):
        return [job for job in store.jobs
                if job.get('agent_id') == agent_id
                and (statuses is None or job.get('status') in statuses)]

    def agent_state(self, agent_id):
        if not store.is_connected(agent_id):
            return '未接続'
        if self.jobs_for_agent(agent_id, {'downloading'}):
            return 'DL中'
        if self.jobs_for_agent(agent_id, {'processing'}):
            return '処理中'
        return '空き'

    def agent_is_idle(self, agent_id):
        return self.agent_state(agent_id) == '空き'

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
        if agent.get('ip_alert') == 'red':
            return 'red'
        if self.is_global_ip(agent.get('ip')):
            return 'yellow'
        return ''

    def refresh_browsers(self, force=False):
        with store.lock:
            agents = list(store.agents.values())
        signature = tuple(agent['id'] for agent in agents)
        if force or signature != self.browser_signature:
            self.browser_signature = signature
            while self.browser_layout.count():
                item = self.browser_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
            self.browser_widgets = {}
            if not agents:
                label = QLabel(
                    'まだ登録されたブラウザがありません。Edgeのプロファイルへ'
                    ' agent フォルダの Vanney Agent を入れてください。')
                label.setWordWrap(True)
                self.browser_layout.addWidget(label)
            for index, agent in enumerate(agents):
                widget = self.make_browser_widget(agent['id'], index)
                self.browser_widgets[agent['id']] = widget
                self.browser_layout.addWidget(widget['frame'])
        for agent in agents:
            self.update_browser_widget(agent)

    def make_browser_widget(self, agent_id, index=0):
        frame = QFrame()
        frame.setObjectName('browserRow')
        row = QHBoxLayout(frame)
        row.setContentsMargins(8, 3, 6, 3)
        row.setSpacing(8)
        dot = QLabel('●')
        name = QLabel()
        name.setStyleSheet('font-weight:bold;')
        name.setMinimumWidth(150)
        state = QLabel()
        state.setObjectName('statePill')
        state.setAlignment(Qt.AlignCenter)
        state.setMinimumWidth(58)
        address = QLabel()
        address.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        front = QPushButton('前面')
        front.setObjectName('front')
        front.setToolTip('このブラウザを前面に出す')
        front.clicked.connect(lambda _=False, aid=agent_id: self.focus_agent(aid))
        ip_button = QPushButton('IP')
        ip_button.setObjectName('ip')
        ip_button.setToolTip('出口IPと国を再確認する')
        ip_button.clicked.connect(lambda _=False, aid=agent_id: self.refresh_ip(aid))
        mapping = QPushButton('対応付け')
        mapping.setObjectName('mapping')
        mapping.setToolTip('Edgeのプロファイルを選んで対応付ける')
        mapping.clicked.connect(
            lambda _=False, aid=agent_id: self.choose_profile(aid))
        unregister = QPushButton('解除')
        unregister.setObjectName('unregister')
        unregister.setToolTip('Vanneyへの登録を解除する')
        unregister.clicked.connect(
            lambda _=False, aid=agent_id: self.unregister_agent(aid))
        for button in (front, ip_button, unregister):
            button.setFixedWidth(54)
        mapping.setFixedWidth(72)
        for widget in (dot, name, state, address, front, ip_button, mapping, unregister):
            row.addWidget(widget)
        return {'frame': frame, 'dot': dot, 'name': name, 'state': state,
                'address': address, 'front': front, 'ip': ip_button,
                'mapping': mapping}

    def ip_alert_tooltip(self, level, job_status=''):
        if level == 'red':
            return ('ダウンロードが止まりました／失敗しました。\n'
                    '「保留」で未処理へ戻すと、別のブラウザでリトライできます。')
        return 'Globalアドレスです。'

    def update_browser_widget(self, agent):
        widgets = self.browser_widgets.get(agent['id'])
        if not widgets:
            return
        state = self.agent_state(agent['id'])
        colors = {'空き': '#94A3B8', '処理中': '#38BDF8',
                  'DL中': '#22C55E', '未接続': '#475569'}
        alert = self.agent_alert(agent)
        if alert:
            dot_color = {'yellow': '#FACC15', 'red': '#EF4444'}[alert]
        elif agent.get('ip') and state != '未接続':
            dot_color = '#22C55E'
        else:
            dot_color = colors.get(state, '#64748B')
        widgets['dot'].setStyleSheet(f'color:{dot_color};font-size:16px;')
        widgets['dot'].setToolTip(
            self.ip_alert_tooltip(alert) if alert else state)
        widgets['name'].setText(
            self.agent_display_name(agent))
        widgets['name'].setToolTip(
            'Edgeのプロファイル名' if agent.get('profile_dir')
            else '対応付け前は仮名です。Edgeプロファイル名ではありません。')
        widgets['mapping'].setVisible(not agent.get('profile_dir'))
        widgets['state'].setText(state)
        if agent.get('ip'):
            address = agent['ip']
            if agent.get('country'):
                address += f" · {agent['country']}"
        elif agent.get('ip_error'):
            address = 'IP確認失敗'
        else:
            address = 'IP未確認'
        widgets['address'].setText(address)
        widgets['address'].setToolTip(address)
        connected = store.is_connected(agent['id'])
        widgets['front'].setEnabled(connected)
        widgets['ip'].setEnabled(connected)

    def focus_agent(self, agent_id):
        if store.is_connected(agent_id):
            allow_foreground()
            store.send_command(agent_id, {'type': 'focus'})
            self.message.setText(f'{self.agent_name(agent_id)} を前面に出しました。')

    def refresh_ip(self, agent_id):
        if store.is_connected(agent_id):
            with store.lock:
                agent = store.agents.get(agent_id)
                if agent:
                    agent['ip_ack_pending'] = True
            store.send_command(agent_id, {'type': 'report_ip'})
            self.message.setText(f'{self.agent_name(agent_id)} の出口IPを確認しています。')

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
                self.profile_prompt_active = True
                try:
                    self.choose_profile(agent_id)
                finally:
                    self.profile_prompt_active = False
                # キャンセルされたら、残りを続けて聞かない。
                with store.lock:
                    agent = store.agents.get(agent_id)
                if agent and not agent.get('profile_dir'):
                    self.profile_prompt_queue.clear()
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
            QMessageBox.warning(
                self, 'Vanney',
                'Edgeのプロファイル一覧を読めませんでした。'
                'Edgeを一度起動してから、もう一度お試しください。')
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
        label, ok = QInputDialog.getItem(
            self, 'Vanney',
            f'{temporary_name} は、どのEdgeプロファイルですか？\n'
            '一覧は、このPCのEdgeに作られているプロファイル名です。',
            labels, current_index, False)
        if not ok:
            return False
        profile = profiles[labels.index(label)]
        with store.lock:
            agent = store.agents.get(agent_id)
            if not agent:
                return False
            agent['profile_dir'] = profile['dir']
            agent['profile_name'] = profile['name']
            agent['name'] = profile['name']
            store.dirty = True
        store.save_settings()
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)
        self.message.setText(f"{profile['name']} として登録しました。")
        return True

    def unregister_agent(self, agent_id):
        name = self.agent_name(agent_id)
        answer = QMessageBox.question(
            self, 'Vanney',
            f'{name} の登録を解除しますか？\n'
            '処理中・DL中のURLは未処理へ戻ります。'
            '再登録するには、Agentのポップアップから登録し直してください。')
        if answer != QMessageBox.Yes:
            return
        for job in self.jobs_for_agent(agent_id, {'processing', 'downloading'}):
            job['status'] = 'unprocessed'
            job['agent_id'] = ''
            job['preferred_agent_id'] = ''
            job['started_at'] = 0
        with store.condition:
            store.blocked_agent_ids.add(agent_id)
            store.agents.pop(agent_id, None)
            store.commands.setdefault(agent_id, []).append({'type': 'disable'})
            store.condition.notify_all()
            store.dirty = True
        store.save_settings()
        self.refresh_profile_names()
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)
        unmapped = [agent_id for agent_id, agent in store.agents.items()
                    if not agent.get('profile_dir')]
        if unmapped:
            self.profile_prompt_queue.extend(unmapped)
            QTimer.singleShot(300, self.prompt_next_profile)
        self.message.setText(f'{name} の登録を解除しました。')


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
                QMessageBox.warning(
                    self, 'Vanney',
                    'http:// または https:// で始まるURLを入れてください。')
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
        self.message.setText(f'URLを{added}件追加しました。')

    def clear_finished_jobs(self):
        before = len(store.jobs)
        store.jobs = [job for job in store.jobs
                      if job.get('status') not in ('completed', 'cancelled', 'failed')]
        if len(store.jobs) != before:
            store.dirty = True
            store.save_settings()
            self.refresh_jobs(force=True)

    def job_signature_value(self):
        with store.lock:
            agents = tuple((agent['id'],
                            self.agent_display_name(agent),
                            self.agent_state(agent['id']))
                           for agent in store.agents.values())
        jobs = tuple((job.get('id'), job.get('status'), job.get('agent_id'),
                      job.get('filename'), job.get('ip_alert')) for job in store.jobs)
        return agents, jobs

    def refresh_jobs(self, force=False):
        signature = self.job_signature_value()
        if not force and signature == self.job_signature:
            self.update_job_rows()
            return
        self.job_signature = signature
        self.row_widgets = {}
        self.table.setRowCount(len(store.jobs))
        for row, job in enumerate(store.jobs):
            self.table.setRowHeight(row, 46)
            widgets = {}

            url_frame = QFrame()
            url_layout = QVBoxLayout(url_frame)
            url_layout.setContentsMargins(4, 2, 4, 2)
            url_layout.setSpacing(1)
            url_label = QLabel(job.get('url', ''))
            url_label.setToolTip(job.get('url', ''))
            filename_label = QLabel(job.get('filename', ''))
            filename_label.setStyleSheet('color:#94A3B8;font-size:11px;')
            filename_label.setToolTip(job.get('filename', ''))
            url_layout.addWidget(url_label)
            url_layout.addWidget(filename_label)
            self.table.setCellWidget(row, 0, url_frame)
            widgets['filename'] = filename_label

            status_frame = QFrame()
            status_layout = QHBoxLayout(status_frame)
            status_layout.setContentsMargins(2, 2, 2, 2)
            status_layout.setSpacing(3)
            alert_dot = QLabel('●')
            alert_dot.setStyleSheet('color:transparent;font-size:15px;')
            status_label = QLabel(STATUS_LABELS.get(job.get('status'), job.get('status', '')))
            status_label.setAlignment(Qt.AlignCenter)
            status_layout.addStretch()
            status_layout.addWidget(alert_dot)
            status_layout.addWidget(status_label)
            status_layout.addStretch()
            self.table.setCellWidget(row, 1, status_frame)
            widgets['status'] = status_label
            widgets['alert_dot'] = alert_dot

            if job.get('status') == 'unprocessed':
                combo = IdleComboBox(
                    lambda box, job_id=job['id']:
                    self.rebuild_idle_combo(box, job_id))
                self.rebuild_idle_combo(combo, job['id'])
                combo.currentIndexChanged.connect(
                    lambda _index, job_id=job['id'], box=combo:
                    self.preferred_agent_changed(job_id, box.currentData() or ''))
                self.table.setCellWidget(row, 2, combo)
                widgets['combo'] = combo
            else:
                browser_label = QLabel(self.agent_name(job.get('agent_id', '')))
                browser_label.setAlignment(Qt.AlignCenter)
                self.table.setCellWidget(row, 2, browser_label)
                widgets['browser'] = browser_label

            progress_frame = QFrame()
            progress_layout = QVBoxLayout(progress_frame)
            progress_layout.setContentsMargins(4, 4, 4, 2)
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
            widgets['bar'] = bar
            widgets['progress'] = progress_label

            rate_frame = QFrame()
            rate_layout = QVBoxLayout(rate_frame)
            rate_layout.setContentsMargins(4, 4, 4, 2)
            rate_layout.setSpacing(3)
            rate_top = QLabel('-')
            rate_bottom = QLabel('-')
            rate_bottom.setStyleSheet('color:#94A3B8;')
            rate_layout.addWidget(rate_top)
            rate_layout.addWidget(rate_bottom)
            self.table.setCellWidget(row, 4, rate_frame)
            widgets['rate_top'] = rate_top
            widgets['rate_bottom'] = rate_bottom

            actions = QFrame()
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(2, 4, 2, 4)
            action_layout.setSpacing(4)
            widgets['buttons'] = {}
            for key, label, handler in (
                    ('process', '処理', self.process_job),
                    ('front', '前面', self.front_job),
                    ('hold', '保留', self.hold_job),
                    ('cancel', '中止', self.cancel_job),
                    ('delete', '削除', self.delete_job)):
                button = QPushButton(label)
                button.setObjectName(key)
                button.clicked.connect(
                    lambda _=False, job_id=job['id'], fn=handler: fn(job_id))
                action_layout.addWidget(button)
                widgets['buttons'][key] = button
            action_layout.addStretch()
            self.table.setCellWidget(row, 5, actions)
            self.row_widgets[job['id']] = widgets
        self.update_job_rows()

    def idle_agents(self):
        with store.lock:
            agents = list(store.agents.values())
        return [agent for agent in agents
                if self.agent_state(agent['id']) == '空き']

    def rebuild_idle_combo(self, combo, job_id):
        job = self.find_job(job_id)
        preferred = (job or {}).get('preferred_agent_id') or ''
        idle = self.idle_agents()
        if preferred and preferred not in {a['id'] for a in idle}:
            preferred = ''
            if job:
                job['preferred_agent_id'] = ''
        combo.blockSignals(True)
        combo.clear()
        combo.addItem('空きあり' if idle else '空きなし', '')
        for agent in idle:
            combo.addItem(self.agent_display_name(agent), agent['id'])
        index = combo.findData(preferred) if preferred else 0
        combo.setCurrentIndex(max(0, index))
        combo.setEnabled(bool(idle))
        combo.blockSignals(False)

    def preferred_agent_changed(self, job_id, agent_id):
        job = self.find_job(job_id)
        if job:
            job['preferred_agent_id'] = agent_id
            self.update_job_rows()

    def download_for_job(self, job):
        return self.downloads.get(job.get('download_key') or '')

    def update_job_rows(self):
        for job in store.jobs:
            widgets = self.row_widgets.get(job.get('id'))
            if not widgets:
                continue
            status = job.get('status')
            widgets['status'].setText(STATUS_LABELS.get(status, status or ''))
            alert = job.get('ip_alert') if job.get('ip_alert') == 'red' else ''
            if not alert and status in ('processing', 'downloading', 'completed'):
                with store.lock:
                    job_agent = store.agents.get(job.get('agent_id')) or {}
                if self.is_global_ip(job_agent.get('ip')):
                    alert = 'yellow'
            status_colors = {
                'unprocessed': '#64748B', 'processing': '#38BDF8',
                'downloading': '#22C55E', 'completed': '#22C55E',
                'cancelled': '#64748B', 'failed': '#EF4444',
            }
            alert_color = {'yellow': '#FACC15', 'red': '#EF4444'}.get(
                alert, status_colors.get(status, '#64748B'))
            widgets['alert_dot'].setStyleSheet(
                f'color:{alert_color};font-size:15px;')
            widgets['alert_dot'].setToolTip(
                self.ip_alert_tooltip(alert, status) if alert else '')
            widgets['filename'].setText(job.get('filename', ''))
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
                widgets['progress'].setText(f'{format_bytes(received)} / 不明')
            elif status == 'processing':
                bar.setRange(0, 10000)
                bar.setValue(0)
                widgets['progress'].setText('ページ操作待ち')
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
                widgets['rate_top'].setText('完了')
                widgets['rate_bottom'].setText(format_clock(finished))
            elif status == 'failed':
                widgets['rate_top'].setText('失敗')
                widgets['rate_bottom'].setText((item or {}).get('error') or '-')
            elif status == 'cancelled':
                widgets['rate_top'].setText('中止')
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
                '' if can_process else '空きのプロファイルを選んでください。')
            attention = bool(job.get('attention')) and status == 'processing'
            if attention and self.tick_count % 2 == 0:
                buttons['front'].setStyleSheet(
                    'background:#F59E0B;color:#111827;font-weight:bold;')
            else:
                buttons['front'].setStyleSheet('')
            buttons['front'].setToolTip(
                '画面が変わりました。前面に出して確認してください。'
                if attention else '')
            buttons['front'].setVisible(status in ('processing', 'downloading'))
            buttons['front'].setEnabled(store.is_connected(job.get('agent_id', '')))
            buttons['hold'].setVisible(status in ('processing', 'cancelled', 'failed'))
            buttons['cancel'].setVisible(status in ('processing', 'downloading'))
            buttons['delete'].setVisible(
                status in ('unprocessed', 'completed', 'cancelled', 'failed'))

    def process_job(self, job_id):
        job = self.find_job(job_id)
        if not job or job.get('status') != 'unprocessed':
            return
        agent_id = job.get('preferred_agent_id') or ''
        if not agent_id or not self.agent_is_idle(agent_id):
            self.message.setText('空きのブラウザを選んでください。')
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
        store.dirty = True
        store.save_settings()
        allow_foreground()
        store.send_command(agent_id, {
            'type': 'open_url', 'job_id': job_id, 'url': job['url']})
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(
            f"{self.agent_name(agent_id)} でURLを開いています。ページ操作を進めてください。")

    def front_job(self, job_id):
        job = self.find_job(job_id)
        if job and job.get('attention'):
            job['attention'] = False
            store.dirty = True
        if not job or not store.is_connected(job.get('agent_id', '')):
            return
        if job.get('status') == 'downloading':
            command = {'type': 'focus_downloads'}
            text = 'ダウンロードタブを表示しました。'
        else:
            command = {'type': 'focus_url', 'job_id': job_id, 'url': job['url']}
            text = 'URLのタブを表示しました。'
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
        if previous_agent_id and not any(
                other.get('agent_id') == previous_agent_id
                and other.get('ip_alert')
                for other in store.jobs):
            with store.lock:
                agent = store.agents.get(previous_agent_id)
                if agent and agent.get('ip_alert') == 'red':
                    agent['ip_alert'] = ''
        store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(
            'URLを未処理へ戻しました。別のブラウザでリトライできます。')

    def cancel_job(self, job_id):
        job = self.find_job(job_id)
        if not job:
            return
        job['status'] = 'cancelled'
        job['finished_at'] = time.time()
        store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(
            'Vanneyでの処理を中止しました。ブラウザ側のタブやダウンロードは止めていません。')

    def delete_job(self, job_id):
        store.jobs = [job for job in store.jobs if job.get('id') != job_id]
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
                f'{self.agent_name(agent_id)} が登録されました。')
            if agent_id not in self.profile_prompt_queue:
                self.profile_prompt_queue.append(agent_id)
            QTimer.singleShot(100, self.prompt_next_profile)
            return
        if event_type == 'window':
            self.refresh_browsers()
            self.refresh_jobs()
            return
        if event_type == 'enqueued':
            self.refresh_jobs(force=True)
            self.message.setText('送信専用ブラウザからURLを受け取り、未処理へ追加しました。')
            return
        if event_type == 'global_ip':
            ips = [normalize_ip(ip) for ip in data.get('ips') or [] if ip]
            if ips:
                self.global_ips = set(ips)
                v4 = next((ip for ip in ips if ':' not in ip), '取得失敗')
                v6 = next((ip for ip in ips if ':' in ip), '取得失敗')
                self.global_ip_label.setText(
                    f'Global IP: {v4} / {v6}')
                self.global_ip_label.setToolTip(' / '.join(ips))
            else:
                self.global_ip_label.setText('Global IP: 確認失敗')
            self.refresh_browsers()
            self.refresh_jobs(force=True)
            return
        if event_type == 'ip':
            changed = False
            acknowledged = False
            with store.lock:
                agent = store.agents.get(agent_id)
                if agent:
                    if data.get('error'):
                        agent['ip_error'] = str(data['error'])
                        agent['ip_ack_pending'] = False
                    else:
                        old_ip = agent.get('ip') or ''
                        new_ip = data.get('ip', '')
                        changed = bool(old_ip and new_ip and old_ip != new_ip)
                        if agent.get('ip_ack_pending'):
                            acknowledged = True
                            agent['ip_ack_pending'] = False
                        # 黄色は保存せず、Globalアドレスとの一致で表示時に判定する。
                        if agent.get('ip_alert') == 'yellow':
                            agent['ip_alert'] = ''
                        agent['ip'] = new_ip
                        agent['country'] = data.get('country', '')
                        agent['ip_error'] = ''
                    agent['ip_updated_at'] = time.time()
                    store.dirty = True
            if changed:
                with store.lock:
                    current_ip = (store.agents.get(agent_id) or {}).get('ip', '')
                if self.is_global_ip(current_ip):
                    self.message.setText(
                        f'{self.agent_name(agent_id)} の出口IPはGlobalアドレスです。')
                else:
                    self.message.setText(
                        f'{self.agent_name(agent_id)} の出口IPが変わりました。')
                self.refresh_jobs(force=True)
            elif acknowledged:
                self.message.setText(
                    f'{self.agent_name(agent_id)} のIPを確認しました。')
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
                self.message.setText(
                    f"{self.agent_name(agent_id)} でURLを開きました。操作待ちです。")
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
                self.message.setText(
                    f"URLを開けませんでした: {data.get('error', '不明なエラー')}")
            return
        if event_type == 'url_changed':
            job = self.find_job(data.get('job_id', ''))
            new_url = str(data.get('url') or '')
            if (job and job.get('status') == 'processing' and new_url
                    and new_url != job.get('current_url')):
                job['current_url'] = new_url
                job['attention'] = True
                store.dirty = True
                self.message.setText(
                    f"{self.agent_name(agent_id)} の画面が変わりました。"
                    '「前面」で確認してください。')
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
                'url': item['url'] or item['filename'] or '(ダウンロード)',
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
            }
            store.jobs.append(job)
            structural_change = True

        if job is not None:
            job['filename'] = item['filename'] or job.get('filename', '')
            if job.get('status') != 'cancelled':
                if item['state'] == 'in_progress':
                    if job.get('status') != 'downloading':
                        structural_change = True
                    job['status'] = 'downloading'
                elif item['state'] == 'complete':
                    if job.get('status') != 'completed':
                        structural_change = True
                    job['status'] = 'completed'
                    job['finished_at'] = completed_at or now
                elif item['state'] == 'interrupted':
                    if job.get('status') != 'failed':
                        structural_change = True
                    job['status'] = 'failed'
                    job['finished_at'] = now
                    job['ip_alert'] = 'red'
                    structural_change = True
                    with store.lock:
                        agent = store.agents.get(agent_id)
                        if agent:
                            agent['ip_alert'] = 'red'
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
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    except OSError as error:
        QMessageBox.critical(
            window, 'Vanney',
            f'通信ポート {PORT} を開けませんでした。\n'
            f'Vanneyが既に起動していないか確認してください。\n{error}')
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window.show()
    sys.exit(app.exec())
