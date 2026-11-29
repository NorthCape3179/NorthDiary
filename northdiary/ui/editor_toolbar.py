"""Selection formatting and explicitly separate defaults for new diary entries."""
from PySide6.QtCore import Qt, QSize, QPoint, QEvent
from PySide6.QtGui import QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QDoubleSpinBox, QToolButton,
    QDialog, QLabel, QDialogButtonBox, QFormLayout, QPushButton,
)
from northdiary.ui.font_picker import FontPicker
from northdiary.ui.icons import ui_icon
from northdiary.ui.controls import FloatingPanel
from northdiary.ui.theme import themed_css, theme_name


ALIGNMENTS = {
    Qt.AlignmentFlag.AlignLeft: ('左对齐', 'align'),
    Qt.AlignmentFlag.AlignHCenter: ('居中', 'align-center'),
    Qt.AlignmentFlag.AlignRight: ('右对齐', 'align-right'),
    Qt.AlignmentFlag.AlignJustify: ('两端对齐', 'align-justify'),
}


class TypographyPanel(FloatingPanel):
    def eventFilter(self, target, event):
        # FontPicker owns another floating list and a modal font library. Those
        # remain part of this panel even when they extend beyond its rectangle.
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress) and isinstance(target, QWidget):
            owner = target
            while owner is not None:
                if owner is self:
                    if target.window() is not self:
                        return False
                    break
                owner = owner.parentWidget()
        return super().eventFilter(target, event)


def font_fields(font, parent=None, preferences=None):
    family = FontPicker(font, preferences, parent)
    family.setMinimumWidth(100)
    family.setMaximumWidth(168)
    family.setMaxVisibleItems(12)
    family.setAccessibleName('正文字体')
    family.setToolTip('默认字体：原版 Windows 微软雅黑 UI；“更多字体”可搜索和勾选已核实免费商用的字体')
    size = QDoubleSpinBox(parent)
    size.setRange(6, 96)
    size.setDecimals(1)
    size.setSingleStep(1)
    size.setKeyboardTracking(False)
    size.setSuffix(' pt')
    size.setFixedWidth(82)
    size.setValue(font.pointSizeF() if font.pointSizeF() > 0 else 12)
    size.setAccessibleName('正文字号（磅）')
    size.setToolTip('字号单位为磅（pt），应用于选中文字或随后输入的文字')
    return family, size


class DefaultTypographyDialog(QDialog):
    def __init__(self, font, parent):
        super().__init__(parent)
        self.setWindowTitle('默认排版')
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        hint = QLabel('用于新文章；已有文章和局部格式保持原样。')
        hint.setObjectName('muted')
        layout.addWidget(hint)
        self.family, self.size = font_fields(font, self, getattr(parent, 'font_preferences', None))
        form = QFormLayout()
        form.addRow('默认字体', self.family)
        form.addRow('默认字号', self.size)
        layout.addLayout(form)
        self.preview = QLabel('把值得记住的日常，慢慢写下来。\nNorthDiary · 0123456789')
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(100)
        self.preview.setObjectName('typographyPreview')
        layout.addWidget(self.preview)
        self.family.currentFontChanged.connect(self.update_preview)
        self.size.valueChanged.connect(self.update_preview)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('保存默认')
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName('primary')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('取消')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.update_preview()

    def chosen_font(self):
        font = QFont(self.family.currentFont().family())
        font.setPointSizeF(self.size.value())
        return font

    def update_preview(self, *_):
        font = self.chosen_font()
        # A local rule overrides the application's universal UI font selector.
        family = font.family().replace('"', '')
        self.preview.setStyleSheet(f'font-family: "{family}"; font-size: {font.pointSizeF()}pt; padding: 14px;')


class EditorToolbar(QWidget):
    def __init__(self, editor, defaults_callback, parent=None, preferences=None):
        super().__init__(parent)
        self.editor = editor
        self.setObjectName('formatToolbar')
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.font_button = self.tool('A', '字体与字号', self.toggle_font_panel)
        self.font_button.setCheckable(True)
        self.font_button.setStyleSheet('font-size: 18px;')
        row.addWidget(self.font_button)
        self.font_panel = TypographyPanel(self.font_button)
        self.font_panel.setObjectName('typographyPanel')
        panel_layout = QVBoxLayout(self.font_panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)
        panel_layout.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(10)
        self.family, self.size = font_fields(editor.document().defaultFont(), self.font_panel, preferences)
        self.family.setMinimumWidth(168)
        form.addRow('字体', self.family)
        form.addRow('字号', self.size)
        panel_layout.addLayout(form)
        self.defaults = QPushButton('默认排版…', self.font_panel)
        self.defaults.setToolTip('设置新文章的默认字体与字号')
        self.defaults.clicked.connect(lambda: self.open_defaults(defaults_callback))
        panel_layout.addWidget(self.defaults)
        self.font_panel.installEventFilter(self)
        self.family.currentFontChanged.connect(self.change_family)
        self.size.valueChanged.connect(self.change_size)
        self.bold = self.tool('B', '加粗  Ctrl+B', lambda: self.emphasis('bold'))
        self.italic = self.tool('I', '斜体  Ctrl+I', lambda: self.emphasis('italic'))
        self.underline = self.tool('U', '下划线  Ctrl+U', lambda: self.emphasis('underline'))
        for button, css in ((self.bold, 'font-weight:700;'), (self.italic, 'font-style:italic;'),
                            (self.underline, 'text-decoration:underline;')):
            button.setCheckable(True)
            button.setStyleSheet(css)
            row.addWidget(button)
        self.alignment = self.tool('', '段落对齐', self.toggle_alignment_panel)
        self.alignment.setIconSize(QSize(18, 18))
        self.alignment.setCheckable(True)
        self.align_panel = FloatingPanel(self.alignment)
        self.align_panel.setObjectName('alignmentPanel')
        self.align_panel.installEventFilter(self)
        align_row = QHBoxLayout(self.align_panel)
        align_row.setContentsMargins(5, 5, 5, 5)
        align_row.setSpacing(3)
        self.align_buttons = {}
        for flag, (title, _) in ALIGNMENTS.items():
            button = self.tool('', title, lambda checked=False, value=flag: self.set_alignment(value))
            button.setCheckable(True)
            button.setIconSize(QSize(18, 18))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            align_row.addWidget(button)
            self.align_buttons[flag] = button
        row.addWidget(self.alignment)
        row.addStretch()
        for key, attribute in [('Ctrl+B', 'bold'), ('Ctrl+I', 'italic'), ('Ctrl+U', 'underline')]:
            shortcut = QShortcut(QKeySequence(key), editor)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda value=attribute: self.emphasis(value))
        editor.currentCharFormatChanged.connect(self.sync_format)
        editor.cursorPositionChanged.connect(self.sync_alignment)
        editor.selectionChanged.connect(self.sync_underline)
        editor.document().contentsChanged.connect(self.sync_underline)
        editor.document().contentsChanged.connect(self.sync_alignment)
        self.sync_format(editor.currentCharFormat())
        self.refresh_icons()

    def refresh_icons(self):
        self.align_icons = {flag: ui_icon(icon, self) for flag, (_, icon) in ALIGNMENTS.items()}
        for flag, button in self.align_buttons.items():
            button.setIcon(self.align_icons[flag])
        self.sync_alignment()

    def toggle_alignment_panel(self):
        if self.align_panel.isVisible() or self.editor.isReadOnly():
            self.align_panel.hide()
            self.alignment.setChecked(False)
            return
        self.font_panel.hide()
        self.sync_alignment()
        self.show_panel(self.align_panel, self.alignment)
        self.align_buttons[self.paragraph_alignment()].setFocus()

    def toggle_font_panel(self):
        if self.font_panel.isVisible():
            self.font_panel.hide()
            return
        if self.editor.isReadOnly() or not self.font_button.isEnabled():
            self.font_button.setChecked(False)
            return
        self.align_panel.hide()
        self.sync_format(self.editor.currentCharFormat())
        self.show_panel(self.font_panel, self.font_button)

    def show_panel(self, panel, anchor):
        name = theme_name(self)
        panel.setProperty('colorTheme', name)
        panel.setPalette(self.palette())
        css = f'QFrame#{panel.objectName()} {{ background: #fffefa; border: 1px solid #d6dfd1; border-radius: 8px; }}'
        panel.setStyleSheet(themed_css(css, name in ('dark', 'wine', 'radio'), name))
        panel.adjustSize()
        screen = anchor.screen().availableGeometry()
        point = anchor.mapToGlobal(QPoint(0, anchor.height()+4))
        if point.y()+panel.height() > screen.bottom()+1:
            point.setY(anchor.mapToGlobal(QPoint(0, -panel.height()-4)).y())
        panel.move(max(screen.left(), min(point.x(), screen.right()-panel.width()+1)),
                   max(screen.top(), min(point.y(), screen.bottom()-panel.height()+1)))
        panel.show()
        panel.raise_()
        panel.activateWindow()
        anchor.setChecked(True)

    def open_defaults(self, callback):
        self.font_panel.hide()
        callback()

    def eventFilter(self, target, event):
        if target is self.font_panel and event.type() == QEvent.Type.Hide:
            self.family.hidePopup()
            self.font_button.setChecked(False)
        elif target is self.align_panel and event.type() == QEvent.Type.Hide:
            self.alignment.setChecked(False)
        return super().eventFilter(target, event)

    def tool(self, text, tip, callback=None):
        button = QToolButton(self)
        button.setObjectName('formatTool')
        button.setText(text)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setFixedSize(30, 30)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if callback:
            button.clicked.connect(callback)
        return button

    def apply_format(self, fmt):
        if self.editor.isReadOnly():
            return
        # QTextEdit merges only the selection (or the subsequent input format),
        # never implicitly expands an empty selection to the current word.
        self.editor.mergeCurrentCharFormat(fmt)
        if not self.font_panel.isVisible():
            self.editor.setFocus()

    def change_family(self, font):
        fmt = QTextCharFormat()
        fmt.setFontFamilies([font.family()])
        self.apply_format(fmt)

    def change_size(self, size):
        fmt = QTextCharFormat()
        fmt.setFontPointSize(size)
        self.apply_format(fmt)

    def selection_underlined(self):
        cursor = self.editor.textCursor()
        if not cursor.hasSelection():
            return self.editor.currentCharFormat().fontUnderline()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        found_text = False
        for block in self.editor.paragraph_blocks():
            fragments = block.begin()
            while not fragments.atEnd():
                fragment = fragments.fragment()
                if fragment.position() >= end:
                    break
                if fragment.position() + fragment.length() > start:
                    fmt = fragment.charFormat()
                    if not fmt.isImageFormat():
                        if not fmt.fontUnderline():
                            return False
                        found_text = True
                fragments += 1
        return found_text

    def sync_underline(self):
        self.underline.setChecked(self.selection_underlined())

    def emphasis(self, kind):
        current = self.editor.currentCharFormat()
        fmt = QTextCharFormat()
        if kind == 'bold':
            fmt.setFontWeight(QFont.Weight.Normal if current.fontWeight() >= QFont.Weight.Bold else QFont.Weight.Bold)
        elif kind == 'italic':
            fmt.setFontItalic(not current.fontItalic())
        else:
            fmt.setFontUnderline(not self.selection_underlined())
        self.apply_format(fmt)
        if kind == 'underline':
            self.sync_underline()

    def set_alignment(self, alignment):
        if self.editor.isReadOnly():
            return
        self.align_panel.hide()
        fmt = QTextBlockFormat()
        fmt.setAlignment(alignment)
        cursor = QTextCursor(self.editor.document())
        cursor.beginEditBlock()
        for block in self.editor.paragraph_blocks():
            if block.blockFormat().alignment() != alignment:
                cursor.setPosition(block.position())
                cursor.mergeBlockFormat(fmt)
        cursor.endEditBlock()
        self.sync_alignment()
        self.editor.setFocus()

    def paragraph_alignment(self):
        alignment = self.editor.alignment() & Qt.AlignmentFlag.AlignHorizontal_Mask
        return alignment if alignment in ALIGNMENTS else Qt.AlignmentFlag.AlignLeft

    def sync_alignment(self):
        alignment = self.paragraph_alignment()
        icon = self.align_icons[alignment]
        if self.alignment.icon().cacheKey() != icon.cacheKey():
            self.alignment.setIcon(icon)
        for flag, button in self.align_buttons.items():
            button.setChecked(flag == alignment)

    def sync_format(self, fmt):
        font = fmt.font().resolve(self.editor.document().defaultFont())
        self.family.blockSignals(True)
        self.size.blockSignals(True)
        self.family.setCurrentFont(font)
        self.size.setValue(font.pointSizeF() if font.pointSizeF() > 0 else font.pixelSize()*72/96)
        self.family.blockSignals(False)
        self.size.blockSignals(False)
        self.bold.setChecked(fmt.fontWeight() >= QFont.Weight.Bold)
        self.italic.setChecked(fmt.fontItalic())
        self.sync_underline()

    def set_editable(self, editable):
        for widget in (self.font_button, self.family, self.size, self.bold, self.italic, self.underline, self.alignment):
            widget.setEnabled(editable)
        if not editable:
            self.font_panel.hide()
            self.align_panel.hide()
