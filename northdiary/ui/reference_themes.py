"""Native surfaces and ornaments for Moss & Old Wood and Showa Instrument."""

from PySide6.QtCore import Qt, QPointF, QRectF, QSize
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from northdiary.ui.letter_theme import paper_fibers


MOSS_COLORS = {
    '#f6f5f1': '#e8e4d8', '#fffefa': '#f5f2e8', '#273b37': '#30372b',
    '#e9ede7': '#dfe4d8', '#f0f1eb': '#edefe5', '#e3e5dd': '#c9cbb9',
    '#244d42': '#3b5037', '#75827a': '#5e6754', '#708075': '#636a5d',
    '#dce2d8': '#c5cabc', '#d4ddd1': '#c2c7b7', '#c5d2c5': '#b0b7a3',
    '#d6dfd1': '#bfc5b3', '#f1f3ed': '#e9ebe0', '#f0f3ec': '#e8eadf',
    '#e9eee5': '#dfe4d8', '#e9eee7': '#e1e6d8', '#e0e8db': '#e0e6d7',
    '#d5e1d0': '#d8dfcd', '#234735': '#344932', '#d3e2d2': '#d8dfca',
    '#cfe0d2': '#d6dfcb', '#dbe7d8': '#dbe2d0', '#7d9b89': '#839576',
    '#315c4d': '#4e6745', '#416f5d': '#617755', '#526959': '#57654d',
    '#7f807a': '#a6aa94', '#a1b3a4': '#89917c', '#788b7c': '#59684f',
    '#a0aaa0': '#777c71', '#eeeee9': '#e5e5db', '#9a5348': '#8e4c3e',
    '#e4e9df': '#dfe4d8', '#d1e1d3': '#cbd6bf', '#82ad8b': '#74896a',
}

SHOWA_COLORS = {
    '#f6f5f1': '#dcd9ce', '#fffefa': '#ece9df', '#273b37': '#303431',
    '#e9ede7': '#cecbc0', '#f0f1eb': '#dedbd0', '#e3e5dd': '#b9b8aa',
    '#244d42': '#57412f', '#75827a': '#5f6056', '#708075': '#5b5f55',
    '#dce2d8': '#bbbdb3', '#d4ddd1': '#a8a79b', '#c5d2c5': '#a09f92',
    '#d6dfd1': '#a9a99e', '#f1f3ed': '#e5e1d6', '#f0f3ec': '#dedbd0',
    '#e9eee5': '#cecbc0', '#e9eee7': '#dddace', '#e0e8db': '#d4d3c6',
    '#d5e1d0': '#d7dcca', '#234735': '#333c2d', '#d3e2d2': '#c7cdb9',
    '#cfe0d2': '#d0d6c1', '#dbe7d8': '#ccd3bc', '#7d9b89': '#777f62',
    '#315c4d': '#687551', '#416f5d': '#63704d', '#526959': '#596344',
    '#7f807a': '#84867b', '#a1b3a4': '#929582', '#788b7c': '#62684e',
    '#a0aaa0': '#77786d', '#eeeee9': '#d8d6cc', '#9a5348': '#903b27',
    '#e4e9df': '#cecec0', '#d1e1d3': '#cbd2bd', '#82ad8b': '#777f62',
}

# Title, metadata, selected title, selected metadata. The list paints its
# text separately from Qt's stylesheet so it needs the sidebar ink too.
SIDEBAR_INK = {
    'moss': ('#f2eee1', '#d1d8c5', '#fff9ed', '#e6eadc'),
    'showa': ('#f4f0e4', '#cdcec0', '#fff9ec', '#ffe9ce'),
}


def studio_rail_css(name, surface, hover, selected):
    """The studio rail gets its own text colors; shared surfaces stay light."""
    rail = f'QMainWindow[colorTheme="{name}"] QWidget#studioSidebar'
    nav = f'{rail} QPushButton#studioNav'
    title, muted, active, _ = SIDEBAR_INK[name]
    return f'''
{rail} {{ background: {surface}; }}
{rail} QLabel, {nav} {{ color: {title}; }}
{rail} QLabel#studioEyebrow, {rail} QLabel#muted {{ color: {muted}; }}
{nav}:hover {{ background: {hover}; border-color: #b3b9a5; }}
{nav}:checked, {nav}:checked:hover, {nav}:pressed {{ background: {selected}; color: {active}; }}
'''


STUDIO_RAIL_STYLE = (
    studio_rail_css('moss', '#414c3d', '#4e5d48', '#56674d')
    + studio_rail_css('showa', '#303431', '#444940', '#874428')
)


def sidebar_css(top, bottom, button, hover, edge, selected, main_top, main_bottom):
    return f'''
QWidget#sidebar {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {top},stop:1 {bottom});
    border: 1px solid {edge}; border-radius: 8px;
}}
QWidget#sidebar QLabel {{ color: #f2eee1; }}
QWidget#sidebar QLabel#muted {{ color: #d1d5c6; }}
QWidget#sidebar QWidget#draftSection, QWidget#sidebar QListWidget#draftArticleList QWidget {{ background: transparent; }}
QWidget#sidebar QPushButton, QWidget#sidebar QLineEdit, QWidget#sidebar QComboBox {{
    background: {button}; color: #faf3e5; placeholder-text-color: #d1d5c6;
    border: 1px solid {edge}; border-radius: 5px;
}}
QWidget#sidebar QPushButton:hover, QWidget#sidebar QLineEdit:focus, QWidget#sidebar QComboBox:hover {{
    background: {hover}; border-color: #c3c8a9;
}}
QWidget#sidebar QPushButton:disabled, QWidget#sidebar QComboBox:disabled {{ color: #b4baac; background: {bottom}; }}
QWidget#sidebar QPushButton#primary {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {main_top},stop:1 {main_bottom});
    color: #fffbf0; border: 1px solid transparent;
}}
QWidget#sidebar QPushButton#primary:hover {{ border-color: #e5d1ae; }}
QWidget#sidebar QPushButton#primary:pressed {{ background: {main_bottom}; }}
QWidget#sidebar QToolButton {{ color: #f2eee1; }}
QWidget#sidebar QToolButton:hover {{ background: {hover}; border-color: #c3c8a9; }}
QWidget#sidebar QListWidget::item:hover {{ background: {hover}; }}
QWidget#sidebar QListWidget::item:selected, QWidget#sidebar ArticleList::item:selected:hover {{
    background: {selected}; color: #fffaf0;
}}
'''


MOSS_STYLE = '''
QWidget#mainDiaryHeader {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #dbccb1,stop:.51 #d3c1a2,stop:.55 #cdbc9c,stop:1 #c5af91);
    border: 1px solid #ab9272; border-top: 3px solid #7b624b; border-radius: 7px;
}
QWidget#paper, QWidget#properties { border: 1px solid #bec5b0; border-radius: 8px; }
QLineEdit#title { background: transparent; border: none; }
''' + sidebar_css('#414c3d', '#303a2f', '#485444', '#54624d', '#626e58',
                  '#56674d', '#657c55', '#4a6041')

SHOWA_STYLE = '''
QWidget#mainDiaryHeader, QWidget#properties {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eeeae0,stop:1 #d6d3c7);
    border: 1px solid #9d9e91; border-top-color: #faf7ec; border-bottom-color: #929285; border-radius: 6px;
}
QWidget#mainDiaryHeader { border-left: 4px solid #c86c49; }
QWidget#paper { background: #ece9df; border: 1px solid #a5a697; border-radius: 6px; }
QLabel#brand { color: #303431; font-family: "Segoe UI"; }
QLineEdit#title { background: transparent; border: none; }
QPushButton {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f1eee5,stop:1 #d6d3c7);
    border: 1px solid #adab9e; border-top-color: #fcf9ef; border-bottom-color: #929182; border-radius: 5px;
}
QPushButton:hover { background: #e7e5d7; border-color: #777f62; }
QPushButton:pressed, QPushButton:checked { background: #c9cdbb; border-color: #939783; }
QPushButton[buttonTone="accent"], QToolButton#articleTool[buttonTone="accent"] {
    background: #d8ddc9; color: #35402e; border: 1px solid transparent; border-radius: 5px;
}
QPushButton[buttonTone="accent"]:enabled:hover, QToolButton#articleTool[buttonTone="accent"]:enabled:hover {
    background: #cdd6b9; border-color: #777f62;
}
''' + sidebar_css('#3b403b', '#292e2b', '#393e37', '#494f43', '#575d50',
                  '#874428', '#a64d29', '#823a21')


def paint_moss_paper(widget, painter):
    bounds = QRectF(widget.rect()).adjusted(2, 2, -2, -2)
    clip = QPainterPath()
    clip.addRoundedRect(bounds, 6, 6)
    painter.setClipPath(clip)
    paper = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
    paper.setColorAt(0, QColor('#f6f3e9'))
    paper.setColorAt(1, QColor('#edeadc'))
    painter.fillRect(bounds, paper)
    painter.fillRect(bounds, QBrush(paper_fibers()))
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(bounds.right() - 13, bounds.bottom() - 24)
    sprig(painter, QColor(110, 131, 87, 38), 1.8)


def sprig(painter, tint, scale=1):
    painter.save()
    painter.scale(scale, scale)
    painter.setPen(QPen(tint, .9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    stem = QPainterPath(QPointF(0, 0))
    stem.quadTo(-14, -9, -25, -28)
    painter.drawPath(stem)
    painter.setBrush(tint)
    painter.setPen(Qt.PenStyle.NoPen)
    for x, y, dx, dy in ((-5, -4, -13, -1), (-10, -9, -2, -19),
                          (-14, -13, -12, -3), (-18, -19, -5, -14), (-23, -25, -9, -8)):
        leaf = QPainterPath(QPointF(x, y))
        leaf.quadTo(x + dx * .25 - 3, y + dy * .65, x + dx, y + dy)
        leaf.quadTo(x + dx * .75 + 3, y + dy * .45, x, y)
        painter.drawPath(leaf)
    painter.restore()


class SidebarOrnament(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.theme = ''
        self.setMaximumHeight(66)
        self.setStyleSheet('background: transparent; border: none;')
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self):
        return QSize(0, 60 if self.theme == 'moss' else 36)

    def set_theme(self, name):
        self.theme = name
        self.setVisible(name in SIDEBAR_INK)
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        if self.height() < 24:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.theme == 'moss':
            self.paint_bookshelf(painter)
        elif self.theme == 'showa':
            self.paint_grille(painter)

    def paint_bookshelf(self, painter):
        painter.translate(self.width() / 2, self.height() - 6)
        painter.scale(min(1.0, self.height() / 56), min(1.0, self.height() / 56))
        glow = QRadialGradient(QPointF(28, -22), 37)
        glow.setColorAt(0, QColor(235, 177, 81, 110))
        glow.setColorAt(1, QColor(235, 177, 81, 0))
        painter.fillRect(QRectF(-10, -58, 75, 65), glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor('#9e8264'))
        painter.drawRoundedRect(QRectF(-63, 0, 126, 4), 1, 1)
        for x, h, fill in ((-55, 24, '#7d6954'), (-43, 32, '#aa8a66'),
                           (-30, 21, '#78866c'), (-18, 27, '#9b805c')):
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(QRectF(x, -h, 10, h), 1, 1)
            painter.setPen(QColor('#d7c2a0'))
            painter.drawLine(QPointF(x + 2, 5 - h), QPointF(x + 8, 5 - h))
            painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor('#c59e62'))
        painter.drawRoundedRect(QRectF(10, -34, 31, 34), 7, 7)
        painter.setBrush(QColor('#ffe3a6'))
        painter.drawRoundedRect(QRectF(15, -29, 21, 23), 6, 6)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor('#bc986a'), 1.6))
        painter.drawArc(QRectF(19, -43, 13, 13), 0, 180 * 16)
        painter.drawLine(QPointF(25.5, -29), QPointF(25.5, -6))
        painter.translate(61, 1)
        sprig(painter, QColor('#839576'), .75)

    def paint_grille(self, painter):
        center = self.width() / 2
        y = self.height() / 2
        painter.setBrush(QColor('#353b34'))
        painter.setPen(QPen(QColor('#646c5b'), 1))
        painter.drawRoundedRect(QRectF(center - 61, y - 12, 122, 24), 4, 4)
        for x in (center - 53, center + 53):
            painter.drawEllipse(QPointF(x, y), 2.5, 2.5)
            painter.drawLine(QPointF(x - 1.5, y + 1.5), QPointF(x + 1.5, y - 1.5))
        painter.setPen(QPen(QColor('#89937b'), 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for offset in (-5, 0, 5):
            painter.drawLine(QPointF(center - 32, y + offset), QPointF(center + 8, y + offset))
        painter.setPen(Qt.PenStyle.NoPen)
        for x, fill in ((18, '#c86c49'), (27, '#b78261'), (36, '#8b816c')):
            painter.setBrush(QColor(fill))
            painter.drawPolygon(QPolygonF([QPointF(center + x - 4, y + 5), QPointF(center + x + 2, y + 5),
                                           QPointF(center + x + 8, y - 5), QPointF(center + x + 2, y - 5)]))
