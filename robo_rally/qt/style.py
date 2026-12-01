# Auteur : Sydney
FOND = "#171a21"
PANNEAU = "#222731"
BORDURE = "#333a47"
TEXTE = "#e6e9ef"
TEXTE_DOUX = "#9aa3b2"
ACCENT = "#3b82f6"

COULEUR_PERCEPTRON = "#338ced"
COULEUR_ORACLE = "#e76624"

COULEUR_EQUIPE = {1: "#3b82f6", 2: "#ef4444"}

FEUILLE_DE_STYLE = f"""
QWidget {{
    background-color: {FOND};
    color: {TEXTE};
    font-size: 13px;
}}
QGroupBox {{
    background-color: {PANNEAU};
    border: 1px solid {BORDURE};
    border-radius: 10px;
    margin-top: 14px;
    padding: 12px 10px 10px 10px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: {TEXTE_DOUX};
}}
QGroupBox QLabel, QGroupBox QCheckBox {{
    background-color: transparent;
    font-weight: normal;
}}
QLabel#titre {{
    font-size: 22px;
    font-weight: bold;
}}
QLabel#sous_titre {{
    color: {TEXTE_DOUX};
}}
QLabel#explication {{
    background-color: {PANNEAU};
    border: 1px solid {BORDURE};
    border-radius: 10px;
    padding: 12px;
    font-size: 14px;
    line-height: 150%;
}}
QLabel#statut {{
    background-color: {PANNEAU};
    border: 1px solid {BORDURE};
    border-radius: 12px;
    padding: 4px 12px;
}}
QPushButton {{
    background-color: #2d3442;
    border: 1px solid {BORDURE};
    border-radius: 7px;
    padding: 7px 14px;
}}
QPushButton:hover {{
    background-color: #39414f;
}}
QPushButton:pressed {{
    background-color: #20252e;
}}
QPushButton:disabled {{
    color: #5d6573;
}}
QPushButton:checked {{
    background-color: #b45309;
    border-color: #d97706;
}}
QPushButton#principal {{
    background-color: {ACCENT};
    border: none;
    font-weight: bold;
}}
QPushButton#principal:hover {{
    background-color: #2563eb;
}}
QPushButton#principal:disabled {{
    background-color: #2d3442;
    color: #5d6573;
}}
QPushButton#carte {{
    background-color: #2a3140;
    padding: 10px 6px;
}}
QPushButton#carte:disabled {{
    background-color: #1c2029;
    color: #4b5260;
}}
QComboBox, QSpinBox, QLineEdit {{
    background-color: #1b1f27;
    border: 1px solid {BORDURE};
    border-radius: 6px;
    padding: 5px 8px;
}}
QComboBox QAbstractItemView {{
    background-color: #1b1f27;
    selection-background-color: {ACCENT};
}}
QTabWidget::pane {{
    border: 1px solid {BORDURE};
    border-radius: 8px;
    background-color: {PANNEAU};
}}
QTabBar::tab {{
    background-color: transparent;
    color: {TEXTE_DOUX};
    padding: 7px 16px;
}}
QTabBar::tab:selected {{
    color: {TEXTE};
    border-bottom: 2px solid {ACCENT};
}}
QTableWidget, QListWidget {{
    background-color: {PANNEAU};
    border: none;
    gridline-color: {BORDURE};
}}
QHeaderView::section {{
    background-color: #2a303b;
    color: {TEXTE_DOUX};
    border: none;
    padding: 5px;
    font-weight: bold;
}}
QProgressBar {{
    background-color: #1b1f27;
    border: 1px solid {BORDURE};
    border-radius: 5px;
    text-align: center;
    height: 14px;
}}
QProgressBar::chunk {{
    background-color: #22c55e;
    border-radius: 4px;
}}
QSlider::groove:horizontal {{
    height: 6px;
    background: #1b1f27;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {ACCENT};
    width: 16px;
    margin: -6px 0;
    border-radius: 8px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
}}
QScrollBar::handle:vertical {{
    background: #3a4250;
    border-radius: 5px;
}}
"""
