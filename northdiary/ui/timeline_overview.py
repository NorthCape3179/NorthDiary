"""A virtual, vertically scrolling date timeline with per-date two-row strips."""
from dataclasses import dataclass
import math

from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QEvent, QDate
from PySide6.QtGui import QPainter, QPen, QFont, QPalette
from PySide6.QtWidgets import (
    QAbstractScrollArea, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QToolTip, QWidget, QFrame,
)

from northdiary.ui.controls import ComboBox
from northdiary.ui.date_picker import parse_partial
from northdiary.ui.theme import color, apply_theme, theme_name
from northdiary.ui.memory_dialog import MemoryDialog


@dataclass(frozen=True)
class DateGroup:
    value: str
    year: str
    label: str
    articles: tuple
    order: tuple
    kind: str = 'day'


def group_articles(articles):
    grouped = {}
    for article in articles:
        if not article.deleted_at:
            grouped.setdefault(article.diary_date, []).append(article)
    years, unknown = {}, []
    for value, rows in grouped.items():
        date, precision = parse_partial(value)
        if not date.isValid():
            unknown.extend(rows)
            continue
        year = years.setdefault(date.year(), {'articles': [], 'months': {}})
        if precision == 'year':
            year['articles'].extend(rows)
            continue
        month = year['months'].setdefault(date.month(), {'articles': [], 'days': []})
        if precision == 'month':
            month['articles'].extend(rows)
        else:
            month['days'].append(DateGroup(value, str(date.year()), f'{date.month():02d}月\n{date.day():02d}日',
                                           tuple(rows), (date.year(), date.month(), date.day(), value)))
    groups = []
    for year, year_data in sorted(years.items()):
        groups.append(DateGroup(f'{year:04d}-未知-未知', str(year), f'{year}年', tuple(year_data['articles']),
                                (year, 0, 0), 'year'))
        for month, month_data in sorted(year_data['months'].items()):
            groups.append(DateGroup(f'{year:04d}-{month:02d}-未知', str(year), f'{month:02d}月', tuple(month_data['articles']),
                                    (year, month, 0), 'month'))
            groups.extend(sorted(month_data['days'], key=lambda group: group.order))
    if unknown:
        groups.append(DateGroup('日期未详', '日期未详', '日期未详', tuple(unknown), (10000, 0, 0), 'unknown'))
    return groups


class TimelineCanvas(QAbstractScrollArea):
    selectedChanged = Signal(object)
    stripResized = Signal()
    articleActivated = Signal(str)
    ROW = 124
    AXIS = 86
    EVENTS = 118
    CARD = 218
    STEP = CARD + 10
    STRIP_HALF_HEIGHT = 50

    def __init__(self, groups, parent=None):
        super().__init__(parent)
        self.groups = groups
        self.selected_index = 0 if groups else -1
        self.horizontal_offsets = {}
        self.pressed_id = None
        self.hovered_id = None
        self.dragged_strip = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('时间线总览：右半区上下滚动；左半区溢出事件小幅横移；回车打开回忆')
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setMouseTracking(True)
        self.verticalScrollBar().setSingleStep(48)
        self.verticalScrollBar().valueChanged.connect(self.update_selected)
        self.sync_scrollbar()

    def sync_scrollbar(self):
        self.verticalScrollBar().setRange(0, max(0, (len(self.groups) - 1) * self.ROW))
        self.verticalScrollBar().setPageStep(max(self.ROW, self.viewport().height() - self.ROW))
        for index in list(self.horizontal_offsets):
            self.horizontal_offsets[index] = min(self.horizontal_offsets[index], self.max_offset(index))

    def center_y(self, index):
        return self.viewport().height() / 2 + index * self.ROW - self.verticalScrollBar().value()

    def center_on(self, index):
        if self.groups:
            self.verticalScrollBar().setValue(max(0, min(index, len(self.groups) - 1)) * self.ROW)

    def update_selected(self, *_):
        index = min(len(self.groups) - 1, int(self.verticalScrollBar().value() / self.ROW + .5)) if self.groups else -1
        if index != self.selected_index:
            self.selected_index = index
            self.selectedChanged.emit(self.groups[index] if index >= 0 else None)
        self.viewport().update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sync_scrollbar()
        self.update_selected()
        self.stripResized.emit()

    def scrollContentsBy(self, dx, dy):
        self.viewport().update()

    def max_offset(self, index):
        articles = len(self.groups[index].articles)
        if articles < 2:
            return 0
        columns = math.ceil(articles / 2)
        available = max(1, self.viewport().width() - self.events_x(index) - 12)
        content_width = (columns - 1) * self.STEP + self.CARD
        return max(0, content_width - available)

    def events_x(self, index):
        return self.EVENTS if self.groups[index].kind == 'day' else 228

    def row_at(self, point):
        index = int(math.floor((point.y() - self.viewport().height() / 2 + self.verticalScrollBar().value()) / self.ROW + .5))
        if 0 <= index < len(self.groups) and abs(point.y() - self.center_y(index)) <= self.STRIP_HALF_HEIGHT:
            return index
        return None

    def card_rect(self, index, position):
        single = len(self.groups[index].articles) == 1
        height = 58 if single else 44
        center = self.center_y(index)
        y = center - height / 2 if single else center - self.STRIP_HALF_HEIGHT + position % 2 * 48
        x = self.events_x(index) + position // 2 * self.STEP - self.horizontal_offsets.get(index, 0)
        width = min(352, self.viewport().width() - x - 12) if single else self.CARD
        return QRectF(x, y, width, height)

    def strip_track(self, index):
        left = self.events_x(index)
        return QRectF(left, self.center_y(index) + 47, self.viewport().width() - left - 15, 3)

    def strip_handle(self, index, track, maximum):
        width = min(track.width(), max(22, track.width() ** 2 / (track.width() + maximum)))
        position = self.horizontal_offsets.get(index, 0) / maximum
        x = track.left() + (track.width() - width) * position
        return QRectF(x, track.y(), width, track.height())

    def strip_at(self, point):
        index = self.row_at(point)
        if index is not None and self.max_offset(index):
            if self.strip_track(index).adjusted(0, -4, 0, 4).contains(point):
                return index
        return None

    def drag_strip_to(self, x):
        index, grab = self.dragged_strip
        maximum = self.max_offset(index)
        if not maximum:
            return
        track = self.strip_track(index)
        handle = self.strip_handle(index, track, maximum)
        travel = track.width() - handle.width()
        if travel > 0:
            fraction = (x - track.left() - grab) / travel
            self.horizontal_offsets[index] = max(0, min(maximum, fraction * maximum))
            self.viewport().update()

    def hit_article(self, point):
        index = self.row_at(point)
        if index is None or point.x() < self.events_x(index):
            return None
        articles = self.groups[index].articles
        if len(articles) == 1:
            return articles[0] if self.card_rect(index, 0).contains(point) else None
        offset = self.horizontal_offsets.get(index, 0)
        column = int((point.x() - self.events_x(index) + offset) // self.STEP)
        for position in (column * 2, column * 2 + 1):
            if 0 <= position < len(self.groups[index].articles) and self.card_rect(index, position).contains(point):
                return self.groups[index].articles[position]
        return None

    def wheelEvent(self, event):
        point = event.position()
        index = self.row_at(point)
        pixels, angles = event.pixelDelta(), event.angleDelta()
        dialog_point = self.viewport().mapTo(self.window(), point.toPoint())
        if (dialog_point.x() < self.window().width() / 2 and index is not None
                and point.x() >= self.events_x(index) and self.max_offset(index) > 0):
            delta = pixels.x() or pixels.y() or (angles.x() or angles.y()) / 120 * 24
            delta = max(-36, min(36, delta))
            offset = self.horizontal_offsets.get(index, 0) - delta
            self.horizontal_offsets[index] = max(0, min(self.max_offset(index), offset))
            self.viewport().update()
        else:
            self.scroll_vertical(event)
        event.accept()

    def scroll_vertical(self, event):
        pixels, angles = event.pixelDelta(), event.angleDelta()
        delta = pixels.y() or pixels.x() or (angles.y() or angles.x()) / 120 * 96
        self.verticalScrollBar().setValue(round(self.verticalScrollBar().value() - delta))
        event.accept()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Home, Qt.Key.Key_End,
                   Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            index = self.selected_index
            if key == Qt.Key.Key_Up: index -= 1
            elif key == Qt.Key.Key_Down: index += 1
            elif key == Qt.Key.Key_Home: index = 0
            elif key == Qt.Key.Key_End: index = len(self.groups) - 1
            elif key == Qt.Key.Key_PageUp: index -= max(1, self.viewport().height() // self.ROW)
            else: index += max(1, self.viewport().height() // self.ROW)
            self.center_on(index)
            event.accept()
        elif self.selected_index >= 0 and key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            index = self.selected_index
            delta = 48 if key == Qt.Key.Key_Right else -48
            self.horizontal_offsets[index] = max(0, min(self.max_offset(index), self.horizontal_offsets.get(index, 0) + delta))
            self.viewport().update()
        elif self.selected_index >= 0 and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.groups[self.selected_index].articles:
                self.articleActivated.emit(self.groups[self.selected_index].articles[0].id)
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        point = event.position()
        left_button = event.button() == Qt.MouseButton.LeftButton
        strip = self.strip_at(point) if left_button else None
        if strip is not None:
            track = self.strip_track(strip)
            handle = self.strip_handle(strip, track, self.max_offset(strip))
            grab = point.x() - handle.left() if handle.left() <= point.x() <= handle.right() else handle.width() / 2
            self.dragged_strip = (strip, grab)
            self.drag_strip_to(point.x())
            event.accept()
            return
        article = self.hit_article(point) if left_button else None
        self.pressed_id = article.id if article else None
        if left_button and article is None:
            index = self.row_at(point)
            if index is not None and point.x() < self.events_x(index):
                self.center_on(index)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragged_strip is not None and event.button() == Qt.MouseButton.LeftButton:
            self.drag_strip_to(event.position().x())
            self.dragged_strip = None
            event.accept()
            return
        article = self.hit_article(event.position()) if event.button() == Qt.MouseButton.LeftButton else None
        if article and article.id == self.pressed_id:
            self.pressed_id = None
            self.articleActivated.emit(article.id)
            event.accept()
            return
        self.pressed_id = None
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        point = event.position()
        if self.dragged_strip is not None:
            self.drag_strip_to(point.x())
            event.accept()
            return
        article = self.hit_article(point)
        index = self.row_at(point)
        marker = index is not None and point.x() < self.events_x(index)
        cursor = Qt.CursorShape.ArrowCursor
        if self.strip_at(point) is not None:
            cursor = Qt.CursorShape.SizeHorCursor
        elif article or marker:
            cursor = Qt.CursorShape.PointingHandCursor
        self.viewport().setCursor(cursor)
        hovered_id = article.id if article else None
        if hovered_id != self.hovered_id:
            self.hovered_id = hovered_id
            self.viewport().update()
        if article:
            QToolTip.showText(event.globalPosition().toPoint(), article.title, self.viewport())
        else:
            QToolTip.hideText()
        super().mouseMoveEvent(event)

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.Leave and self.hovered_id is not None:
            self.hovered_id = None
            self.viewport().update()
        return super().viewportEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = {
            'base': self.palette().color(QPalette.ColorRole.Base),
            'text': self.palette().color(QPalette.ColorRole.Text),
            'muted': color('#526959', self),
            'line': color('#c5d2c5', self),
            'paper': color('#e9ede7', self),
            'section': color('#d5e1d0', self),
            'shadow': color('#273b37', self),
            'focus_ink': color('#234735', self),
            'accent': color('#82ad8b', self),
            'strong': color('#7d9b89', self),
        }
        width = self.viewport().width()
        height = self.viewport().height()
        painter.fillRect(self.viewport().rect(), colors['paper'])
        if not self.groups:
            self.draw_text(painter, QRectF(0, height / 2 - 36, width, 30), '还没有日记', 20,
                           colors['text'], Qt.AlignmentFlag.AlignCenter, bold=True)
            self.draw_text(painter, QRectF(0, height / 2, width, 28), '保存第一篇文章后，就可以在这里浏览。',
                           13, colors['muted'], Qt.AlignmentFlag.AlignCenter)
            return

        scroll = self.verticalScrollBar().value()
        first = max(0, math.floor((scroll - height / 2) / self.ROW))
        last = min(len(self.groups), first + height // self.ROW + 4)

        focus = QRectF(5, self.center_y(self.selected_index) - 57, width - 12, 114)
        painter.setPen(QPen(colors['strong'], 1))
        painter.setBrush(colors['section'])
        painter.drawRoundedRect(focus, 12, 12)
        painter.setPen(QPen(colors['strong'], 2))
        painter.drawLine(QPointF(self.AXIS, max(0, self.center_y(0))),
                         QPointF(self.AXIS, min(height, self.center_y(len(self.groups) - 1))))

        for index in range(first, last):
            self.paint_group(painter, index, colors)

    def draw_text(self, painter, rect, text, size, ink,
                  alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, *, bold=False):
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(ink)
        text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(0, int(rect.width())))
        painter.drawText(rect, alignment, text)

    def paint_group(self, painter, index, colors):
        group, center = self.groups[index], self.center_y(index)
        active = index == self.selected_index
        node = QPointF(self.AXIS, center)
        left = self.events_x(index)
        width = self.viewport().width()
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

        if group.kind == 'day':
            date = QDate(*group.order[:3])
            painter.setPen(QPen(colors['strong'], 1.5))
            painter.setBrush(colors['base'])
            painter.drawEllipse(node, 8 if active else 5, 8 if active else 5)
            if active:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(colors['strong'])
                painter.drawEllipse(node, 4, 4)
            self.draw_text(painter, QRectF(8, center - 31, 63, 33), f'{date.day():02d}', 29,
                           colors['focus_ink'] if active else colors['text'], right, bold=True)
            self.draw_text(painter, QRectF(8, center + 4, 63, 22),
                           f'{date.month()}月 · 周{"一二三四五六日"[date.dayOfWeek() - 1]}', 11, colors['muted'], right)
        else:
            annual = group.kind == 'year'
            painter.setPen(QPen(colors['strong'], 1.5))
            painter.setBrush(colors['accent'] if annual else colors['base'])
            side = 12 if annual else 9
            painter.drawRoundedRect(QRectF(node.x() - side / 2, center - side / 2, side, side), 2, 2)
            self.draw_text(painter, QRectF(self.AXIS + 20, center - 27, 107, 38),
                           group.label, 28 if annual else 21, colors['text'], bold=True)
            if group.articles and group.kind in ('year', 'month'):
                self.draw_text(painter, QRectF(self.AXIS + 20, center + 10, 107, 21),
                               '月份未详' if annual else '日期未详', 11, colors['muted'])
            elif not group.articles:
                painter.setPen(QPen(colors['line'], 1))
                painter.drawLine(QPointF(left, center), QPointF(width - 18, center))

        painter.save()
        painter.setClipRect(QRectF(left, center - self.STRIP_HALF_HEIGHT - 1,
                                   max(0, width - left - 12), 2 * self.STRIP_HALF_HEIGHT + 2))
        offset = self.horizontal_offsets.get(index, 0)
        start = int(offset // self.STEP) * 2
        limit = start + (math.ceil(max(1, width - left) / self.STEP) + 1) * 2
        for position in range(start, min(len(group.articles), limit)):
            self.paint_card(painter, self.card_rect(index, position), group.articles[position], colors)
        painter.restore()

        maximum = self.max_offset(index)
        if maximum:
            track = self.strip_track(index)
            handle = self.strip_handle(index, track, maximum)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colors['line'])
            painter.drawRoundedRect(track, 1.5, 1.5)
            painter.setBrush(colors['strong'] if active else colors['accent'])
            painter.drawRoundedRect(handle, 1.5, 1.5)

    def paint_card(self, painter, rect, article, colors):
        hovered = article.id == self.hovered_id
        shadow = colors['shadow']
        shadow.setAlpha(20)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow)
        painter.drawRoundedRect(rect.adjusted(0, 2, 0, 2), 8, 8)
        painter.setPen(QPen(colors['strong'] if hovered else colors['line'], 1))
        painter.setBrush(colors['base'])
        painter.drawRoundedRect(rect.adjusted(.5, .5, -.5, -.5), 8, 8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(colors['strong'] if hovered else colors['accent'])
        painter.drawRoundedRect(QRectF(rect.x() + 5, rect.y() + 9, 2, rect.height() - 18), 1, 1)
        title = QRectF(rect.x() + 13, rect.center().y() - 18, rect.width() - 33, 20)
        detail = QRectF(title.x(), title.bottom(), rect.width() - 25, 17)
        excerpt = ' '.join(article.body_text[:240].replace('\ufffc', ' ').split())
        self.draw_text(painter, title, article.title, 13, colors['text'], bold=True)
        self.draw_text(painter, detail, excerpt or '仅标题', 11, colors['muted'])
        anchor = QPointF(rect.right() - 13, title.center().y())
        painter.setPen(QPen(colors['strong'] if hovered else colors['muted'], 1.2))
        painter.drawLine(anchor + QPointF(-2, -2.5), anchor + QPointF(.5, 0))
        painter.drawLine(anchor + QPointF(.5, 0), anchor + QPointF(-2, 2.5))


class TimelineOverview(QDialog):
    def __init__(self, repository, attachments, parent=None):
        super().__init__(parent)
        self.repository, self.attachments = repository, attachments
        self.setWindowTitle('时间线总览')
        self.resize(1030, 680)
        self.setMinimumSize(620, 420)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 12)
        workspace = QWidget()
        workspace.setMaximumWidth(1260)
        layout.addStretch()
        layout.addWidget(workspace, 1)
        layout.addStretch()
        column = QVBoxLayout(workspace)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        groups = group_articles(repository.list(sort='created_asc', pinned_first=False))
        self.canvas = TimelineCanvas(groups, self)

        header_panel = QFrame()
        header_panel.setObjectName('timelineHeader')
        header_panel.setStyleSheet('QFrame#timelineHeader { background: #315c4d; border-radius: 12px; }')
        header = QHBoxLayout(header_panel)
        header.setContentsMargins(20, 10, 12, 10)
        header.setSpacing(16)
        self.year = QLabel()
        self.year.setTextFormat(Qt.TextFormat.PlainText)
        font = QFont(self.font())
        font.setPixelSize(30)
        font.setWeight(QFont.Weight.DemiBold)
        self.year.setFont(font)
        self.year.setStyleSheet('QLabel { font-size: 30px; font-weight: 600; color: #ffffff; background: transparent; }')
        header.addWidget(self.year)
        self.period = QLabel()
        self.period.setStyleSheet('QLabel { color: #ffffff; font-size: 14px; background: transparent; }')
        header.addWidget(self.period)
        header.addStretch()

        self.year_jump = ComboBox()
        self.year_jump.setAccessibleName('跳到年份')
        self.year_jump.setToolTip('跳到所选年份')
        self.year_jump.setMinimumWidth(120)
        for index, group in enumerate(groups):
            if group.kind in ('year', 'unknown'):
                self.year_jump.addItem(group.label, index)
        if self.year_jump.count() > 1:
            jump_label = QLabel('跳到年份')
            jump_label.setStyleSheet('QLabel { color: #ffffff; background: transparent; }')
            header.addWidget(jump_label)
            header.addWidget(self.year_jump)
        else:
            self.year_jump.hide()
            header.addWidget(self.year_jump)
        self.year_jump.activated.connect(self.jump_to_year)
        column.addWidget(header_panel)

        self.canvas.selectedChanged.connect(self.update_year)
        self.canvas.articleActivated.connect(self.open_article)
        board = QFrame()
        board.setObjectName('timelineBoard')
        board.setStyleSheet('QFrame#timelineBoard { background: #e9ede7; border: 1px solid #c5d2c5; border-radius: 12px; }')
        board_layout = QVBoxLayout(board)
        board_layout.setContentsMargins(6, 6, 6, 6)
        board_layout.addWidget(self.canvas)
        column.addWidget(board, 1)
        footer = QHBoxLayout()
        self.navigation_hint = QLabel()
        self.navigation_hint.setObjectName('muted')
        self.navigation_hint.setWordWrap(True)
        footer.addWidget(self.navigation_hint, 1)
        close = QPushButton('关闭')
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        column.addLayout(footer)
        self.canvas.stripResized.connect(self.update_navigation_hint)
        self.update_year(groups[0] if groups else None)
        if groups:
            first_article = next((index for index, group in enumerate(groups) if group.articles), 0)
            article_id = getattr(parent, 'current_id', None)
            selected = next((index for index, group in enumerate(groups)
                             if any(article.id == article_id for article in group.articles)), first_article)
            self.canvas.center_on(selected)
        self.canvas.setFocus()
        dark = parent.palette().color(QPalette.ColorRole.Window).lightness() < 128 if parent else False
        apply_theme(self, dark, theme_name(parent) if parent else None)
        self.installEventFilter(self)
        for widget in self.findChildren(QWidget):
            if widget.window() is self:
                widget.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Wheel:
            point = self.mapFromGlobal(event.globalPosition().toPoint())
            if point.x() >= self.width() / 2:
                self.canvas.scroll_vertical(event)
                return True
        return super().eventFilter(watched, event)

    def jump_to_year(self, index):
        if index >= 0:
            self.canvas.center_on(self.year_jump.itemData(index))
            self.canvas.setFocus()

    def update_year(self, group):
        self.year.setText(group.year if group else '时间线')
        if not group:
            self.period.clear()
        else:
            month, day = group.order[1:3]
            date = f'{month}月{day}日' if day else f'{month}月' if month else ''
            count = f'{len(group.articles)} 篇' if group.articles else ''
            self.period.setText('  ·  '.join(item for item in (date, count) if item))
            self.year_jump.setCurrentText(group.year + '年' if group.kind != 'unknown' else group.label)
        self.update_navigation_hint()

    def update_navigation_hint(self, *_):
        index = self.canvas.selected_index
        if index < 0:
            self.navigation_hint.clear()
            return
        hint = '上下滚动浏览日期'
        if self.canvas.max_offset(index):
            hint += '   ·   拖动卡片下方的滚动条，或按 ← →'
        self.navigation_hint.setText(hint)

    def open_article(self, article_id):
        dialog = MemoryDialog(self.repository, self.attachments, self, article_id=article_id)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()
