"""Compact dark blue, slate grey, and white theme with fine panel borders."""
from pathlib import Path

INK = '#ffffff'
MUTED = '#9aa8bc'
LINE = '#2b3b55'

STYLE = '''
QWidget { background:#111c30; color:#ffffff; font-family:"Segoe UI"; font-size:12px; }
QWidget#FleetRoot { background:#0a111f; }
QLabel { background:transparent; }
QLabel#Brand { font-size:20px; font-weight:700; color:#ffffff; }
QLabel#VersionBadge { background:#182640; color:#cbd5e1; border:1px solid #364968;
 border-radius:5px; padding:2px 7px; font-size:11px; font-weight:600; }
QDialog { background:#111c30; }
QLabel#SectionTitle { font-size:15px; font-weight:600; color:#ffffff; }
QLabel#Muted { color:#9aa8bc; }
QLabel#Good { color:#6ee7b7; font-weight:600; }
QLabel#Warn { color:#f3cf88; }
QLabel#Bad { color:#ff8a92; font-weight:600; }
QFrame#Panel { background:#111c30; border:1px solid #2b3b55; border-radius:10px; }
QFrame#SubPanel { background:#0d1626; border:1px solid #24344d; border-radius:8px; }
QFrame#RoverCard { background:#132036; border:1px solid #2b3b55; border-radius:8px; }
QFrame#RoverCard[selected="true"] { border:1px solid #4f86f7; background:#172947; }
QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit {
 background:#182640; color:#ffffff; border:1px solid #364968; border-radius:6px;
 padding:6px 9px; min-height:20px; selection-background-color:#2563eb; selection-color:#ffffff; }
QPushButton { font-weight:500; }
QPushButton:hover { background:#213354; border-color:#64748b; }
QPushButton:pressed { background:#283d63; }
QPushButton:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QLineEdit:focus {
 border:1px solid #93c5fd; }
QPushButton#Primary,QPushButton#Apply { background:#1d4ed8; color:#ffffff; border-color:#4f86f7; }
QPushButton#Primary:hover,QPushButton#Apply:hover { background:#2563eb; border-color:#93c5fd; }
QPushButton#Primary:pressed,QPushButton#Apply:pressed { background:#1e40af; }
QPushButton#Danger { background:#2e1c24; color:#ffb3b8; border-color:#8c4755; }
QPushButton#Danger:hover { background:#3f2430; border-color:#ffb3b8; }
QPushButton#Hold { background:#2e281d; color:#f3cf88; border-color:#8a6f3d; }
QPushButton#Hold:hover { background:#423825; border-color:#f3cf88; }
QPushButton#Disclosure { text-align:left; background:#152238; color:#e2e8f0; }
QPushButton#Disclosure:checked { background:#1d3154; border-color:#4f86f7; color:#ffffff; }
QFrame#RoverCard QPushButton { padding:4px 7px; min-height:18px; }
QPushButton#RoverSelect { text-align:left; background:transparent; border:0; color:#ffffff;
 font-size:14px; font-weight:600; padding:2px 3px; min-height:20px; }
QPushButton:disabled,QPushButton#Primary:disabled,QPushButton#Danger:disabled,QPushButton#Hold:disabled {
 background:#131e33; color:#64748b; border-color:#23324d; }
QComboBox { padding-right:24px; }
QComboBox::drop-down { border:0; width:22px; }
QComboBox QAbstractItemView { background:#152238; color:#ffffff; selection-background-color:#1d4ed8;
 selection-color:#ffffff; border:1px solid #364968; padding:4px; }
QCheckBox { background:transparent; color:#e2e8f0; spacing:7px; min-height:22px; }
QCheckBox::indicator { width:14px; height:14px; border:1px solid #64748b; border-radius:3px; background:#0d1626; }
QCheckBox::indicator:checked { background:#1d4ed8; border-color:#93c5fd; }
QSlider::groove:horizontal { height:4px; background:#2b3b55; border-radius:2px; }
QSlider::sub-page:horizontal { background:#2563eb; border-radius:2px; }
QSlider::handle:horizontal { width:14px; height:14px; margin:-5px 0; border-radius:7px;
 background:#ffffff; border:2px solid #2563eb; }
QSlider::handle:horizontal:disabled { background:#64748b; border-color:#364968; }
QScrollArea,QStackedWidget { border:0; background:transparent; }
QScrollArea > QWidget > QWidget { background:transparent; }
QScrollBar:vertical { background:#0a111f; width:8px; margin:0; }
QScrollBar::handle:vertical { background:#3b4f70; border-radius:4px; min-height:28px; }
QScrollBar::handle:vertical:hover { background:#64748b; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical { background:none; }
QSplitter::handle { background:#0a111f; width:10px; }
QSplitter::handle:hover { background:#364968; }
QListWidget,QPlainTextEdit,QTableWidget { background:#0d1626; color:#f8fafc; border:1px solid #2b3b55;
 border-radius:6px; selection-background-color:#1e3a6e; selection-color:#ffffff; }
QListWidget::item { padding:7px 5px; border-bottom:1px solid #1e2d47; }
QListWidget::item:selected { background:#1e3a6e; color:#ffffff; }
QHeaderView::section { background:#182640; color:#cbd5e1; border:0; padding:8px; }
QToolTip { background:#1e3357; color:#ffffff; border:1px solid #4f86f7; padding:6px; }
'''

_ASSETS = (Path(__file__).parent/'assets').as_posix()
STYLE += f'''
QCheckBox::indicator:checked {{ image:url("{_ASSETS}/check.svg"); }}
QComboBox::down-arrow {{ image:url("{_ASSETS}/chevron.svg"); width:12px; height:12px; }}
QSpinBox::up-button,QDoubleSpinBox::up-button {{ width:18px; border-left:1px solid #364968; }}
QSpinBox::down-button,QDoubleSpinBox::down-button {{ width:18px; border-left:1px solid #364968; }}
QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {{ image:url("{_ASSETS}/chevron-up.svg"); width:10px; height:10px; }}
QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {{ image:url("{_ASSETS}/chevron.svg"); width:10px; height:10px; }}
'''

MENU_STYLE = '''
QMenu { background:#152238; color:#ffffff; border:1px solid #364968;
 border-radius:8px; padding:6px 0; font-size:13px; }
QMenu::item { padding:9px 16px; min-width:190px; }
QMenu::item:selected { background:#1d4ed8; color:#ffffff; }
QMenu::item:disabled { color:#64748b; }
QMenu::separator { height:1px; background:#2b3b55; margin:6px 12px; }
'''
