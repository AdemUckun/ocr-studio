"""Appearance themes for the main window and its child dialogs."""

STYLE = """
QMainWindow, QWidget { background: #f2f5f8; color: #21354b; font-family: 'Noto Sans', 'DejaVu Sans'; font-size: 10pt; }
QLabel#pageTitle { color: #163755; font-size: 23pt; font-weight: 700; }
QLabel#subtitle { color: #62788d; font-size: 10pt; }
QLabel#sectionTitle { color: #163755; font-size: 13pt; font-weight: 700; }
QLabel#status { color: #176b79; background: #e2f2f2; border-radius: 6px; padding: 9px 12px; }
QPushButton { background: #e5ebf1; border: 1px solid #c5d3df; border-radius: 5px; padding: 7px 12px; color: #23425b; }
QPushButton:hover { background: #d6e8ee; border-color: #64a8b2; }
QPushButton:pressed { background: #c2dde2; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTextEdit:focus { border: 2px solid #278a98; }
QLineEdit, QComboBox, QSpinBox, QTextEdit, QListWidget { background: white; border: 1px solid #c6d4df; border-radius: 4px; padding: 5px; selection-background-color: #307e8c; }
QTabWidget::pane { background: #fff; border: 1px solid #c6d4df; }
QTabBar::tab { background: #dfe8ef; padding: 8px 16px; border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:selected { background: white; color: #136c7b; font-weight: 700; }
QScrollArea { border: 0; }
QCheckBox::indicator, QListWidget::indicator { width: 16px; height: 16px; border: 1px solid #71899b; border-radius: 3px; background: white; }
QProgressBar { background: #d7e9ec; border: 0; border-radius: 2px; }
QProgressBar::chunk { background: #238c98; border-radius: 2px; }
"""


LIGHT_STYLE = STYLE

DARK_STYLE = """
QMainWindow, QWidget { background: #18232f; color: #e0eaf0; font-family: 'Noto Sans', 'DejaVu Sans'; font-size: 10pt; }
QLabel#pageTitle { color: #edf7fb; font-size: 23pt; font-weight: 700; }
QLabel#subtitle { color: #aec2ce; font-size: 10pt; }
QLabel#sectionTitle { color: #d2eff1; font-size: 13pt; font-weight: 700; }
QLabel#status { color: #d3f3f1; background: #22515b; border-radius: 6px; padding: 9px 12px; }
QPushButton { background: #2d4251; border: 1px solid #597282; border-radius: 5px; padding: 7px 12px; color: #edf7fb; }
QPushButton:hover { background: #3a6070; border-color: #82c3cb; }
QPushButton:pressed { background: #215864; }
QPushButton:disabled { color: #8496a2; background: #26323c; border-color: #41515c; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QCheckBox:focus { border: 2px solid #80d6db; }
QLineEdit, QComboBox, QSpinBox, QTextEdit, QListWidget, QTableWidget { background: #101a24; color: #e0eaf0; border: 1px solid #5b7282; border-radius: 4px; padding: 5px; selection-background-color: #347987; selection-color: white; placeholder-text-color: #a9bdc9; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QTextEdit:disabled, QListWidget:disabled, QCheckBox:disabled { color: #90a1ad; background: #26323c; }
QComboBox QAbstractItemView { background: #202f3c; color: #e0eaf0; selection-background-color: #347987; }
QTableWidget { alternate-background-color: #243543; gridline-color: #506675; }
QHeaderView::section { background: #2d4251; color: #e0eaf0; border: 1px solid #506675; padding: 4px; }
QTabWidget::pane { background: #202f3c; border: 1px solid #5b7282; }
QTabBar::tab { background: #293c4a; color: #c6d6e0; padding: 8px 16px; border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:selected { background: #202f3c; color: #9ce3e5; font-weight: 700; }
QScrollArea { border: 0; }
QCheckBox::indicator, QListWidget::indicator { width: 16px; height: 16px; border: 1px solid #9aafbd; border-radius: 3px; background: #1c2d39; }
QProgressBar { background: #324a57; border: 0; border-radius: 2px; }
QProgressBar::chunk { background: #69c5cc; border-radius: 2px; }
QMenu { background: #202f3c; color: #e0eaf0; border: 1px solid #5b7282; }
QMenu::item:selected { background: #347987; color: white; }
QToolTip { background: #e0eaf0; color: #18232f; border: 1px solid #5b7282; }
"""

THEMES = {'light': LIGHT_STYLE, 'dark': DARK_STYLE}


def stylesheet(theme, check_icon):
    """Generate a complete stylesheet, rejecting invalid theme identifiers."""
    if theme not in THEMES:
        raise ValueError(f'Unknown theme: {theme}')
    return THEMES[theme] + ("\nQCheckBox::indicator:checked, QListWidget::indicator:checked "
                            "{{ image: url('{}'); }}".format(check_icon))
