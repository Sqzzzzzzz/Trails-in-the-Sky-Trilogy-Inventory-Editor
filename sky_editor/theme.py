from .catalog import ASSETS


def stylesheet(scale: float) -> str:
    qss = """
QWidget {font-family:"Segoe UI";font-weight:400;color:#eff6ff;font-size:@15px;}
QMainWindow, QDialog, QMessageBox {background:#0b182a;}
QFrame, QLabel {background:transparent; border:none;}
QFrame#slotBox {background:#0e2038;border:1px solid #395371;border-radius:8px;}
QFrame#languageBox {background:#121f30;border:1px solid #9a8b6a;border-radius:16px;}
QFrame#status {background:#101f32;border-top:1px solid #5b7088;}
QFrame#line {background:#38516b;}
QLabel#heading {font-weight:600;font-size:@18px;color:#f5f8ff;}
QLabel#subheading {font-weight:600;font-size:@16px;color:#f5f8ff;}
QLabel#muted {color:#b4c8dd;font-size:@14px;}
QLabel#mini {color:#b3cae4;font-size:@13px;}
QLabel#itemName {font-size:@21px;font-weight:600;color:white;}
QLabel#portrait {background:qlineargradient(x1:0,y1:0,x2:0.8,y2:1,stop:0 #142542,stop:0.5 #233651,stop:1 #0e1b30);border:2px solid #9fb6cd;border-radius:10px;}
QLabel#preview {background:#142c49;border-radius:5px;color:#ebc57c;}
QLabel#warning {color:#ffdc95;}
QPushButton {border:1px solid #627e9e;border-radius:6px;padding:2px @9px;color:#f0f7ff;
background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #2a405a,stop:0.48 #192b44,stop:1 #122339);}
QPushButton:hover, QPushButton:focus {border:1px solid #a2dcff;background:#234b76;}
QPushButton:pressed {background:#0a1a2e;}
QPushButton:disabled {background:#16263b;border-color:#394e64;color:#8195ab;}
QPushButton[role="primary"]:enabled {border:1px solid #84cbff;color:white;font-weight:600;
background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #367ab1,stop:0.12 #275b8c,stop:0.60 #204b76,stop:1 #15406c);}
QPushButton[role="primary"]:hover, QPushButton[role="primary"]:focus {border-color:#d6edff;background:#2c73b3;}
QPushButton[role="save"]:enabled {border:2px solid #ffe8ac;color:#142035;font-weight:700;font-size:@16px;
background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffeabc,stop:0.12 #ffcf74,stop:0.55 #f2ad36,stop:1 #ffce6a);}
QPushButton[role="save"]:hover, QPushButton[role="save"]:focus {background:#ffe5a7;border-color:white;}
QPushButton[role="save"]:disabled {background:#806636;color:#cbb887;border-color:#998259;}
QPushButton[role="changes"] {background:#342d1e;border-color:#e4b75c;color:#ffe4a0;font-weight:600;}
QPushButton[role="changes"]:hover {background:#59402a;border-color:#fff1b1;}
QPushButton[role="changes"]:disabled {color:#adbfce;background:#182b41;border-color:#43566e;}
QPushButton[role="nav"] {border:none;border-radius:0;text-align:left;padding-left:@21px;background:transparent;font-size:@16px;}
QPushButton[role="nav"]:hover, QPushButton[role="nav"]:focus {background:#1b3656;}
QPushButton[role="nav"]:checked {color:white;font-weight:600;border-left:3px solid #ffcd5e;padding-left:@18px;border-top:1px solid #39608b;border-bottom:1px solid #36597f;
background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #214f91,stop:0.55 #1f417b,stop:1 #132744);}
QPushButton[role="language"], QPushButton[role="flat"] {padding:0px;background:transparent;border:0;border-radius:5px;}
QPushButton[role="language"] {color:#b8cce1;border-radius:12px;}
QPushButton[role="flat"]:hover, QPushButton[role="flat"]:focus, QPushButton[role="language"]:hover {background:#29486b;}
QPushButton[role="language"]:checked, QPushButton[role="flat"]:checked {background:#2168a5;border:1px solid #8cc9f2;color:white;}
QPushButton[role="glass"] {border:1px solid #7490af;border-radius:8px;padding:0px;background:#0d1d30;}
QPushButton[role="glass"]:hover, QPushButton[role="glass"]:focus {background:#205587;border-color:#bbdeff;}
QPushButton[role="square"] {padding:0px;}
QPushButton[role="language"]:focus, QPushButton[role="flat"]:focus, QPushButton[role="changes"]:focus {border:1px solid white;}
QPushButton[role="nav"]:checked:focus {border-top-color:white;border-bottom-color:white;}
QLineEdit, QSpinBox, QPlainTextEdit {background:#101f33;border:1px solid #63809e;border-radius:6px;padding:3px @8px;selection-background-color:#2d68a9;selection-color:white;}
QLineEdit:focus,QSpinBox:focus,QPlainTextEdit:focus {border:1px solid #89c9ff;}
QLineEdit:disabled,QSpinBox:disabled {color:#91a7bf;border-color:#364c67;}
QPlainTextEdit#description {background:#172a41;border-color:#4e6884;padding:4px;}
QPlainTextEdit#description:focus, QTableView:focus {border-color:#a2dcff;}
QSpinBox {font-size:@17px;padding-right:24px;}
QSpinBox::up-button, QSpinBox::down-button {width:23px;background:#1a304a;border-left:1px solid #627e9e;subcontrol-origin:border;}
QSpinBox::up-button {subcontrol-position:top right;border-top-right-radius:6px;border-bottom:1px solid #56718c;}
QSpinBox::down-button {subcontrol-position:bottom right;border-bottom-right-radius:6px;}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {background:#315c89;}
QSpinBox::up-arrow {image:url(@ASSET/hud_arrow_up.svg);width:10px;height:7px;}
QSpinBox::down-arrow {image:url(@ASSET/hud_arrow_down.svg);width:10px;height:7px;}
QTableView {background:#0d1b2e;alternate-background-color:#152439;selection-color:white;selection-background-color:#275695;
border:1px solid #314963;border-radius:6px;gridline-color:transparent;outline:0;}
QTableView::item {border-bottom:1px solid #22354c;padding:0px 4px;}
QTableView::item:!selected:hover {background:#1c3b5f;}
QTableView::item:selected {color:white;border-top:1px solid #629bd1;border-bottom:1px solid #5291ce;
background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #3367aa,stop:0.55 #2b5b9c,stop:1 #214882);}
QHeaderView {background:#1b2e45;border:0;}
QHeaderView::section {background:#1c2d42;color:#deeafb;border:none;border-right:1px solid #32465b;border-bottom:1px solid #3b5068;padding:2px 6px;font-size:@14px;}
QHeaderView::section:hover {background:#294768;}
QHeaderView::up-arrow {image:url(@ASSET/hud_arrow_up.svg);width:10px;height:7px;}
QHeaderView::down-arrow {image:url(@ASSET/hud_arrow_down.svg);width:10px;height:7px;}
QScrollBar:vertical {width:14px;background:#0b1728;border:0;margin:1px 2px;}
QScrollBar:horizontal {height:13px;background:#0b1728;border:0;margin:2px 1px;}
QScrollBar::handle {background:#596e87;border:1px solid #7790ac;border-radius:4px;min-height:26px;min-width:28px;}
QScrollBar::handle:hover {background:#85accf;}
QScrollBar::add-line, QScrollBar::sub-line {height:0;width:0;}
QScrollBar::add-page, QScrollBar::sub-page {background:transparent;}
QCheckBox {spacing:8px;}
QCheckBox::indicator {width:16px;height:16px;background:#182841;border:1px solid #607c9f;border-radius:3px;}
QCheckBox::indicator:checked {background:#91cef5;image:url(@ASSET/hud_check.svg);}
QCheckBox::indicator:focus {border-color:white;}
QProgressBar {background:#0d1e35;border:1px solid #59799b;border-radius:4px;text-align:center;min-height:20px;}
QProgressBar::chunk {background:#245d91;border-radius:3px;}
QMenu {background:#14273f;border:1px solid #6784a4;border-radius:6px;padding:5px;}
QMenu::item {padding:7px 25px 7px 14px;border-radius:3px;}
QMenu::item:disabled {color:#8197ad;}
QMenu::item:selected {background:#26558a;}
QMenu::separator {height:1px;background:#3c556f;margin:6px;}
QToolTip {color:#eff7ff;background:#162942;border:1px solid #7494b4;padding:4px;}
"""
    for size in (8, 9, 13, 14, 15, 16, 17, 18, 21):
        qss = qss.replace(f"@{size}px", f"{round(size * scale)}px")
    return qss.replace("@ASSET", ASSETS.as_posix())
