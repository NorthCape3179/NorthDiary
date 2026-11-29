"""Choose a diary theme from screenshots of the empty desktop application."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QPushButton, QScrollArea,
    QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)


PREVIEWS = Path(__file__).resolve().parents[1] / 'resources' / 'theme-previews'


class ThemePicker(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle('外观与主题')
        screen = window.screen().availableGeometry()
        width = min(984, screen.width() - 32)
        self.setFixedWidth(width)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        gallery = QWidget()
        grid = QGridLayout(gallery)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        preview_width = max(48, (width - 80) // 4 - 16)
        preview_size = QSize(preview_width, round(preview_width * 0.62))
        for index, (key, action) in enumerate(window.theme_actions.items()):
            card = QToolButton()
            card.setObjectName('themePreviewCard')
            card.setDefaultAction(action)
            card.setIcon(QIcon(str(PREVIEWS / (key + '.png'))))
            card.setIconSize(preview_size)
            card.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            card.setFixedHeight(preview_size.height() + 38)
            card.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            card.clicked.connect(self.accept)
            grid.addWidget(card, index // 4, index % 4)
            if action.isChecked():
                card.setFocus()
        grid.setRowStretch(grid.rowCount(), 1)
        scroll.setWidget(gallery)
        layout.addWidget(scroll, 1)

        footer = QHBoxLayout()
        mode = QPushButton(window.theme_mode_action.text())
        mode.clicked.connect(window.theme_mode_action.trigger)
        mode.clicked.connect(self.accept)
        footer.addWidget(mode)
        footer.addStretch()
        close = QPushButton('关闭')
        close.clicked.connect(self.reject)
        footer.addWidget(close)
        layout.addLayout(footer)
        rows = (len(window.theme_actions) + 3) // 4
        self.resize(width, min(screen.height() - 64, 100 + rows * (preview_size.height() + 46)))
