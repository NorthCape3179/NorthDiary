import unittest
import test_ui
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QToolButton
from northdiary.ui.main_window import MainWindow


class SplitThemeTests(unittest.TestCase):
    setUp = test_ui.WindowTests.setUp
    tearDown = test_ui.WindowTests.tearDown

    def test_gallery_opens_in_four_columns_and_applies_clicked_theme(self):
        window = self.window
        positions, available, selected = {}, [], []

        def choose_card():
            dialog = test_ui.APP.activeModalWidget()
            cards = dialog.findChildren(QToolButton, 'themePreviewCard')
            for card in cards:
                action = card.defaultAction()
                grid = card.parentWidget().layout()
                key = next(key for key, value in window.theme_actions.items() if value is action)
                positions[key] = grid.getItemPosition(grid.indexOf(card))[:2]
                available.append(not card.icon().pixmap(card.iconSize()).isNull())
                if card.isChecked():
                    selected.append(key)
            next(card for card in cards if card.defaultAction() is window.theme_actions['letter']).click()

        initial = window.property('colorTheme')
        QTimer.singleShot(0, choose_card)
        window.theme_button.click()
        self.assertEqual(positions, {key: divmod(i, 4) for i, key in enumerate(window.theme_actions)})
        self.assertTrue(all(available))
        self.assertEqual(selected, [initial])
        self.assertEqual(window.property('colorTheme'), 'letter')

    def test_independent_theme_choices_and_restart(self):
        w=self.window
        for key in ('burgundy','wine','citrus','dark','cream','wine','burgundy'):
            w.theme_actions[key].trigger()
            self.assertEqual(w.property('colorTheme'),key)
        w.theme_mode_action.trigger()
        self.assertEqual(w.property('colorTheme'),'wine')
        self.assertTrue(w.theme_actions['wine'].isChecked())
        w.theme_mode_action.trigger()
        self.assertEqual(w.property('colorTheme'),'burgundy')
        self.assertTrue(w.theme_actions['burgundy'].isChecked())
        other=MainWindow(self.database)
        try:
            self.assertEqual(other.property('colorTheme'),'burgundy')
            self.assertTrue(other.theme_actions['burgundy'].isChecked())
        finally:other.close()
