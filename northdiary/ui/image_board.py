import hashlib
from PySide6.QtCore import Qt, QSize, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPalette, QPen, QPainterPath
from PySide6.QtWidgets import QListWidget, QStyledItemDelegate, QWidget, QAbstractItemView
from northdiary.ui.theme import color, theme_name


# Paper, cut edge and caption ink.
PHOTO_PAPERS = {
    'light': ('#e3e7db', '#b8c3b3', '#394a40'),
    'cream': ('#e9ddc9', '#c9b69d', '#5c4837'),
    'burgundy': ('#ecddd9', '#c6aea9', '#654047'),
    'citrus': ('#e9dfc5', '#c6b78f', '#4d543a'),
    'blue': ('#dee6ed', '#b4c6d4', '#374f64'),
    'gray': ('#e0e2e1', '#b4bab9', '#464e50'),
    'dark': ('#555751', '#74766d', '#ece8dc'),
    'wine': ('#544247', '#805c63', '#f2e1e1'),
    'radio': ('#304b5b', '#507180', '#d7e8e7'),
    'letter': ('#efddaf', '#c8aa74', '#5c492f'),
    'moss': ('#e1e4cd', '#b0bb9a', '#3e5035'),
    'showa': ('#d7cea9', '#a69b78', '#48483a'),
}


def paint_botanical(painter, card):
    painter.save()
    painter.translate(card.right() - 20, card.bottom() - 6)
    painter.setPen(QPen(QColor('#6a8051'), .85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    stem = QPainterPath(QPointF(0, 0))
    stem.cubicTo(3, -2, 8, -4, 12, -12)
    stem.moveTo(4, -3)
    stem.quadTo(0, -7, 0, -10)
    stem.quadTo(5, -9, 4, -3)
    stem.moveTo(6, -5)
    stem.quadTo(11, -8, 15, -5)
    stem.quadTo(10, -3, 6, -5)
    stem.moveTo(9, -8)
    stem.quadTo(6, -10, 7, -14)
    stem.quadTo(10, -12, 9, -8)
    painter.drawPath(stem)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#aa8955'))
    painter.drawEllipse(QPointF(13, -13), 1.5, 1.35)
    painter.restore()


def photo_seed(item):
    return int(hashlib.sha256(str(item.data(Qt.ItemDataRole.UserRole)).encode()).hexdigest()[:8], 16)


def photo_size(item, bounds=QSize(80, 80)):
    pixmap = item.icon().pixmap(QSize(480, 480))
    size = pixmap.size() if not pixmap.isNull() else QSize(72, 90)
    return size.scaled(bounds, Qt.AspectRatioMode.KeepAspectRatio)


def paint_photo(painter, rect, item, selected=False, widget=None):
    seed = photo_seed(item)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(rect.center())
    painter.rotate((seed % 9)-4)
    image_size = photo_size(item, QSize(max(1, round(rect.width()-34)), max(1, round(rect.height()-52))))
    width, height = image_size.width()+14, image_size.height()+32
    card = QRectF(-width/2, -height/2, width, height)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 45))
    painter.drawRoundedRect(card.translated(2, 3), 2, 2)
    name = theme_name(widget) if widget else 'light'
    paper, edge, ink = (QColor(value) for value in PHOTO_PAPERS.get(name, PHOTO_PAPERS['light']))
    accent = color('#7d9b89', widget) if widget else QColor('#7d9b89')
    painter.setBrush(paper)
    painter.setPen(QPen(accent if selected else edge, 1.8 if selected else .8))
    painter.drawRoundedRect(card, 3, 3)
    photo = card.adjusted(7, 7, -7, -25)
    pixmap = item.icon().pixmap(QSize(240, 240))
    if not pixmap.isNull():
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(photo, pixmap, QRectF(pixmap.rect()))
    else:
        painter.fillRect(photo, edge)
    painter.setPen(QPen(edge, .6))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(photo.adjusted(-.3, -.3, .3, .3))

    botanical = name == 'moss' and width >= 52
    print_marks = name in ('radio', 'showa') and width >= 52
    caption = QRectF(card.left() + 5, card.bottom() - 21, width - 10, 18)
    if botanical or print_marks:
        caption.setRight(card.right() - 24)
    painter.setPen(ink)
    font = painter.font()
    font.setPointSize(8)
    painter.setFont(font)
    title = painter.fontMetrics().elidedText(item.text(), Qt.TextElideMode.ElideRight, round(caption.width()))
    painter.drawText(caption, Qt.AlignmentFlag.AlignCenter, title)
    if name == 'letter':
        from northdiary.ui.letter_theme import paint_photo_tape
        paint_photo_tape(painter, card)
    elif botanical:
        paint_botanical(painter, card)
    elif print_marks:
        painter.setPen(QPen(ink, .8))
        for length, offset in ((10, 0), (6, 3)):
            end = QPointF(card.right() - 6, card.bottom() - 13 + offset)
            painter.drawLine(end - QPointF(length, 0), end)
    painter.restore()


class PhotoDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        board = self.parent()
        item = board.item(index.row())
        if item:
            paint_photo(painter, QRectF(option.rect), item, item.isSelected(), board)


class PhotoHover(QWidget):
    def __init__(self, board):
        super().__init__(board.viewport())
        self.item = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setStyleSheet('background: transparent; border: none;')
        self.hide()

    def paintEvent(self, event):
        if self.item:
            painter = QPainter(self)
            paint_photo(painter, QRectF(self.rect()), self.item, self.item.isSelected(), self)


class ImageBoard(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setSpacing(2)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet('QListWidget { border: 1px solid #7f807a; border-radius: 8px; padding: 4px; } QListWidget::item { padding: 0; margin: 0; background: transparent; }')
        self.setItemDelegate(PhotoDelegate(self))
        self.hover_card = PhotoHover(self)
        self.currentItemChanged.connect(lambda *_: self.hover_card.update())
        self.verticalScrollBar().valueChanged.connect(lambda _: self.hover_card.hide())
        self.horizontalScrollBar().valueChanged.connect(lambda _: self.hover_card.hide())
        self.setToolTip('照片板：悬停放大，单击选中，双击查看大图')

    def set_horizontal(self, horizontal):
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(not horizontal)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if horizontal else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if horizontal else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.doItemsLayout()

    def addItem(self, item):
        item.setSizeHint(photo_size(item) + QSize(34, 52))
        super().addItem(item)

    def clear(self):
        self.hover_card.hide()
        self.hover_card.item = None
        super().clear()

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        name = theme_name(self)
        if name == 'letter':
            from northdiary.ui.letter_theme import paint_letter_photos
            paint_letter_photos(self, painter)
            painter.end()
            super().paintEvent(event)
            return
        if name in ('radio', 'showa'):
            base, grid = ('#303630', '#474f43') if name == 'showa' else ('#112230', '#253b49')
            painter.fillRect(self.viewport().rect(), QColor(base))
            painter.setPen(QPen(QColor(grid), .6))
            for y in range(6, self.viewport().height(), 7):
                painter.drawLine(5, y, self.viewport().width()-5, y)
            painter.end()
            super().paintEvent(event)
            return
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        base, texture = {'moss': ('#dfe1d0', '#cbd0bb')}.get(
            name, ('#303136', '#3b3c40') if dark else ('#d9d5cb', '#ccc8be'))
        painter.fillRect(self.viewport().rect(), QColor(base))
        painter.setPen(QPen(QColor(texture), .6))
        for y in range(5, self.viewport().height(), 10):
            for x in range(4, self.viewport().width(), 12):
                offset = (x+y) % 5
                painter.drawLine(x, y+offset, x+3, y+offset+1)
        painter.end()
        super().paintEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        item = self.itemAt(event.position().toPoint())
        if item is None:
            self.hover_card.hide()
            return
        rect = self.visualItemRect(item)
        width, height = round(rect.width()*1.22), round(rect.height()*1.22)
        left = max(0, min(self.viewport().width()-width, rect.center().x()-width//2))
        top = max(0, min(self.viewport().height()-height, rect.center().y()-height//2))
        self.hover_card.item = item
        self.hover_card.setGeometry(left, top, width, height)
        self.hover_card.show()
        self.hover_card.raise_()
        self.hover_card.update()

    def leaveEvent(self, event):
        self.hover_card.hide()
        super().leaveEvent(event)
