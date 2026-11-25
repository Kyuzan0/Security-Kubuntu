"""Main window and navigation rail for Security Manager."""

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app.pages import DashboardPage, FacePage, FingerprintPage, KWalletPage, PolicyPage
from backends.fprint_dbus import FingerprintService, create_finger_names
from backends.howdy_runner import HowdyRunner
from backends.kwallet_runner import KWalletRunner
from backends.policy_client import PolicyClient
from ui.theme import label, set_prop
from ui.widgets import security_icon


class SensorMutex(QObject):
    changed = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.owner = ""

    def is_locked(self) -> bool:
        return bool(self.owner)

    def lock(self, owner: str) -> bool:
        if self.owner:
            return False
        self.owner = owner
        self.changed.emit(True)
        return True

    def unlock(self):
        if self.owner:
            self.owner = ""
            self.changed.emit(False)


class SecurityManagerWindow(QMainWindow):
    NAV_ITEMS = (
        ("dashboard", "Dashboard"),
        ("fingerprint", "Fingerprints"),
        ("face", "Face Recognition"),
        ("policy", "Auth Policies"),
        ("kwallet", "KWallet Unlock"),
    )

    def __init__(self, initial_page: str = "dashboard", auto_probe: bool = True):
        super().__init__()
        self.setWindowTitle("Security Manager")
        self.setWindowIcon(QIcon(security_icon()))
        self.resize(1040, 650)
        self.setMinimumSize(840, 540)

        self.sensor_mutex = SensorMutex(self)
        self.fp_service = FingerprintService(self)
        self.fp_names = create_finger_names()
        self.howdy_runner = HowdyRunner(self)
        self.kwallet_runner = KWalletRunner(self)
        self.policy_client = PolicyClient(self)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left navigation rail
        rail = QFrame()
        rail.setProperty("navrail", True)
        rail.setFixedWidth(215)
        rail_layout = QVBoxLayout(rail)
        rail_layout.setContentsMargins(14, 22, 14, 18)
        rail_layout.setSpacing(8)

        brand = label("Security", "heading")
        sub = label("Kubuntu Biometrics", "small")
        rail_layout.addWidget(brand)
        rail_layout.addWidget(sub)
        rail_layout.addSpacing(12)

        self._nav_buttons = {}
        for key, text in self.NAV_ITEMS:
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("nav", True)
            btn.setProperty("active", False)
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate(k))
            rail_layout.addWidget(btn)
            self._nav_buttons[key] = btn

        rail_layout.addStretch()
        root_layout.addWidget(rail)

        # Pages stack
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage(self.navigate, self)
        self.fingerprint_page = FingerprintPage(self.fp_service, self.fp_names, self.sensor_mutex, self)
        self.face_page = FacePage(self.howdy_runner, self)
        self.policy_page = PolicyPage(self.policy_client, self)
        self.kwallet_page = KWalletPage(self.kwallet_runner, self.sensor_mutex, self)

        self._pages = {
            "dashboard": self.dashboard_page,
            "fingerprint": self.fingerprint_page,
            "face": self.face_page,
            "policy": self.policy_page,
            "kwallet": self.kwallet_page,
        }
        for key, _ in self.NAV_ITEMS:
            self.stack.addWidget(self._pages[key])
        root_layout.addWidget(self.stack, 1)

        # Wire cross-page state updates
        self.dashboard_page.refresh_button.clicked.connect(self.refresh_all)
        self.fp_service.inventory_changed.connect(self._on_fp_inventory)
        self.howdy_runner.models_loaded.connect(self._on_howdy_loaded)
        self.policy_client.operation_finished.connect(lambda *_args: self._refresh_dashboard_policies())
        self.sensor_mutex.changed.connect(lambda _locked: self._sync_mutex_controls())

        self.navigate(initial_page if initial_page in self._pages else "dashboard")
        self._refresh_dashboard_policies()
        self.kwallet_page.refresh_state(False)

        if auto_probe:
            QTimer.singleShot(0, self.refresh_all)

    def navigate(self, key: str):
        if key not in self._pages:
            key = "dashboard"
        self.stack.setCurrentWidget(self._pages[key])
        for nav_key, btn in self._nav_buttons.items():
            set_prop(btn, "active", nav_key == key)

    def refresh_all(self):
        self.fp_service.refresh()
        self.face_page.reload()
        self.policy_page.reload()
        self._refresh_dashboard_policies()

    def _on_fp_inventory(self, inventory):
        fp_ready = bool(inventory.path and inventory.fingers)
        self.dashboard_page.update_fingerprint(inventory)
        self.kwallet_page.refresh_state(fp_ready)
        wallet_ok, wallet_msg = KWalletRunner.wallet_status()
        self.dashboard_page.update_kwallet(wallet_ok, wallet_msg, fp_ready)

    def _on_howdy_loaded(self, entries, _revision, info):
        self.dashboard_page.update_face(entries, info)

    def _refresh_dashboard_policies(self):
        self.dashboard_page.update_policies(self.policy_client.read_state())

    def _sync_mutex_controls(self):
        self.fingerprint_page.controls()
        self.kwallet_page._update_buttons()
