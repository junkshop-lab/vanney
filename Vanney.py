import json, os, re, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QTableWidget, QHeaderView, QMessageBox, QGridLayout,
    QComboBox, QProgressBar, QInputDialog, QSizePolicy
)

VERSION = '1.0.0'
BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
HISTORY_FILE = os.path.join(BASE, 'download-history.json')
SETTINGS_FILE = os.path.join(BASE, 'settings.json')
HISTORY_SECONDS = 24 * 60 * 60
SPEED_WINDOW_SECONDS = 30
AGENT_ID_RE = re.compile(r'^[A-Za-z0-9-]{8,80}$')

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
                    'created_at': time.time(),
                    'last_seen': time.time(),
                    'ip': '',
                    'country': '',
                    'ip_error': '',
                    'ip_updated_at': 0,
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
        if self.path not in ('/events', '/report'):
            self.send_json({'ok': False, 'error': 'not found'}, 404)
            return
        length = int(self.headers.get('Content-Length', 0))
        try:
            data = json.loads(self.rfile.read(length) or b'{}')
        except Exception:
            data = {}
        if data.get('browser') != 'edge':
            self.send_json({'ok': True, 'ignored': True})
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



class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'Vanney v{VERSION}')
        self.resize(1240, 760)
        self.started_at = time.time()
        self.downloads = {}
        self.speed_samples = {}
        self.browser_widgets = {}
        self.row_widgets = {}
        self.browser_signature = None
        self.job_signature = None
        self.load_history()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(7)

        head_row = QHBoxLayout()
        head = QLabel('Vanney')
        head.setStyleSheet('font-size:20px;font-weight:bold;')
        head_row.addWidget(head)
        head_row.addStretch()
        head_row.addWidget(QLabel('Agentを入れたEdgeプロフィールだけを管理'))
        layout.addLayout(head_row)

        self.browser_frame = QFrame()
        self.browser_frame.setFrameShape(QFrame.StyledPanel)
        self.browser_grid = QGridLayout(self.browser_frame)
        self.browser_grid.setContentsMargins(8, 6, 8, 6)
        self.browser_grid.setHorizontalSpacing(18)
        self.browser_grid.setVerticalSpacing(4)
        layout.addWidget(self.browser_frame)

        input_row = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('URLを貼り付けてEnter、または「追加」')
        self.url_input.returnPressed.connect(self.add_urls)
        add_button = QPushButton('追加')
        add_button.clicked.connect(self.add_urls)
        clear_button = QPushButton('完了などを消す')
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
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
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
            return agent.get('name') or '未登録'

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

    def refresh_browsers(self, force=False):
        with store.lock:
            agents = list(store.agents.values())
        signature = tuple(agent['id'] for agent in agents)
        if force or signature != self.browser_signature:
            self.browser_signature = signature
            while self.browser_grid.count():
                item = self.browser_grid.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
            self.browser_widgets = {}
            if not agents:
                label = QLabel(
                    'まだ登録されたブラウザがありません。Edgeのプロフィールへ'
                    ' agent フォルダの Vanney Agent を入れてください。')
                label.setWordWrap(True)
                self.browser_grid.addWidget(label, 0, 0)
            for index, agent in enumerate(agents):
                widget = self.make_browser_widget(agent['id'])
                self.browser_widgets[agent['id']] = widget
                self.browser_grid.addWidget(widget['frame'], index // 2, index % 2)
            self.browser_grid.setColumnStretch(0, 1)
            self.browser_grid.setColumnStretch(1, 1)
        for agent in agents:
            self.update_browser_widget(agent)

    def make_browser_widget(self, agent_id):
        frame = QFrame()
        row = QHBoxLayout(frame)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        dot = QLabel('●')
        name = QLabel()
        name.setStyleSheet('font-weight:bold;')
        name.setMinimumWidth(72)
        state = QLabel()
        state.setMinimumWidth(42)
        address = QLabel()
        address.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        front = QPushButton('前面')
        front.setToolTip('このブラウザを前面に出す')
        front.clicked.connect(lambda _=False, aid=agent_id: self.focus_agent(aid))
        ip_button = QPushButton('IP')
        ip_button.setToolTip('出口IPと国を再確認する')
        ip_button.clicked.connect(lambda _=False, aid=agent_id: self.refresh_ip(aid))
        rename = QPushButton('名前')
        rename.setToolTip('Vanneyでの表示名を変える')
        rename.clicked.connect(lambda _=False, aid=agent_id: self.rename_agent(aid))
        unregister = QPushButton('解除')
        unregister.setToolTip('Vanneyへの登録を解除する')
        unregister.clicked.connect(
            lambda _=False, aid=agent_id: self.unregister_agent(aid))
        for button in (front, ip_button, rename, unregister):
            button.setFixedWidth(54)
        for widget in (dot, name, state, address, front, ip_button, rename, unregister):
            row.addWidget(widget)
        return {'frame': frame, 'dot': dot, 'name': name, 'state': state,
                'address': address, 'front': front, 'ip': ip_button}

    def update_browser_widget(self, agent):
        widgets = self.browser_widgets.get(agent['id'])
        if not widgets:
            return
        state = self.agent_state(agent['id'])
        colors = {'空き': '#22a06b', '処理中': '#e69c00',
                  'DL中': '#2878d8', '未接続': '#9aa0a6'}
        widgets['dot'].setStyleSheet(f"color:{colors.get(state, '#9aa0a6')};")
        widgets['name'].setText(agent.get('name') or 'Vanney')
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
            store.send_command(agent_id, {'type': 'focus'})
            self.message.setText(f'{self.agent_name(agent_id)} を前面に出しました。')

    def refresh_ip(self, agent_id):
        if store.is_connected(agent_id):
            store.send_command(agent_id, {'type': 'report_ip'})
            self.message.setText(f'{self.agent_name(agent_id)} の出口IPを確認しています。')

    def rename_agent(self, agent_id):
        with store.lock:
            agent = store.agents.get(agent_id)
            if not agent:
                return
            current = agent.get('name', '')
        name, ok = QInputDialog.getText(
            self, 'Vanney', '表示名', text=current)
        name = name.strip()
        if not ok or not name:
            return
        with store.lock:
            if any(other.get('name') == name
                   for other_id, other in store.agents.items()
                   if other_id != agent_id):
                QMessageBox.warning(self, 'Vanney', '同じ名前のブラウザがあります。')
                return
            store.agents[agent_id]['name'] = name
            store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)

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
        self.refresh_browsers(force=True)
        self.refresh_jobs(force=True)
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
            agents = tuple((agent['id'], agent.get('name', ''),
                            self.agent_state(agent['id']))
                           for agent in store.agents.values())
        jobs = tuple((job.get('id'), job.get('status'), job.get('agent_id'),
                      job.get('filename')) for job in store.jobs)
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
            filename_label.setStyleSheet('color:gray;font-size:11px;')
            filename_label.setToolTip(job.get('filename', ''))
            url_layout.addWidget(url_label)
            url_layout.addWidget(filename_label)
            self.table.setCellWidget(row, 0, url_frame)
            widgets['filename'] = filename_label

            status_label = QLabel(STATUS_LABELS.get(job.get('status'), job.get('status', '')))
            status_label.setAlignment(Qt.AlignCenter)
            self.table.setCellWidget(row, 1, status_label)
            widgets['status'] = status_label

            if job.get('status') == 'unprocessed':
                combo = QComboBox()
                with store.lock:
                    agents = list(store.agents.values())
                if not agents:
                    combo.addItem('登録なし', '')
                for agent in agents:
                    state = self.agent_state(agent['id'])
                    combo.addItem(f"{agent.get('name', 'Vanney')}（{state}）", agent['id'])
                    if state != '空き':
                        item = combo.model().item(combo.count() - 1)
                        if item:
                            item.setEnabled(False)
                preferred = job.get('preferred_agent_id') or ''
                index = combo.findData(preferred)
                if index >= 0:
                    combo.setCurrentIndex(index)
                else:
                    for candidate in range(combo.count()):
                        agent_id = combo.itemData(candidate)
                        if agent_id and self.agent_is_idle(agent_id):
                            combo.setCurrentIndex(candidate)
                            job['preferred_agent_id'] = agent_id
                            break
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
            rate_bottom.setStyleSheet('color:gray;')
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
                button.clicked.connect(
                    lambda _=False, job_id=job['id'], fn=handler: fn(job_id))
                action_layout.addWidget(button)
                widgets['buttons'][key] = button
            action_layout.addStretch()
            self.table.setCellWidget(row, 5, actions)
            self.row_widgets[job['id']] = widgets
        self.update_job_rows()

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
            widgets['filename'].setText(job.get('filename', ''))
            item = self.download_for_job(job)
            bar = widgets['bar']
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

            buttons = widgets['buttons']
            preferred = job.get('preferred_agent_id') or ''
            buttons['process'].setVisible(status == 'unprocessed')
            buttons['process'].setEnabled(bool(preferred) and self.agent_is_idle(preferred))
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
        store.dirty = True
        store.save_settings()
        store.send_command(agent_id, {
            'type': 'open_url', 'job_id': job_id, 'url': job['url']})
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText(
            f"{self.agent_name(agent_id)} でURLを開いています。ページ操作を進めてください。")

    def front_job(self, job_id):
        job = self.find_job(job_id)
        if not job or not store.is_connected(job.get('agent_id', '')):
            return
        if job.get('status') == 'downloading':
            command = {'type': 'focus_downloads'}
            text = 'ダウンロードタブを表示しました。'
        else:
            command = {'type': 'focus_url', 'job_id': job_id, 'url': job['url']}
            text = 'URLのタブを表示しました。'
        store.send_command(job['agent_id'], command)
        self.message.setText(text)

    def hold_job(self, job_id):
        job = self.find_job(job_id)
        if not job:
            return
        job['status'] = 'unprocessed'
        job['agent_id'] = ''
        job['preferred_agent_id'] = ''
        job['started_at'] = 0
        job['finished_at'] = 0
        # 中止・失敗したダウンロードとの結び付きは外し、別のブラウザで
        # 処理し直せるようにする。
        job['download_key'] = ''
        job['filename'] = ''
        store.dirty = True
        store.save_settings()
        self.refresh_browsers()
        self.refresh_jobs(force=True)
        self.message.setText('URLを未処理へ戻しました。')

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
            return
        if event_type == 'window':
            self.refresh_browsers()
            self.refresh_jobs()
            return
        if event_type == 'ip':
            with store.lock:
                agent = store.agents.get(agent_id)
                if agent:
                    if data.get('error'):
                        agent['ip_error'] = str(data['error'])
                    else:
                        agent['ip'] = data.get('ip', '')
                        agent['country'] = data.get('country', '')
                        agent['ip_error'] = ''
                    agent['ip_updated_at'] = time.time()
                    store.dirty = True
            self.refresh_browsers()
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
            store.dirty = True

        self.save_history()
        self.refresh_browsers()
        if structural_change:
            store.save_settings()
            self.refresh_jobs(force=True)
        else:
            self.update_job_rows()

    def tick(self):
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
