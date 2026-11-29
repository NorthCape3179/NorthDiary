"""Pixel-based wheel scrolling shared by the article list and editor."""

from math import exp

from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Qt


class SmoothWheelScroll(QObject):
    WHEEL_STEP = 42.0
    NORMAL_SPEED = 420.0
    MAX_SPEED = 2400.0
    MAX_BACKLOG = 720.0

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.scrollbar = view.verticalScrollBar()
        self.position = float(self.scrollbar.value())
        self.target = self.position
        self.applying = False
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.advance)
        self.scrollbar.sliderPressed.connect(self.stop)
        self.scrollbar.actionTriggered.connect(self.stop)
        self.scrollbar.rangeChanged.connect(self.stop)
        self.scrollbar.valueChanged.connect(self.track_value)

    def stop(self):
        self.timer.stop()
        self.position = float(self.scrollbar.value())
        self.target = self.position

    def track_value(self, value):
        if not self.applying:
            self.stop()

    def handle(self, event):
        pixels = event.pixelDelta().y()
        angle = event.angleDelta().y()
        if (not pixels and not angle) or self.scrollbar.maximum() <= self.scrollbar.minimum():
            return False

        delta = -pixels * .8 if pixels else -angle / 120.0 * self.WHEEL_STEP
        if delta * (self.target - self.position) < 0:
            self.target = self.position
        backlog = min(self.MAX_BACKLOG, max(4 * self.WHEEL_STEP, 1.5 * self.view.viewport().height()))
        lower = max(self.scrollbar.minimum(), self.position - backlog)
        upper = min(self.scrollbar.maximum(), self.position + backlog)
        self.target = max(lower, min(upper, self.target + delta))
        if abs(self.target - self.position) >= .5 and not self.timer.isActive():
            self.clock.start()
            self.timer.start()
        event.accept()
        return True

    def advance(self):
        dt = min(50, max(1, self.clock.restart())) / 1000.0
        remaining = self.target - self.position
        # One notch keeps its old pace. A larger pending distance raises the
        # speed limit so repeated wheel events can move through long entries.
        speed = min(self.MAX_SPEED, max(self.NORMAL_SPEED, abs(remaining) / .10))
        step = min(abs(remaining) * (1 - exp(-dt / .065)), speed * dt)
        self.position += step if remaining >= 0 else -step
        finished = abs(self.target - self.position) < .5
        if finished:
            self.position = self.target

        self.applying = True
        try:
            self.scrollbar.setValue(round(self.position))
        finally:
            self.applying = False
        if finished:
            self.stop()
