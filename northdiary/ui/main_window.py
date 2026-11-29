from pathlib import Path

from PySide6.QtCore import QDate, QTimer, Qt, QUrl, QSize, QSettings
from PySide6.QtGui import QAction, QFont, QImageReader, QKeySequence, QIcon, QDesktopServices
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QLabel, QPushButton,
    QLineEdit, QListWidget, QListWidgetItem, QFileDialog, QMessageBox, QInputDialog, QScrollArea, QFrame, QToolButton, QMenu, QStackedWidget, QGridLayout, QSizePolicy,
)

from northdiary import __version__
from northdiary.models import ArticleSummary, UNKNOWN_DATE
from northdiary.storage.people import PeopleRepository
from northdiary.services.attachments import AttachmentService
from northdiary.services.epub import EpubExporter
from northdiary.services.importing import EpubImporter
from northdiary.ui.export_dialog import ExportDialog
from northdiary.services.backup import BackupService
from northdiary.storage.repository import ArticleRepository
from northdiary.ui.editor import ArticleEditor
from northdiary.ui.theme import STYLE, apply_theme, color
from northdiary.ui.image_viewer import ImageViewer, read_image
from northdiary.ui.timeline import Timeline
from northdiary.ui.radio_theme import RadioStation
from northdiary.ui.letter_theme import LetterFooter
from northdiary.ui.reference_themes import SidebarOrnament
from northdiary.ui.tag_picker import TagPicker
from northdiary.ui.article_list import ArticleList
from northdiary.ui.controls import ComboBox as QComboBox, ButtonFeedback, FloatingPanel, SplitToolButton
from northdiary.ui.trash_dialog import TrashDialog
from northdiary.ui.icons import pin_icon, landscape_icon, date_sort_icon, ui_icon
from northdiary.ui.season_background import SeasonPaper
from northdiary.ui.image_board import ImageBoard
from northdiary.ui.image_import_dialog import choose_image_compression
from northdiary.ui.category_picker import CategoryPicker
from northdiary.ui.overview_dialog import OverviewDialog
from northdiary.ui.date_picker import DateInput, matches_day
from northdiary.ui.header_tools import HeaderTools
from northdiary.ui.about_dialog import AboutButton, AboutDialog
from northdiary.ui.lyrics_board import LyricsBoard, lyrics_icon
from northdiary.ui.window_chrome import install_window_chrome, style_main_window
from northdiary.ui.editor_toolbar import EditorToolbar, DefaultTypographyDialog
from northdiary.ui.font_picker import FontPreferences


def label(text, name='muted'):
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


class MainWindow(QMainWindow):
    def __init__(self, database):
        super().__init__()
        install_window_chrome()
        self.database = database
        self.repository = ArticleRepository(database)
        self.attachments = AttachmentService(database)
        self.backups = BackupService(database)
        self.person_ids = []
        self.current_id = None
        self.loading = False
        self.dirty = False
        self.trash = False
        self.category = None
        self.tag = None
        self.selected_categories = None
        self.selected_tags = None
        self.outside = False
        self.browse_date = None
        self.list_mode = 'all'
        self.sort_key = 'diary_desc'
        self.setWindowTitle('NorthDiary · 留下值得记住的日常')
        self.resize(1280, 820)
        self.setMinimumSize(1000, 640)
        self.setStyleSheet(STYLE)
        self.list_refresh_timer = QTimer(self)
        self.list_refresh_timer.setSingleShot(True)
        self.list_refresh_timer.timeout.connect(self.refresh_list)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(900)
        self.timer.timeout.connect(lambda: self.save(False))
        self.ui_settings = QSettings(str(database.root / 'ui.ini'), QSettings.Format.IniFormat)
        self.font_preferences = FontPreferences(self.ui_settings, self)
        self.build_ui()
        style_main_window(self)
        self.button_feedback = ButtonFeedback(self)
        self.default_body_font = self.font_preferences.new_entry_font()
        self.lyrics_board.bind_settings(self.ui_settings)
        self.header_tools.set_collapsed(self.ui_settings.value('header_collapsed', False, type=bool), animate=False)
        self.header_tools.collapsedChanged.connect(self.remember_header_state)
        self.recent_ids = self.ui_settings.value('recent_articles', [], type=list)
        if not self.ui_settings.value('sidebar_date_default_v1', False, type=bool):
            self.ui_settings.setValue('article_sort', 'diary_desc')
            self.ui_settings.setValue('sidebar_date_default_v1', True)
            self.ui_settings.sync()
        saved_sort = self.ui_settings.value('article_sort', 'diary_desc')
        index = self.sort_combo.findData(saved_sort)
        self.sort_combo.blockSignals(True)
        self.sort_combo.setCurrentIndex(max(0, index))
        self.sort_combo.blockSignals(False)
        self.sort_key = self.sort_combo.currentData()
        self.set_theme(self.ui_settings.value('dark', False, type=bool), self.ui_settings.value('theme_name', ''))
        self.set_background(self.ui_settings.value('season_background', True, type=bool))
        self.refresh_categories()
        self.outside = self.ui_settings.value('outside_timeline', False, type=bool)
        self.repository.outside = self.outside
        self.apply_space_ui()
        self.refresh_list()
        if self.article_list.count():
            self.article_list.setCurrentRow(0)
        else:
            self.load_article(None)

    def button(self, text, callback, primary=False):
        widget = QPushButton(text)
        if primary:
            widget.setObjectName('primary')
        widget.clicked.connect(callback)
        return widget

    def build_ui(self):
        self.compact_icons = []
        frame = QWidget()
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(20, 16, 20, 8)
        self.main_header = QWidget()
        self.main_header.setObjectName('mainDiaryHeader')
        self.main_header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        header = QHBoxLayout(self.main_header)
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(label('NorthDiary', 'brand'))
        self.space_button = self.button('时间线之外', self.toggle_space, True)
        header.addWidget(self.space_button)
        self.studio_button = self.button('AI 工作室', self.toggle_studio)
        header.addWidget(self.studio_button)
        self.scene_button = self.button('秋日湖畔', self.toggle_scene)
        header.addWidget(self.scene_button)
        self.scene_controls = QWidget()
        self.scene_controls.setObjectName('sceneControls')
        scene_tools = QHBoxLayout(self.scene_controls)
        scene_tools.setContentsMargins(2, 0, 0, 0)
        scene_tools.setSpacing(4)
        for title, command in (
            ('暂停 / 继续', 'pause'),
            ('全屏', 'fullscreen'),
            ('场景设置', 'debug-toggle'),
        ):
            callback = (self.toggle_scene_fullscreen if command == 'fullscreen' else
                        lambda checked=False, name=command: self.autumn_scene.click_control(name))
            scene_tools.addWidget(self.button(title, callback))
        scene_lyrics = self.button('同步歌词', self.set_scene_lyrics)
        scene_lyrics.setCheckable(True)
        scene_tools.insertWidget(1, scene_lyrics)
        header.addWidget(self.scene_controls)
        self.scene_controls.hide()
        header.addStretch()
        self.header_tools = HeaderTools()
        self.background_button = QToolButton()
        self.background_button.setObjectName('articleTool')
        self.background_button.setFixedSize(30, 30)
        self.background_button.setIconSize(QSize(20, 20))
        self.background_button.setCheckable(True)
        self.background_button.setAccessibleName('季节背景')
        self.background_button.clicked.connect(lambda checked: self.set_background(checked))
        self.header_tools.add_widget(self.background_button)
        self.lyrics_button = QToolButton()
        self.lyrics_button.setObjectName('lyricsToggle')
        self.lyrics_button.setStyleSheet('QToolButton#lyricsToggle { background: transparent; border: none; border-radius: 6px; padding: 0; } QToolButton#lyricsToggle:hover { background: #e0e8db; } QToolButton#lyricsToggle:checked { background: #315c4d; } QToolButton#lyricsToggle:checked:hover { background: #416f5d; }')
        self.lyrics_button.setFixedSize(30, 30)
        self.lyrics_button.setIconSize(QSize(18, 18))
        self.lyrics_button.setCheckable(True)
        self.lyrics_button.setAccessibleName('显示歌词')
        self.lyrics_button.setToolTip('歌词：读取网易云播放信息，以当前歌名、歌手、专辑和时长查询网易云歌词及 LRCLIB；在中央底部显示，不切换阅读模式')
        self.lyrics_button.clicked.connect(self.toggle_lyrics)
        self.lyrics_button.toggled.connect(self.update_lyrics_icon)
        self.lyrics_button.toggled.connect(scene_lyrics.setChecked)
        self.header_tools.add_widget(self.lyrics_button)
        self.lyrics_options_button = self.compact_button('lyrics', '歌词设置', self.toggle_lyrics_options)
        self.header_tools.add_widget(self.lyrics_options_button)
        self.lyrics_options = None
        self.theme_button = self.compact_button('theme', '外观与主题', self.choose_theme)
        self.theme_mode_action = QAction(self)
        self.theme_mode_action.triggered.connect(lambda: self.set_theme(not bool(self.property('darkTheme'))))
        from PySide6.QtGui import QActionGroup
        self.theme_group = QActionGroup(self)
        self.theme_actions = {}
        for title, key in [('鼠尾草绿白', 'light'), ('浅咖米白', 'cream'), ('酒红米白', 'burgundy'),
                           ('橙绿米白', 'citrus'), ('蓝与纯白', 'blue'), ('灰与浅灰', 'gray'),
                           ('灰黑夜色', 'dark'), ('黑红夜色', 'wine'), ('午夜电台', 'radio'), ('纸间来信', 'letter'),
                           ('苔蘚与旧木', 'moss'), ('昭和电子仪器', 'showa')]:
            action = QAction(title, self)
            action.setCheckable(True)
            self.theme_group.addAction(action)
            action.triggered.connect(lambda checked=False, value=key: self.set_theme(value in ('dark', 'wine', 'radio'), value))
            self.theme_actions[key] = action
        self.header_tools.add_widget(self.theme_button)
        from northdiary.ui.storage_actions import change_location
        self.settings_button = self.compact_button('folder', '切换数据文件夹', lambda: change_location(self, False),
                                                   button_type=SplitToolButton)
        self.settings_button.setToolTip('切换数据文件夹；点箭头可打开当前目录或迁移日记')
        self.settings_button.setProperty('splitMenu', True)
        self.settings_button.setFixedWidth(48)
        settings_menu = QMenu(self.settings_button)
        settings_menu.addAction('打开当前数据文件夹',
                                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.database.root))))
        settings_menu.addAction('迁移当前数据到新文件夹…', lambda: change_location(self, True))
        self.settings_button.setMenu(settings_menu)
        self.settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.header_tools.add_widget(self.settings_button)
        self.random_memory_button = self.compact_button('random', '随机回忆', self.open_random_memory)
        self.header_tools.add_widget(self.random_memory_button)
        self.diary_save_button = self.compact_button('save', '保存  Ctrl+S', lambda: self.save(True))
        self.diary_save_button.setProperty('buttonTone', 'accent')
        self.header_tools.add_widget(self.diary_save_button)
        header.addWidget(self.header_tools)
        self.about_button = AboutButton()
        self.about_button.clicked.connect(self.open_about)
        header.addWidget(self.about_button)
        outer.addWidget(self.main_header)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.workspace_stack = QStackedWidget()
        self.workspace_stack.addWidget(self.splitter)
        outer.addWidget(self.workspace_stack, 1)
        self.setCentralWidget(frame)

        self.build_sidebar()
        self.build_editor_area()
        self.build_properties_panel()
        self.splitter.setSizes([245, 690, 255])
        status = self.statusBar()
        directory = QLabel('数据目录：' + str(self.database.root))
        directory.setToolTip(str(self.database.root))
        directory.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        status.addWidget(directory, 1)
        self.last_saved_at = ''
        self.save_state = label('')
        self.save_state.setWordWrap(False)
        self.save_state.setContentsMargins(6, 0, 8, 0)
        self.save_state.setToolTip('当前文章最后一次成功保存的时间')
        status.addPermanentWidget(self.save_state)

        for signal in (self.title.textChanged, self.date.dateChanged,
                       self.editor.textChanged, self.categories.changed, self.tags.changed):
            signal.connect(self.mark_dirty)
        save_action = QAction('保存', self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(lambda: self.save(True))
        self.addAction(save_action)
        new_action = QAction('新建文章', self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self.new_article)
        self.addAction(new_action)
        self.diary_actions = (save_action, new_action)
        fullscreen_action = QAction('切换全屏', self)
        fullscreen_action.setShortcut(QKeySequence('F11'))
        fullscreen_action.triggered.connect(self.toggle_fullscreen)
        self.addAction(fullscreen_action)
        exit_fullscreen = QAction('退出全屏', self)
        exit_fullscreen.setShortcut(QKeySequence('Escape'))
        exit_fullscreen.triggered.connect(self.leave_fullscreen)
        self.addAction(exit_fullscreen)
        from northdiary.ui.ai_studio import AIStudio
        self.ai_studio = AIStudio(self.database, self)
        self.ai_studio.articleRequested.connect(self.open_studio_article)
        self.workspace_stack.addWidget(self.ai_studio)
        from northdiary.ui.autumn_scene import AutumnScene
        self.autumn_scene = AutumnScene(self.lyrics_board, self.lyrics_button, self)
        self.autumn_scene.lyricsToggled.connect(self.set_scene_lyrics)
        self.autumn_scene.fullscreenRequested.connect(self.set_scene_fullscreen)
        self.workspace_stack.addWidget(self.autumn_scene)

    def build_sidebar(self):
        sidebar = QWidget()
        sidebar.setObjectName('sidebar')
        left = QVBoxLayout(sidebar)
        left.setContentsMargins(16, 20, 16, 16)
        left.addWidget(label('我的文集', 'section'))
        left.addWidget(self.button('＋  新建文章', self.new_article, True))
        self.search = QLineEdit()
        self.search.setPlaceholderText('搜索标题与正文…')
        left.addWidget(self.search)
        self.category_filter = QComboBox()
        self.category_filter.addItem('所有分类', None)
        self.category_filter.currentIndexChanged.connect(self.change_category)
        self.category_filter.setParent(sidebar)
        self.category_filter.hide()
        from northdiary.ui.definition_menu import bind_combo
        bind_combo(self.category_filter, self, 'categories')
        self.tag_filter = QComboBox()
        self.tag_filter.addItem('所有标签', None)
        self.tag_filter.currentIndexChanged.connect(self.change_tag)
        self.tag_filter.setParent(sidebar)
        self.tag_filter.hide()
        filter_row = QHBoxLayout()
        self.category_filter_button = self.button('分类', lambda: self.choose_label_filter('categories'))
        self.tag_filter_button = self.button('标签', lambda: self.choose_label_filter('tags'))
        filter_row.addWidget(self.category_filter_button, 1)
        filter_row.addWidget(self.tag_filter_button, 1)
        left.addLayout(filter_row)
        bind_combo(self.tag_filter, self, 'tags')
        self.list_count = label('0 篇文章')
        mode_row = QHBoxLayout()
        mode_row.addWidget(self.list_count, 1)
        self.article_mode = QComboBox()
        self.article_mode.addItem('全部文章', 'all')
        self.article_mode.addItem('所选日期', 'date')
        self.article_mode.addItem('最近打开', 'recent')
        self.article_mode.setToolTip('跨日期查看全部文章，按所选日期浏览，或查看最近打开')
        self.article_mode.setFixedHeight(30)
        self.article_mode.setStyleSheet('QComboBox { padding: 3px 20px 3px 6px; font-size: 11px; }')
        self.article_mode.setMinimumContentsLength(6)
        self.article_mode.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.article_mode.currentIndexChanged.connect(self.change_article_mode)
        mode_row.addWidget(self.article_mode)
        self.date_sort_button = QToolButton()
        self.date_sort_button.setObjectName('articleTool')
        self.date_sort_button.setFixedSize(30, 30)
        self.date_sort_button.setIconSize(QSize(24, 24))
        self.date_sort_button.clicked.connect(self.toggle_date_sort)
        mode_row.addWidget(self.date_sort_button)
        left.addLayout(mode_row)
        self.sort_combo = QComboBox()
        for text, key in [('文章日期：最新优先', 'diary_desc'), ('文章日期：最早优先', 'diary_asc'),
                          ('创建时间：最新优先', 'created_desc'), ('创建时间：最早优先', 'created_asc'),
                          ('修改时间：最新优先', 'updated_desc'), ('修改时间：最早优先', 'updated_asc'),
                          ('标题：升序', 'title'), ('手动排列', 'manual')]:
            self.sort_combo.addItem(text, key)
        self.sort_combo.setToolTip('置顶文章始终在前，各组内按此规则排序；标题按字符顺序排列')
        self.sort_combo.currentIndexChanged.connect(self.change_sort)
        self.sort_combo.setParent(sidebar)
        self.sort_combo.hide()
        self.article_list = ArticleList()
        self.article_list.orderRequested.connect(self.reorder_articles)
        self.article_list.currentItemChanged.connect(self.select_article)
        self.article_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.article_list.customContextMenuRequested.connect(self.show_article_menu)
        left.addWidget(self.article_list, 1)
        self.article_list.draftConfirmRequested.connect(self.confirm_article)
        self.draft_section = QWidget()
        self.draft_section.setObjectName('draftSection')
        draft_layout = QVBoxLayout(self.draft_section)
        draft_layout.setContentsMargins(0, 0, 0, 0)
        draft_layout.setSpacing(2)
        draft_divider = QFrame(); draft_divider.setFrameShape(QFrame.Shape.HLine)
        draft_layout.addWidget(draft_divider)
        self.draft_count = label('待确认 · 0'); draft_layout.addWidget(self.draft_count)
        from northdiary.ui.draft_list import DraftList
        self.draft_list = DraftList()
        self.draft_list.currentItemChanged.connect(self.select_draft)
        self.draft_list.confirmRequested.connect(self.confirm_article)
        self.draft_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.draft_list.customContextMenuRequested.connect(self.show_draft_menu)
        draft_layout.addWidget(self.draft_list)
        left.addWidget(self.draft_section)
        self.draft_section.hide()

        self.timeline_overview_button = self.button('时间线总览', self.open_timeline_overview)
        left.addWidget(self.timeline_overview_button)
        left.addWidget(self.button('文章总览', self.open_overview))
        self.people_archive_button = self.button('人物档案', self.open_people)
        left.addWidget(self.people_archive_button)
        self.trash_button = self.button('回收站', self.open_trash)
        left.addWidget(self.trash_button)
        self.search.textChanged.connect(self.filter_search)
        self.radio_station = RadioStation(sidebar)
        left.addWidget(self.radio_station)
        self.radio_station.hide()
        self.theme_ornament = SidebarOrnament(sidebar)
        left.addWidget(self.theme_ornament)
        self.theme_ornament.hide()
        self.splitter.addWidget(sidebar)

    def build_editor_area(self):
        paper = SeasonPaper()
        self.paper = paper
        paper.setObjectName('paper')
        center = QVBoxLayout(paper)
        self.center_layout = center
        center.setContentsMargins(30, 12, 30, 20)
        center.setSpacing(6)
        row = QHBoxLayout()
        self.date_label = label('日期')
        row.addWidget(self.date_label)
        self.date = DateInput(QDate.currentDate())
        self.date.dateChanged.connect(self.update_date_background)
        self.date.dateChanged.connect(self.select_creation_date)
        self.update_date_background()
        row.addWidget(self.date)
        self.timeline = Timeline()
        self.date.dateChanged.connect(lambda date: self.timeline.setDate(date) if not self.loading or not self.browse_date else None)
        self.timeline_preview_timer = QTimer(self)
        self.timeline_preview_timer.setSingleShot(True)
        self.timeline_preview_timer.setInterval(150)
        self.timeline_preview_timer.timeout.connect(self.apply_timeline_preview)
        self.pending_timeline_date = None
        self.timeline.dateSelected.connect(self.commit_timeline_day)
        self.timeline.datePreviewed.connect(self.preview_timeline_day)
        row.addWidget(self.timeline, 1)
        self.date_scope_button = self.button('当前日期', self.toggle_date_scope)
        row.addWidget(self.date_scope_button)
        self.preview = self.button('阅读模式', self.toggle_preview)
        self.preview.setCheckable(True)
        self.preview.setProperty('buttonTone', 'accent')
        row.addWidget(self.preview)
        center.addLayout(row)
        self.title = QLineEdit()
        self.title.setObjectName('title')
        self.title.setPlaceholderText('给今天一个标题')
        self.editor_heading = QGridLayout()
        self.editor_heading.setContentsMargins(0, 0, 0, 0)
        self.editor_heading.setVerticalSpacing(6)
        self.editor_heading.setColumnStretch(0, 1)
        self.editor_heading.addWidget(self.title, 0, 0)
        center.addLayout(self.editor_heading)
        self.editor = ArticleEditor()
        self.format_toolbar = EditorToolbar(self.editor, self.configure_default_typography, preferences=self.font_preferences)
        self.bold = self.format_toolbar.bold
        self.italic = self.format_toolbar.italic
        self.underline = self.format_toolbar.underline
        self.center_button = self.format_toolbar.alignment
        self.editor_heading.addWidget(self.format_toolbar, 1, 0)
        self.pin_button = QToolButton()
        self.pin_button.setObjectName('articleTool')
        self.pin_button.setFixedSize(34, 34)
        self.pin_button.setIconSize(QSize(25, 25))
        self.pin_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.pin_button.clicked.connect(self.toggle_pin)
        self.pin_button.setCheckable(True)
        self.pin_button.setAccessibleName('置顶文章')
        pin_column = QVBoxLayout()
        pin_column.setContentsMargins(0, 0, 0, 4)
        pin_column.addStretch()
        pin_column.addWidget(self.pin_button)
        self.editor_heading.addLayout(pin_column, 0, 1, 2, 1)
        self.format_divider = QFrame()
        self.format_divider.setObjectName('formatDivider')
        self.format_divider.setFixedHeight(1)
        center.addWidget(self.format_divider)
        self.indent_button = self.compact_button('indent', '首行缩进：再次点击取消（未选中文字时应用于全文）', self.editor_indent)
        self.indent_button.setCheckable(True)
        self.editor.selectionChanged.connect(self.sync_indent_button)
        self.editor.document().contentsChanged.connect(self.sync_indent_button)
        self.image_button = self.compact_button('image', '插入图片', self.insert_image)
        toolbar = self.format_toolbar.layout()
        toolbar.insertWidget(toolbar.count()-1, self.indent_button)
        toolbar.insertWidget(toolbar.count()-1, self.image_button)
        self.editor.setObjectName('articleEditor')
        self.editor.setStyleSheet('QTextEdit#articleEditor { background: transparent; }')
        self.editor.viewport().setAutoFillBackground(False)
        self.editor.viewport().setStyleSheet('background: transparent;')
        self.editor.imageActivated.connect(self.open_image)
        self.editor.setPlaceholderText('点击左侧「新建文章」，开始记录。')
        self.editor.document().setBaseUrl(QUrl.fromLocalFile(str(self.database.root) + '/'))
        self.editor.document().setDefaultFont(QFont(self.font_preferences.default_family, 12))
        center.addWidget(self.editor, 1)
        self.word_count = label('0 字符')
        center.addWidget(self.word_count)
        self.letter_footer = LetterFooter(paper)
        center.addWidget(self.letter_footer)
        self.letter_footer.hide()
        self.splitter.addWidget(paper)

    def build_properties_panel(self):
        properties = QWidget()
        properties.setObjectName('properties')
        right = QVBoxLayout(properties)
        right.setContentsMargins(18, 22, 18, 18)
        right.addWidget(label('文章属性', 'section'))
        right.addWidget(label('分类'))
        self.categories = CategoryPicker()
        right.addWidget(self.categories)
        right.addWidget(label('标签'))
        self.tags = TagPicker()
        right.addWidget(self.tags)
        people_row = QHBoxLayout()
        self.people_button = self.button('人物标签', self.pick_people)
        people_row.addWidget(self.people_button, 1)
        self.people_expand = QToolButton()
        self.people_expand.setArrowType(Qt.ArrowType.DownArrow)
        self.people_expand.setFixedSize(30, 30)
        self.people_expand.setCheckable(True)
        self.people_expand.setAccessibleName('展开人物引用（代号或头像）')
        self.people_expand.setToolTip('展开人物引用：可插入代号或小圆形头像')
        self.people_expand.toggled.connect(self.toggle_people_shortcuts)
        people_row.addWidget(self.people_expand)
        right.addLayout(people_row)
        self.people_shortcuts = QScrollArea()
        self.people_shortcuts.setWidgetResizable(True)
        self.people_shortcuts.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.shortcut_body = QWidget()
        shortcut_layout = QVBoxLayout(self.shortcut_body)
        shortcut_layout.setContentsMargins(8, 8, 8, 8)
        shortcut_layout.setSpacing(6)
        shortcut_layout.addWidget(label('人物引用'))
        self.person_reference_mode = QComboBox()
        self.person_reference_mode.addItems(['引用代号', '引用头像'])
        self.person_reference_mode.setAccessibleName('人物引用方式')
        self.person_reference_mode.setToolTip('引用头像会在光标处插入 24 像素的小圆形头像')
        shortcut_layout.addWidget(self.person_reference_mode)
        self.shortcut_grid = QGridLayout()
        shortcut_layout.addLayout(self.shortcut_grid, 1)
        self.shortcut_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.people_shortcuts.setWidget(self.shortcut_body)
        self.people_shortcuts.hide()
        right.addWidget(self.people_shortcuts)
        self.timestamps = label('尚未选择文章')
        self.timestamps.setTextFormat(Qt.TextFormat.PlainText)
        right.addWidget(self.timestamps)
        right.addSpacing(6)
        self.photo_panel = QWidget()
        self.photo_panel.setObjectName('photoPanel')
        self.photo_layout = QVBoxLayout(self.photo_panel)
        self.photo_layout.setContentsMargins(0, 0, 0, 0)
        self.photo_layout.setSpacing(2)
        self.photo_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.photo_title = label('文章图片', 'section')
        self.photo_title.setWordWrap(False)
        self.photo_title.setFixedHeight(20)
        self.photo_title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        self.photo_layout.addWidget(self.photo_title)
        right.addWidget(self.photo_panel)
        self.reading_nav = QWidget()
        nav = QVBoxLayout(self.reading_nav)
        nav.setContentsMargins(0, 0, 0, 0)
        nav.addWidget(label('文章浏览', 'section'))
        self.reading_date = DateInput(QDate.currentDate())
        nav.addWidget(self.reading_date)
        for previous_text, next_text, months in [('前一天', '后一天', False), ('上个月', '下个月', True)]:
            buttons = QHBoxLayout()
            buttons.addWidget(self.button(previous_text, lambda checked=False, m=months: self.shift_reading_date(-1, m)))
            buttons.addWidget(self.button(next_text, lambda checked=False, m=months: self.shift_reading_date(1, m)))
            nav.addLayout(buttons)
        pages = QHBoxLayout()
        self.previous_article = self.button('上一篇', lambda: self.step_reading_article(-1))
        self.next_article = self.button('下一篇', lambda: self.step_reading_article(1))
        pages.addWidget(self.previous_article); pages.addWidget(self.next_article)
        nav.addLayout(pages)
        self.reading_count = label('')
        nav.addWidget(self.reading_count)
        self.reading_articles = QListWidget()
        self.reading_articles.setMinimumHeight(140)
        self.reading_articles.setMaximumHeight(250)
        self.reading_articles.itemClicked.connect(lambda item: self.open_reading_article(item.data(Qt.ItemDataRole.UserRole)))
        nav.addWidget(self.reading_articles)
        self.reading_date.dateChanged.connect(self.reading_day_changed)
        right.addWidget(self.reading_nav)
        self.reading_nav.hide()
        self.image_hint = label('暂无图片')
        self.photo_layout.addWidget(self.image_hint)
        self.image_list = ImageBoard()
        self.image_list.setIconSize(QSize(96, 72))
        self.image_list.setMinimumHeight(260)
        self.image_list.setMaximumHeight(320)
        self.image_list.itemDoubleClicked.connect(lambda item: self.open_image(item.data(Qt.ItemDataRole.UserRole)))
        self.image_list.currentItemChanged.connect(lambda *_: self.update_image_actions())
        self.photo_layout.addWidget(self.image_list, 1)
        self.lyrics_board = LyricsBoard(self.paper)
        self.center_layout.addWidget(self.lyrics_board)
        self.lyrics_board.hide()
        self.image_actions = QWidget()
        action_layout = QVBoxLayout(self.image_actions)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.addWidget(label('图片操作', 'section'))
        image_tools = QHBoxLayout()
        self.locate_button = self.button('跳到引用位置', self.locate_selected_image)
        self.caption_button = self.button('编辑图注', self.edit_image_caption)
        image_tools.addWidget(self.locate_button)
        image_tools.addWidget(self.caption_button)
        action_layout.addLayout(image_tools)
        self.place_link_button = self.button('在光标处插入图片引用', self.place_selected_link)
        action_layout.addWidget(self.place_link_button)
        self.remove_link_button = self.button('移除引用（保留图片）', self.remove_selected_link)
        action_layout.addWidget(self.remove_link_button)
        self.photo_layout.addWidget(self.image_actions)
        self.image_actions.hide()
        right.addWidget(label('附件', 'section'))
        self.attachment_list = QListWidget()
        self.attachment_list.setMaximumHeight(150)
        right.addWidget(self.attachment_list)
        self.attachment_button = self.button('＋  添加附件', self.add_attachment)
        right.addWidget(self.attachment_button)
        right.addWidget(label('文集工具', 'section'))
        from northdiary.ui.controls import MenuButton
        self.export_button = MenuButton('导出')
        self.export_button.setProperty('buttonTone', 'accent')
        export_menu = QMenu(self.export_button)
        export_menu.addAction('导出备份', self.backup)
        export_menu.addAction('导出 EPUB', self.export_epub)
        export_menu.addAction('导入 NorthDiary EPUB', self.import_epub)
        export_menu.addAction('GitHub 上传与下载', self.open_github)
        self.export_button.setMenu(export_menu)
        self.export_button.open_upwards = True
        right.addWidget(self.export_button)
        self.delete_button = self.button('移入回收站', self.delete_or_restore)
        self.delete_button.setProperty('buttonTone', 'danger')
        right.addWidget(self.delete_button)
        property_scroll = QScrollArea()
        property_scroll.setWidgetResizable(True)
        property_scroll.setFrameShape(QFrame.Shape.NoFrame)
        property_scroll.setWidget(properties)
        property_scroll.setMinimumWidth(240)
        self.splitter.addWidget(property_scroll)

    def compact_button(self, icon, tip, callback=None, *, button_type=QToolButton):
        button = button_type(self)
        button.setObjectName('articleTool')
        button.setFixedSize(30, 30)
        button.setIconSize(QSize(20, 20))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setIcon(ui_icon(icon, self))
        self.compact_icons.append((button, icon))
        if callback:
            button.clicked.connect(callback)
        return button

    def toggle_studio(self):
        self.set_studio(self.workspace_stack.currentWidget() is not self.ai_studio)

    def set_studio(self, enabled):
        return self.set_workspace(self.ai_studio if enabled else self.splitter)

    def toggle_scene(self):
        target = self.splitter if self.workspace_stack.currentWidget() is self.autumn_scene else self.autumn_scene
        self.set_workspace(target)

    def set_scene_lyrics(self, enabled):
        self.lyrics_button.setChecked(enabled)
        self.sync_lyrics_layout()

    def set_workspace(self, target):
        current = self.workspace_stack.currentWidget()
        if current is target:
            return True
        if current is self.ai_studio and not self.ai_studio.library.can_leave():
            return False
        if current is self.splitter and not self.save(True):
            return False
        if getattr(self, '_scene_fullscreen', False):
            self.set_scene_fullscreen(False)
        self.timeline_preview_timer.stop()
        self.pending_timeline_date = None
        self.workspace_stack.setCurrentWidget(target)
        diary = target is self.splitter
        studio = target is self.ai_studio
        scene = target is self.autumn_scene
        self.studio_button.setText('返回日记' if studio else 'AI 工作室')
        self.scene_button.setText('返回日记' if scene else '秋日湖畔')
        self.scene_controls.setVisible(scene)
        self.space_button.setVisible(diary)
        self.diary_save_button.setVisible(diary)
        self.save_state.setVisible(diary)
        self.random_memory_button.setVisible(diary and not self.outside)
        self.background_button.setVisible(diary)
        self.lyrics_button.setVisible(diary)
        self.lyrics_options_button.setVisible(not studio)
        if self.lyrics_options:
            self.lyrics_options.hide()
        self.autumn_scene.set_active(scene)
        self.sync_lyrics_layout()
        for action in self.diary_actions:
            action.setEnabled(diary)
        if studio:
            self.ai_studio.runtime.activate()
            self.ai_studio.set_articles(self.ai_studio.article_ids)
            self.ai_studio.nav_buttons[self.ai_studio.current_page].setFocus()
        elif diary:
            self.editor.setFocus()
        return True

    def open_studio_article(self, article_id):
        try:
            article = self.repository.get(article_id)
            if article.deleted_at:
                raise ValueError('这篇文章已移入回收站，请先恢复。')
            if not self.save(True):
                return
            outside = self.repository.is_outside(article_id)
            if outside != self.outside and not self.set_space(outside):
                return
            self.search.clear()
            self.category = self.tag = None
            self.selected_categories = self.selected_tags = None
            self.clear_day()
            self.refresh_categories()
            self.refresh_filter_buttons()
            self.load_article(article_id)
            self.refresh_list()
            self.set_studio(False)
        except Exception as error:
            self.fail(error)

    def toggle_fullscreen(self):
        if self.workspace_stack.currentWidget() is self.autumn_scene:
            self.toggle_scene_fullscreen()
            return
        if self.isFullScreen():
            self.leave_fullscreen()
        else:
            self.was_maximized = self.isMaximized()
            self.showFullScreen()

    def toggle_scene_fullscreen(self):
        self.set_scene_fullscreen(not getattr(self, '_scene_fullscreen', False))

    def set_scene_fullscreen(self, enabled):
        if enabled == getattr(self, '_scene_fullscreen', False):
            return
        if enabled and self.workspace_stack.currentWidget() is not self.autumn_scene:
            return
        layout = self.centralWidget().layout()
        self._scene_fullscreen = enabled
        if enabled:
            self._scene_previous_state = self.windowState()
            self._scene_previous_margins = layout.contentsMargins()
            self._scene_previous_spacing = layout.spacing()
            self._scene_status_visible = self.statusBar().isVisible()
            for panel in self.findChildren(FloatingPanel):
                panel.hide()
            self.main_header.hide()
            self.statusBar().hide()
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
            self.showFullScreen()
        else:
            self.main_header.show()
            self.statusBar().setVisible(self._scene_status_visible)
            layout.setContentsMargins(self._scene_previous_margins)
            layout.setSpacing(self._scene_previous_spacing)
            if self._scene_previous_state & Qt.WindowState.WindowFullScreen:
                self.showFullScreen()
            elif self._scene_previous_state & Qt.WindowState.WindowMaximized:
                self.showMaximized()
            else:
                self.showNormal()
        self.autumn_scene.fullscreen = enabled
        self.autumn_scene.send_state()
        if self.autumn_scene.view:
            self.autumn_scene.view.setFocus()

    def leave_fullscreen(self):
        if getattr(self, '_scene_fullscreen', False):
            self.set_scene_fullscreen(False)
            return
        panels = [panel for panel in self.findChildren(FloatingPanel) if panel.isVisible()]
        if panels:
            for panel in panels:
                panel.hide()
            return
        if self.isFullScreen():
            if getattr(self, 'was_maximized', False):
                self.showMaximized()
            else:
                self.showNormal()

    def fail(self, error):
        QMessageBox.warning(self, '操作未完成', str(error))

    def choose_theme(self):
        from northdiary.ui.theme_picker import ThemePicker
        dialog = ThemePicker(self)
        dialog.exec()
        dialog.deleteLater()

    def set_theme(self, dark, name=None):
        if not name:
            name = self.ui_settings.value('last_dark_theme' if dark else 'last_light_theme', 'dark' if dark else 'light')
        if name not in self.theme_actions:
            name = 'dark' if dark else 'light'
        dark = name in ('dark', 'wine', 'radio')
        apply_theme(self, dark, name)
        divider_tint = color('#75827a', self)
        self.format_divider.setStyleSheet(
            f'QFrame#formatDivider {{ background: rgba({divider_tint.red()}, {divider_tint.green()}, {divider_tint.blue()}, 36%); border: none; }}'
        )
        header_margins = (12, 5, 8, 5) if name in ('moss', 'showa') else (0, 0, 0, 0)
        self.main_header.layout().setContentsMargins(*header_margins)
        self.article_mode.setMinimumContentsLength(4 if name in ('moss', 'showa') else 6)
        self.timeline.set_radio(name in ('radio', 'showa'), instrument=name == 'showa')
        self.radio_station.setVisible(name == 'radio')
        self.theme_ornament.set_theme(name)
        self.letter_footer.setVisible(name == 'letter')
        for button, icon in self.compact_icons:
            button.setIcon(ui_icon(icon, self))
        self.format_toolbar.refresh_icons()
        self.editor.refresh_link_colors()
        self.theme_actions[name].setChecked(True)
        self.theme_mode_action.setText('切换浅色模式' if dark else '切换深色模式')
        self.ui_settings.setValue('dark', dark)
        self.ui_settings.setValue('theme_name', name)
        self.ui_settings.setValue('last_dark_theme' if dark else 'last_light_theme', name)
        self.ui_settings.sync()
        self.update_pin()
        self.background_button.setIcon(landscape_icon(dark, self.devicePixelRatioF(), self.property('colorTheme')))
        self.update_lyrics_icon()
        self.lyrics_board.update()
        self.lyrics_board.canvas.update()
        self.paper.refresh_background(force=True)
        self.refresh_list()

    def set_background(self, enabled):
        self.paper.set_enabled(enabled)
        self.background_button.setChecked(enabled)
        self.background_button.setToolTip('隐藏季节背景' if enabled else '显示季节背景')
        self.ui_settings.setValue('season_background', enabled)
        self.ui_settings.sync()

    def configure_default_typography(self):
        dialog = DefaultTypographyDialog(self.default_body_font, self)
        if dialog.exec() == dialog.DialogCode.Accepted:
            self.default_body_font = dialog.chosen_font()
            self.ui_settings.setValue('editor/default_family', self.default_body_font.family())
            self.ui_settings.setValue('editor/default_size', self.default_body_font.pointSizeF())
            self.ui_settings.sync()
            self.font_preferences.changed.emit()
            self.statusBar().showMessage('默认排版已保存，将用于新文章。', 4000)

    def update_image_actions(self):
        if not hasattr(self, 'place_link_button'):
            return
        key = self.selected_image_id()
        self.image_actions.setVisible(bool(key) and not self.preview.isChecked())
        has_images = self.image_list.count() > 0
        lyrics = self.preview.isChecked() and not self.trash and self.lyrics_button.isChecked()
        self.image_list.setVisible(has_images and not lyrics)
        self.image_hint.setVisible(not has_images)
        editable = bool(self.current_id) and not self.trash and not self.preview.isChecked()
        linked = bool(key and self.editor.image_links(key))
        self.locate_button.setEnabled(linked)
        self.caption_button.setEnabled(bool(key) and editable)
        self.place_link_button.setEnabled(bool(key) and editable)
        self.remove_link_button.setEnabled(linked and editable)

    def toggle_lyrics_options(self):
        if self.lyrics_options is None:
            from northdiary.ui.lyrics_board import LyricsSettingsPopup
            self.lyrics_options = LyricsSettingsPopup(self.lyrics_options_button, self)
        self.lyrics_options.toggle()

    def update_lyrics_icon(self, *_):
        self.lyrics_button.setIcon(lyrics_icon(self, self.lyrics_button.isChecked()))

    def toggle_lyrics(self, checked):
        self.sync_lyrics_layout()

    def sync_lyrics_layout(self):
        visible = (self.lyrics_button.isChecked()
                   and self.workspace_stack.currentWidget() is self.splitter)
        self.lyrics_board.setVisible(visible)
        observing = self.lyrics_button.isChecked() and self.workspace_stack.currentWidget() in (self.splitter, self.autumn_scene)
        if self.lyrics_board.enabled != observing:
            self.lyrics_board.set_active(observing)
        self.autumn_scene.send_state()
        self.image_list.setVisible(self.image_list.count() > 0 and not (visible and self.preview.isChecked()))

    def select_creation_date(self, date):
        if self.loading or self.current_id:
            return
        self.browse_date = date.toString('yyyy-MM-dd')
        self.article_mode.blockSignals(True)
        self.article_mode.setCurrentIndex(self.article_mode.findData('date'))
        self.article_mode.blockSignals(False)
        self.list_mode = 'date'
        self.refresh_list()

    def update_date_background(self, *_):
        self.paper.month_unknown = self.date.precision in ('unknown', 'year')
        self.paper.set_article_date(self.date.date())
        self.paper.update()

    def show_save_status(self, state=''):
        saved = '上次保存  ' + self.last_saved_at if self.last_saved_at else ''
        self.save_state.setText('  ·  '.join(part for part in (state, saved) if part))

    def mark_dirty(self, *_):
        if self.loading or not self.current_id or self.trash:
            return
        self.dirty = True
        self.show_save_status('待保存')
        self.word_count.setText(f'{len(self.editor.toPlainText())} 字符')
        self.timer.start()
        self.update_image_actions()

    def save(self, notify=False):
        self.timer.stop()
        if not self.dirty or not self.current_id:
            return True
        try:
            self.show_save_status('正在保存')
            selection = self.organization_selection()
            changes = [value if value != saved else None
                       for value, saved in zip(selection, self.saved_organization)]
            self.repository.save(self.current_id, self.title.text(), self.date.text(),
                                 self.editor.toHtml(), self.editor.toPlainText(),
                                 *changes)
        except Exception as error:
            self.show_save_status('保存失败')
            self.statusBar().showMessage('保存失败 · 内容仍保留，请重试：' + str(error))
            if notify:
                self.fail(error)
            return False
        self.dirty = False
        if self.statusBar().currentMessage().startswith('保存失败'):
            self.statusBar().clearMessage()
        article = self.repository.get(self.current_id)
        self.last_saved_at = article.updated_at[:19].replace('T', ' ')
        self.show_save_status()
        self.update_timestamps(article)
        previous_title, previous_date = self.saved_title_date
        self.saved_title_date = article.title, article.diary_date
        labels_changed = selection[:2] != self.saved_organization[:2]
        self.saved_organization = selection
        if labels_changed:
            self.refresh_categories()
        filtered_labels = (self.category or self.tag or self.selected_categories is not None
                           or self.selected_tags is not None)
        if (self.search.text().strip() or self.sort_key.startswith('updated_')
                or (labels_changed and filtered_labels)
                or (previous_title != article.title and self.sort_key == 'title')
                or (previous_date != article.diary_date and
                    (self.sort_key.startswith('diary_') or self.article_mode.currentData() == 'date'))):
            self.list_refresh_timer.start(0)
        else:
            text = self.item_text(article)
            for listing in (self.article_list, self.draft_list):
                item = listing.currentItem()
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == article.id:
                    item.setText(text)
                    item.setToolTip(text)
                    row = listing.itemWidget(item)
                    if row is not None:
                        row.label.setText(text)
        return True

    def organization_selection(self):
        return (tuple(self.categories.names), tuple(self.tags.normal_names),
                tuple(self.tags.temporary_names), tuple(self.person_ids))

    def item_text(self, article):
        if isinstance(article, ArticleSummary):
            outside, count = article.outside, article.character_count
        else:
            outside, count = self.repository.is_outside(article.id), len(article.body_text)
        shown_date = '时间线之外' if outside else article.diary_date
        if shown_date == UNKNOWN_DATE:
            shown_date = '日期未设置'
        elif shown_date.endswith('-未知-未知'):
            shown_date = shown_date.split('-')[0] + ' 年'
        elif shown_date.endswith('-未知'):
            shown_date = shown_date.rsplit('-', 1)[0]
        return f'{article.title}\n{shown_date}  ·  {count} 字符'

    def refresh_drafts(self):
        rows = self.repository.list(all_spaces=True, drafts_only=True, sort='created_asc', pinned_first=False, summaries=True)
        self.draft_list.blockSignals(True)
        try:
            keys = [article.id for article in rows]
            if keys != self.draft_list.ids():
                self.draft_list.clear()
                for article in rows:
                    self.draft_list.add_article(article.id, self.item_text(article))
            else:
                for index, article in enumerate(rows):
                    item = self.draft_list.item(index); text = self.item_text(article)
                    item.setText(text); self.draft_list.itemWidget(item).label.setText(text)
            self.draft_list.setCurrentRow(keys.index(self.current_id) if self.current_id in keys else -1)
            self.draft_count.setText(f'待确认 · {len(rows)}')
            self.draft_section.setVisible(bool(rows))
        finally:
            self.draft_list.blockSignals(False)

    def confirm_article(self, article_id):
        if not article_id or not self.repository.is_draft(article_id): return False
        if not self.save(True): return False
        try:
            self.repository.confirm_draft(article_id)
        except Exception as error:
            self.fail(error); return False
        self.refresh_list()
        return True

    def select_draft(self, item, previous):
        if item is None: return
        if not self.save(True):
            self.draft_list.blockSignals(True)
            self.draft_list.setCurrentItem(previous)
            self.draft_list.blockSignals(False)
            return
        self.article_list.blockSignals(True); self.article_list.setCurrentRow(-1); self.article_list.blockSignals(False)
        self.load_article(item.data(Qt.ItemDataRole.UserRole))

    def show_draft_menu(self, point):
        item = self.draft_list.itemAt(point)
        if item:
            menu = self.make_article_menu(item.data(Qt.ItemDataRole.UserRole))
            menu.exec(self.draft_list.viewport().mapToGlobal(point)); menu.deleteLater()

    def show_article_menu(self, point):
        item = self.article_list.itemAt(point)
        if item:
            menu = self.make_article_menu(item.data(Qt.ItemDataRole.UserRole))
            menu.exec(self.article_list.viewport().mapToGlobal(point))
            menu.deleteLater()

    def make_article_menu(self, article_id):
        article = self.repository.get(article_id)
        menu = QMenu(self)
        if self.repository.is_draft(article_id):
            menu.addAction('确认加入文章栏', lambda: self.confirm_article(article_id))
        menu.addAction('取消置顶' if article.pinned else '置顶', lambda: self.pin_article(article_id))
        menu.addAction('移到时间线之内' if self.repository.is_outside(article_id) else '移到时间线之外', lambda: self.move_article_space(article_id))
        menu.addAction('删除', lambda: self.trash_article(article_id))
        if self.article_mode.currentData() == 'recent':
            menu.addSeparator()
            menu.addAction('移出最近打开', lambda: self.remove_recent(article_id))
        return menu

    def move_article_space(self, article_id):
        if not self.save(True): return
        try:
            with self.repository.db:
                if self.repository.is_outside(article_id):
                    self.repository.db.execute('DELETE FROM outside_articles WHERE article_id=?', (article_id,))
                else:
                    self.repository.db.execute('INSERT INTO outside_articles VALUES (?)', (article_id,))
            if article_id == self.current_id: self.load_article(None)
            self.refresh_list()
        except Exception as error:
            self.fail(error)

    def pin_article(self, article_id):
        if not self.save(True):
            return
        try:
            article = self.repository.get(article_id)
            self.repository.set_pinned(article_id, not article.pinned)
            self.update_pin()
            self.refresh_list()
        except Exception as error:
            self.fail(error)

    def remove_recent(self, article_id):
        if not self.save(True):
            return
        self.recent_ids = [key for key in self.recent_ids if key != article_id]
        self.ui_settings.setValue('recent_articles', self.recent_ids)
        self.ui_settings.sync()
        self.refresh_list()
        self.statusBar().showMessage('已移出最近打开，文章仍保留在日期列表中。', 5000)

    def trash_article(self, article_id):
        if not self.save(True):
            return
        if QMessageBox.question(self, '移入回收站', '文章和附件会保留，可在回收站恢复。继续？') != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repository.set_deleted(article_id)
            if self.current_id == article_id:
                self.load_article(None)
            self.refresh_list()
        except Exception as error:
            self.fail(error)

    def toggle_pin(self):
        if not self.current_id or not self.save(True):
            self.update_pin()
            return
        try:
            article = self.repository.get(self.current_id)
            self.repository.set_pinned(article.id, not article.pinned)
            self.update_pin()
            self.refresh_list()
        except Exception as error:
            self.update_pin()
            self.fail(error)

    def update_pin(self):
        article = self.repository.get(self.current_id) if self.current_id else None
        pinned = bool(article and article.pinned)
        self.pin_button.setChecked(pinned)
        self.pin_button.setIcon(pin_icon(pinned, bool(self.property('darkTheme')), self.devicePixelRatioF(), self.property('colorTheme')))
        self.pin_button.setToolTip('取消置顶' if pinned else '置顶')
        self.pin_button.setEnabled(bool(article and not self.trash))
        self.article_list.sorting_allowed = not self.trash and self.article_mode.currentData() != 'recent' and self.sort_key == 'manual'

    def reorder_articles(self, article_ids):
        if self.save(True):
            try:
                self.repository.reorder(article_ids)
            except Exception as error:
                self.fail(error)
        self.refresh_list()

    def refresh_list(self):
        self.list_refresh_timer.stop()
        self.article_list.blockSignals(True)
        self.article_list.clear()
        rows = self.repository.list(self.search.text(), self.category, self.trash, tag=self.tag, sort=self.sort_key, all_spaces=True, summaries=True)
        from northdiary.ui.label_filter_dialog import filter_articles
        rows = filter_articles(self.repository, rows, self.selected_categories, self.selected_tags)
        recent = self.article_mode.currentData() == 'recent'
        if recent:
            positions = {key: i for i, key in enumerate(self.recent_ids)}
            rows = [article for article in rows if article.id in positions]
            pinned = [article for article in rows if article.pinned]
            normal = sorted((article for article in rows if not article.pinned), key=lambda article: positions[article.id])
            rows = pinned + normal
        elif self.article_mode.currentData() == 'date' and self.browse_date:
            rows = [article for article in rows if not article.outside and matches_day(article.diary_date, self.browse_date)]
        theme = self.property('colorTheme')
        dark_rail = bool(self.property('darkTheme')) or theme in ('moss', 'showa')
        for article in rows:
            item = QListWidgetItem(self.item_text(article))
            item.setToolTip(item.text())
            item.setData(Qt.ItemDataRole.UserRole, article.id)
            item.setData(Qt.ItemDataRole.UserRole + 1, article.pinned)
            if article.pinned:
                item.setIcon(pin_icon(True, dark_rail, self.devicePixelRatioF(), theme))
            self.article_list.addItem(item)
            if article.id == self.current_id:
                self.article_list.setCurrentItem(item)
        self.article_list.blockSignals(False)
        date_label = self.browse_date if self.article_mode.currentData() == 'date' else '全部文章'
        self.list_count.setText(f'{"最近" if recent else date_label}\n{len(rows)} 篇文章')
        self.sort_combo.setEnabled(not recent)
        self.update_date_sort_button()
        self.article_list.sorting_allowed = not recent and self.sort_key == 'manual'
        self.article_list.setToolTip('可把下方待确认文章拖到这里；手动排序时可上下调整文章')
        self.refresh_drafts()
        self.date_scope_button.setText('全部日期' if self.article_mode.currentData() == 'date' else '当前日期')
        self.date_scope_button.setToolTip('切换到全部日期' if self.article_mode.currentData() == 'date' else '切换到当前文章日期')

    def toggle_date_scope(self):
        if self.article_mode.currentData() == 'date':
            self.clear_day()
        else:
            self.browse_day(self.date.date())

    def choose_label_filter(self, kind):
        if not self.save(True): return
        from northdiary.ui.label_filter_dialog import LabelFilterDialog
        attribute = 'selected_categories' if kind == 'categories' else 'selected_tags'
        dialog = LabelFilterDialog(self, kind, getattr(self, attribute))
        if dialog.exec() == dialog.DialogCode.Accepted:
            setattr(self, attribute, dialog.selection())
            self.refresh_filter_buttons()
            self.refresh_list()
            if self.current_id not in self.article_list.ids() + self.draft_list.ids():
                if self.article_list.count():
                    self.article_list.setCurrentRow(0)
                else:
                    self.load_article(None)
        dialog.deleteLater()

    def refresh_filter_buttons(self):
        for button, title, selected in ((self.category_filter_button, '分类', self.selected_categories), (self.tag_filter_button, '标签', self.selected_tags)):
            button.setText(title if selected is None else f'{title} · {len(selected)}')

    def toggle_space(self):
        self.set_space(not self.outside)

    def set_space(self, outside):
        if not self.save(True): return False
        self.timeline_preview_timer.stop()
        self.pending_timeline_date = None
        self.outside = bool(outside)
        self.repository.outside = self.outside
        self.browse_date = None
        self.trash = False
        self.article_mode.blockSignals(True)
        self.article_mode.setCurrentIndex(0)
        self.article_mode.blockSignals(False)
        self.ui_settings.setValue('outside_timeline', self.outside)
        self.ui_settings.sync()
        self.load_article(None)
        self.apply_space_ui()
        self.refresh_list()
        for index in range(self.article_list.count()):
            key = self.article_list.item(index).data(Qt.ItemDataRole.UserRole)
            if self.repository.is_outside(key) == self.outside:
                self.article_list.setCurrentRow(index)
                break
        else:
            for index, key in enumerate(self.draft_list.ids()):
                if self.repository.is_outside(key) == self.outside:
                    self.draft_list.setCurrentRow(index)
                    break
        return True

    def apply_space_ui(self):
        self.space_button.setText('时间线之内' if self.outside else '时间线之外')
        for widget in (self.timeline, self.date, self.date_label, self.date_scope_button, self.timeline_overview_button, self.people_archive_button, self.people_button, self.people_expand, self.random_memory_button):
            widget.setVisible(not self.outside)
        self.article_mode.model().item(1).setEnabled(not self.outside)
        self.people_shortcuts.setVisible(not self.outside and self.people_expand.isChecked())
        if self.outside:
            self.reading_nav.hide()
        self.title.setPlaceholderText('给文章一个标题' if self.outside else '给今天一个标题')

    def open_overview(self):
        if not self.save(True): return
        options=[(self.sort_combo.itemText(i),self.sort_combo.itemData(i)) for i in range(self.sort_combo.count())]
        dialog=OverviewDialog(self.repository,options,self.sort_key,self)
        dialog.deleteRequested.connect(self.trash_article)
        dialog.sortingChanged.connect(lambda key: self.sort_combo.setCurrentIndex(self.sort_combo.findData(key)))
        dialog.exec()
        if dialog.article_id:
            self.search.clear();self.category=None;self.tag=None
            self.clear_day();self.refresh_categories()
            wanted_space = self.repository.is_outside(dialog.article_id)
            if wanted_space != self.outside and not self.set_space(wanted_space): return
            self.selected_categories = None; self.selected_tags = None
            self.refresh_filter_buttons()
            self.load_article(dialog.article_id);self.refresh_list()

    def update_date_sort_button(self):
        direction = self.sort_key if self.sort_key in ('diary_asc', 'diary_desc') else self.ui_settings.value('sidebar_date_direction', 'diary_desc')
        ascending = direction == 'diary_asc'
        current = '过去到现在' if ascending else '现在到过去'
        following = '现在到过去' if ascending else '过去到现在'
        theme = self.property('colorTheme')
        dark_rail = bool(self.property('darkTheme')) or theme in ('moss', 'showa')
        self.date_sort_button.setIcon(date_sort_icon(ascending, dark_rail, self.devicePixelRatioF(), theme))
        self.date_sort_button.setAccessibleName('日期排序：' + current)
        recent = self.article_mode.currentData() == 'recent'
        self.date_sort_button.setEnabled(not recent)
        self.date_sort_button.setToolTip('最近打开模式按打开顺序显示' if recent else f'当前：{current}；点击切换为{following}')

    def toggle_date_sort(self):
        direction = self.sort_key if self.sort_key in ('diary_asc', 'diary_desc') else self.ui_settings.value('sidebar_date_direction', 'diary_desc')
        target = 'diary_desc' if direction == 'diary_asc' else 'diary_asc'
        self.sort_combo.setCurrentIndex(self.sort_combo.findData(target))

    def change_sort(self):
        selected = self.sort_combo.currentData()
        if not self.save(True):
            self.sort_combo.blockSignals(True)
            self.sort_combo.setCurrentIndex(self.sort_combo.findData(self.sort_key))
            self.sort_combo.blockSignals(False)
            return
        self.sort_key = selected
        self.ui_settings.setValue('article_sort', selected)
        if selected in ('diary_asc', 'diary_desc'):
            self.ui_settings.setValue('sidebar_date_direction', selected)
        self.ui_settings.sync()
        self.refresh_list()

    def change_article_mode(self):
        if not self.save(True):
            self.article_mode.blockSignals(True)
            self.article_mode.setCurrentIndex(self.article_mode.findData(self.list_mode))
            self.article_mode.blockSignals(False)
            return
        self.list_mode = self.article_mode.currentData()
        if self.list_mode == 'date' and not self.browse_date:
            self.browse_date = self.date.date().toString('yyyy-MM-dd')
        self.refresh_list()

    def preview_timeline_day(self, date):
        self.pending_timeline_date = QDate(date)
        # Throttle rather than debounce: a long drag still previews periodically.
        if not self.timeline_preview_timer.isActive():
            self.timeline_preview_timer.start()

    def apply_timeline_preview(self):
        date = self.pending_timeline_date
        self.pending_timeline_date = None
        if date is not None:
            self.browse_day(date)

    def commit_timeline_day(self, date):
        self.timeline_preview_timer.stop()
        self.pending_timeline_date = None
        self.browse_day(date)

    def browse_day(self, date):
        if not self.save(True):
            self.timeline.setDate(QDate.fromString(self.browse_date, 'yyyy-MM-dd') if self.browse_date else self.date.date())
            return
        self.browse_date = date.toString('yyyy-MM-dd')
        if not self.timeline.pressed and self.timeline.selected != date:
            self.timeline.setDate(date)
        repaint = self.updatesEnabled()
        self.setUpdatesEnabled(False)
        try:
            self.article_mode.blockSignals(True)
            self.article_mode.setCurrentIndex(self.article_mode.findData('date'))
            self.list_mode = 'date'
            self.article_mode.blockSignals(False)
            # Choose the destination before changing the editor: no blank frame.
            self.refresh_list()
            item = self.article_list.item(0)
            target = item.data(Qt.ItemDataRole.UserRole) if item else None
            if target != self.current_id:
                self.load_article(target)
            elif target is None:
                # Consecutive empty dates need only date/background updates.
                previous_loading = self.loading
                self.loading = True
                try:
                    self.date.setDate(date)
                    self.update_date_background()
                finally:
                    self.loading = previous_loading
            self.article_list.blockSignals(True)
            try:
                self.article_list.setCurrentRow(0 if item else -1)
            finally:
                self.article_list.blockSignals(False)
            if item is None:
                self.statusBar().showMessage(self.browse_date + ' 没有文章，可新建记录。', 5000)
        finally:
            self.setUpdatesEnabled(repaint)

    def clear_day(self):
        if self.save(True):
            self.browse_date = None
            self.article_mode.blockSignals(True)
            self.article_mode.setCurrentIndex(0)
            self.list_mode = 'all'
            self.article_mode.blockSignals(False)
            self.refresh_list()

    def refresh_categories(self):
        categories = self.repository.categories()
        tags = self.repository.tags()
        self.categories.set_catalog(categories)
        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem('所有分类', None)
        for name in categories:
            self.category_filter.addItem(name, name)
        index = self.category_filter.findData(self.category)
        self.category_filter.setCurrentIndex(max(0, index))
        self.category_filter.blockSignals(False)
        self.tag_filter.blockSignals(True)
        self.tag_filter.clear()
        self.tag_filter.addItem('所有标签', None)
        for name in tags:
            self.tag_filter.addItem(name, name)
        self.tag_filter.setCurrentIndex(max(0, self.tag_filter.findData(self.tag)))
        self.tag_filter.blockSignals(False)
        self.tags.set_catalog(tags)

    def change_tag(self):
        selected = self.tag_filter.currentData()
        if not self.save(True):
            self.refresh_categories()
            return
        self.tag = selected
        self.refresh_categories()
        self.refresh_list()

    def filter_search(self):
        if self.save(True):
            self.refresh_list()

    def change_category(self):
        selected = self.category_filter.currentData()
        if not self.save(True):
            self.refresh_categories()
            return
        self.category = selected
        self.refresh_categories()
        self.refresh_list()

    def open_trash(self):
        if not self.save(True):
            return
        TrashDialog(self.repository, self).exec()
        self.refresh_categories()
        self.refresh_list()

    def select_article(self, item, previous):
        if item is None:
            return
        if not self.save(True):
            self.article_list.blockSignals(True)
            self.article_list.setCurrentItem(previous)
            self.article_list.blockSignals(False)
            return
        self.draft_list.blockSignals(True); self.draft_list.setCurrentRow(-1); self.draft_list.blockSignals(False)
        self.load_article(item.data(Qt.ItemDataRole.UserRole))

    def load_article(self, article_id):
        reading = self.preview.isChecked() and not self.trash
        self.loading = True
        self.current_id = article_id
        self.update_pin()
        self.dirty = False
        article = self.repository.get(article_id) if article_id else None
        self.last_saved_at = article.updated_at[:19].replace('T', ' ') if article else ''
        self.show_save_status()
        if article:
            self.outside = self.repository.is_outside(article.id)
            self.repository.outside = self.outside
            self.ui_settings.setValue('outside_timeline', self.outside)
            if self.outside:
                self.timeline_preview_timer.stop()
                self.pending_timeline_date = None
                self.browse_date = None
                if self.article_mode.currentData() == 'date':
                    self.article_mode.blockSignals(True)
                    self.article_mode.setCurrentIndex(0)
                    self.article_mode.blockSignals(False)
        if article and not article.deleted_at:
            self.recent_ids = [article.id] + [key for key in self.recent_ids if key != article.id]
            self.recent_ids = self.recent_ids[:200]
            self.ui_settings.setValue('recent_articles', self.recent_ids)
            self.ui_settings.sync()
            if self.article_mode.currentData() == 'recent':
                self.list_refresh_timer.start(0)
        self.title.setText(article.title if article else '')
        shown_date = article.diary_date if article else self.browse_date or QDate.currentDate().toString('yyyy-MM-dd')
        self.date.setText(shown_date)
        self.update_date_background()
        if article and not self.browse_date:
            self.timeline.setDate(self.date.date())
        self.editor.load_body(article.body_html if article else '', self.default_body_font)
        self.format_toolbar.sync_format(self.editor.currentCharFormat())
        self.categories.set_names(self.repository.labels(article_id, 'categories') if article else [])
        self.tags.set_values(self.repository.labels(article_id, 'tags') if article else [],
                             self.repository.temporary_tags(article_id) if article else [])
        self.person_ids = PeopleRepository(self.database).person_ids_for_article(article_id) if article else []
        self.refresh_people()
        self.saved_organization = self.organization_selection()
        self.saved_title_date = (article.title, article.diary_date) if article else (None, None)
        self.word_count.setText(f'{len(self.editor.toPlainText())} 字符')
        self.preview.setChecked(self.trash or reading)
        self.toggle_preview()
        self.delete_button.setText('恢复文章' if self.trash else '移入回收站')
        self.delete_button.setEnabled(article is not None)
        self.update_properties(article)
        self.loading = False

    def photo_attachments(self, rows=None):
        import re
        if not self.current_id:
            return []
        avatar_paths = self.editor.person_avatar_paths()
        generated_avatar = r'人物头像-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.png'
        if rows is None:
            rows = self.attachments.list(self.current_id)
        return [row for row in rows
                if row['mime_type'].startswith('image/')
                and row['relative_path'] not in avatar_paths
                and not re.fullmatch(generated_avatar, row['name'], re.IGNORECASE)]

    def update_timestamps(self, article):
        self.timestamps.setText('创建  ' + article.created_at[:19].replace('T', ' ') +
                                '\n修改  ' + article.updated_at[:19].replace('T', ' '))

    def update_properties(self, article=None):
        selected = self.selected_image_id() if hasattr(self, 'image_list') else None
        self.image_list.clear()
        self.attachment_list.clear()
        self.attachment_list.hide()
        if not self.current_id:
            self.timestamps.setText('尚未选择文章')
            self.update_image_actions()
            return
        self.update_timestamps(article or self.repository.get(self.current_id))
        rows = self.attachments.list(self.current_id)
        photo_ids = {row['id'] for row in self.photo_attachments(rows)}
        for attachment in rows:
            if attachment['mime_type'].startswith('image/'):
                if attachment['id'] not in photo_ids:
                    continue
                item = QListWidgetItem(attachment['caption'] or attachment['name'])
                item.setData(Qt.ItemDataRole.UserRole, attachment['id'])
                item.setToolTip(attachment['name'])
                try:
                    item.setIcon(QIcon(read_image(self.database.root / attachment['relative_path'], 160)))
                except ValueError:
                    item.setText('图片缺失 · ' + item.text())
                self.image_list.addItem(item)
                if attachment['id'] == selected:
                    self.image_list.setCurrentItem(item)
            else:
                self.attachment_list.addItem(attachment['name'])
        if self.attachment_list.count():
            row_height = max(28, self.attachment_list.sizeHintForRow(0))
            self.attachment_list.setFixedHeight(min(150, row_height * self.attachment_list.count() + 8))
            self.attachment_list.show()
        self.update_image_actions()

    def toggle_preview(self):
        if not self.loading and self.preview.isChecked() and not self.save(True):
            self.preview.setChecked(False)
        editable = bool(self.current_id) and not self.trash and not self.preview.isChecked()
        self.editor.setReadOnly(not editable)
        self.format_toolbar.set_editable(editable)
        self.format_toolbar.setVisible(not self.preview.isChecked())
        self.format_divider.setVisible(not self.preview.isChecked())
        self.editor.set_end_marker_visible(bool(self.current_id) and self.preview.isChecked() and not self.trash)
        for widget in (self.title, self.date, self.categories, self.tags, self.bold,
                       self.italic, self.center_button, self.indent_button, self.image_button, self.attachment_button, self.people_button,
                       self.caption_button, self.remove_link_button, self.place_link_button):
            widget.setEnabled(editable)
        self.date.setEnabled(not self.trash and not self.preview.isChecked())
        self.preview.setEnabled(bool(self.current_id) and not self.trash)
        self.preview.setText('返回编辑' if self.preview.isChecked() else '阅读模式')
        self.set_reading_layout(self.preview.isChecked() and not self.trash)
        self.apply_space_ui()
        self.shortcut_body.setEnabled(editable)
        self.update_image_actions()

    def set_reading_layout(self, reading):
        target = self.center_layout if reading else self.photo_layout
        if self.image_list.parentWidget() != target.parentWidget():
            self.image_list.hover_card.hide()
            if reading:
                target.addWidget(self.image_list)
            else:
                target.insertWidget(target.indexOf(self.image_hint)+1, self.image_list, 1)
        self.image_list.set_horizontal(reading)
        self.image_list.setMinimumHeight(170 if reading else 260)
        self.image_list.setMaximumHeight(170 if reading else 320)
        self.photo_panel.setVisible(not reading)
        self.reading_nav.setVisible(reading)
        self.sync_lyrics_layout()
        if reading:
            if not self.loading:
                self.reading_date.blockSignals(True)
                self.reading_date.setDate(self.date.date())
                self.reading_date.blockSignals(False)
            self.refresh_reading_nav()

    def reading_rows(self):
        from northdiary.ui.label_filter_dialog import filter_articles
        rows = filter_articles(self.repository, self.repository.list(self.search.text(), self.category, tag=self.tag), self.selected_categories, self.selected_tags)
        return sorted(rows,
                      key=lambda article: (article.diary_date.replace('未知', '00'), article.created_at, article.id))

    def refresh_reading_nav(self):
        rows = self.reading_rows()
        keys = [a.id for a in rows]
        index = keys.index(self.current_id) if self.current_id in keys else -1
        self.previous_article.setEnabled(index > 0)
        self.next_article.setEnabled(0 <= index < len(keys)-1)
        day = self.reading_date.date().toString('yyyy-MM-dd')
        matches = [a for a in rows if matches_day(a.diary_date, day)]
        self.reading_articles.clear()
        for article in matches:
            item = QListWidgetItem(self.item_text(article))
            item.setData(Qt.ItemDataRole.UserRole, article.id)
            self.reading_articles.addItem(item)
            if article.id == self.current_id: self.reading_articles.setCurrentItem(item)
        self.reading_count.setText(f'{day} · {len(matches)} 篇')

    def shift_reading_date(self, offset, months=False):
        date = self.reading_date.date()
        self.reading_date.setDate(date.addMonths(offset) if months else date.addDays(offset))

    def reading_day_changed(self, *_):
        if self.loading: return
        self.refresh_reading_nav()
        if self.reading_articles.count():
            self.open_reading_article(self.reading_articles.item(0).data(Qt.ItemDataRole.UserRole), False)

    def open_reading_article(self, key, sync_date=True):
        if not self.save(True): return
        self.load_article(key)
        if sync_date:
            self.reading_date.blockSignals(True)
            self.reading_date.setDate(self.date.date())
            self.reading_date.blockSignals(False)
        self.refresh_reading_nav()
        self.refresh_list()

    def step_reading_article(self, offset):
        keys = [a.id for a in self.reading_rows()]
        if self.current_id in keys:
            index = keys.index(self.current_id) + offset
            if 0 <= index < len(keys): self.open_reading_article(keys[index])

    def new_article(self):
        inherited_category = self.categories.text()
        if not inherited_category and not self.current_id:
            if self.category:
                inherited_category = self.category
            elif self.selected_categories and len(self.selected_categories) == 1:
                inherited_category = next(iter(self.selected_categories))
        chosen_date = self.date.text() if not self.current_id else None
        if not self.save(True):
            return
        try:
            article = self.repository.create(draft=True, categories=inherited_category.replace("，", ",").split(","))
        except Exception as error:
            self.fail(error)
            return
        self.trash = False
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.refresh_categories()
        self.load_article(article.id)
        if chosen_date:
            self.date.setText(chosen_date)
        elif self.browse_date:
            self.date.setDate(QDate.fromString(self.browse_date, 'yyyy-MM-dd'))
        self.refresh_list()
        self.title.setFocus()
        self.title.selectAll()

    def editor_indent(self):
        if not self.current_id or self.editor.isReadOnly():
            return
        self.editor.indent_paragraphs()
        self.sync_indent_button()
        self.editor.setFocus()

    def sync_indent_button(self):
        self.indent_button.setChecked(self.editor.paragraphs_indented())

    def insert_image(self):
        if not self.current_id or self.editor.isReadOnly():
            return
        path, _ = QFileDialog.getOpenFileName(self, '插入图片', '', '图片 (*.png *.jpg *.jpeg *.webp *.bmp)')
        if not path:
            return
        self.import_attachment(path, insert_link=True)

    def add_attachment(self):
        if not self.current_id or self.editor.isReadOnly():
            return
        path, _ = QFileDialog.getOpenFileName(self, '添加附件')
        if path:
            self.import_attachment(path, insert_link=False)

    def import_attachment(self, path, *, insert_link):
        source = Path(path)
        try:
            if QImageReader(str(source)).canRead():
                compress = choose_image_compression(self)
                if compress is None:
                    return
                relative = self.attachments.add_image(self.current_id, source, compress=compress)
                if insert_link:
                    self.editor.insert_image_link(Path(relative).stem, source.stem)
            elif insert_link:
                raise ValueError('无法读取这张图片')
            else:
                self.attachments.add(self.current_id, source)
            self.update_properties()
        except Exception as error:
            self.fail(error)

    def selected_image_id(self):
        item = self.image_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def open_image(self, attachment_id):
        if not self.current_id:
            return
        rows = self.attachments.list(self.current_id)
        images = self.photo_attachments(rows)
        if not any(row['id'] == attachment_id for row in images):
            # An inline avatar can still be opened explicitly, outside the photo gallery.
            images = [row for row in rows
                      if row['id'] == attachment_id and row['mime_type'].startswith('image/')]
        index = next((i for i, row in enumerate(images) if row['id'] == attachment_id), None)
        if index is None:
            self.fail('图片入口对应的附件不存在。')
            return
        for i in range(self.image_list.count()):
            item = self.image_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == attachment_id:
                self.image_list.setCurrentItem(item)
        ImageViewer(images, index, self.database.root, self).exec()

    def locate_selected_image(self):
        key = self.selected_image_id()
        if key and not self.editor.locate_image(key):
            self.statusBar().showMessage('这张图片尚未放置正文入口，或入口已移除。', 5000)

    def place_selected_link(self):
        key = self.selected_image_id()
        row = next((row for row in self.attachments.list(self.current_id) if row['id'] == key), None)
        if row:
            self.editor.insert_image_link(key, row['caption'] or Path(row['name']).stem)

    def remove_selected_link(self):
        key = self.selected_image_id()
        if key:
            self.editor.remove_image_links(key)

    def edit_image_caption(self):
        key = self.selected_image_id()
        row = next((row for row in self.attachments.list(self.current_id) if row['id'] == key), None)
        if row is None:
            return
        text, accepted = QInputDialog.getText(self, '图片说明', '说明（显示在图片栏和大图下方）', text=row['caption'])
        if accepted:
            try:
                with self.database.connection:
                    self.database.connection.execute('UPDATE attachments SET caption=? WHERE id=? AND article_id=?',
                                                     (text.strip(), key, self.current_id))
                self.update_properties()
            except Exception as error:
                self.fail(error)

    def delete_or_restore(self):
        if self.current_id:
            self.trash_article(self.current_id)

    def backup(self):
        if not self.save(True):
            return
        path, _ = QFileDialog.getSaveFileName(self, '导出备份（请选择新文件名）', 'NorthDiary.ndiary', 'NorthDiary 备份 (*.ndiary)')
        if path:
            try:
                self.backups.create(Path(path))
                QMessageBox.information(self, '备份已导出', '文章数据库与附件已打包。当前版本尚未提供恢复界面。')
            except Exception as error:
                self.fail(error)

    def export_epub(self):
        if not self.save(True):
            return
        dialog = ExportDialog(self.repository.list(), self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        path, _ = QFileDialog.getSaveFileName(self, '导出 EPUB', 'NorthDiary.epub', 'EPUB 电子书 (*.epub)')
        if not path:
            return
        try:
            EpubExporter(self.repository, self.attachments).export(dialog.selection(), Path(path))
            QMessageBox.information(self, 'EPUB 已导出', '已按所选顺序生成章节、目录和正文图片。')
        except Exception as error:
            self.fail(error)

    def import_epub(self):
        if not self.save(True):
            return
        path, _ = QFileDialog.getOpenFileName(self, '导入 NorthDiary EPUB', '', 'NorthDiary EPUB (*.epub)')
        if not path:
            return
        try:
            importer = EpubImporter(self.repository, self.attachments)
            preview = importer.prepare(Path(path))
            if preview.new_count + preview.conflict_count:
                message = (f'新增 {preview.new_count} 篇，冲突副本 {preview.conflict_count} 篇，'
                           f'跳过已存在内容 {preview.skipped_count} 篇。\n'
                           '现有文章不会被覆盖；正文图片会复制到本机。继续导入？')
                if QMessageBox.question(self, '确认导入', message,
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    return
            result = importer.apply(preview)
            self.refresh_categories()
            self.refresh_people()
            self.refresh_list()
            if result.article_ids and not self.current_id:
                visible_ids = {article.id for article in self.repository.list()}
                first_visible = next((key for key in result.article_ids if key in visible_ids), None)
                if first_visible:
                    self.load_article(first_visible)
                self.refresh_list()
            QMessageBox.information(self, '导入完成',
                                    f'已导入 {result.imported} 篇（含冲突副本 {result.conflicts} 篇），'
                                    f'跳过 {result.skipped} 篇。可在“文章总览”中查看。')
        except Exception as error:
            self.fail(error)

    def open_github(self):
        if not self.save(True):
            return
        from northdiary.ui.github_dialog import GitHubDialog
        GitHubDialog(self).exec()

    def refresh_people(self):
        expanded = self.people_expand.isChecked() and not self.outside
        people = PeopleRepository(self.database).reference_choices(include_avatars=expanded)
        keys = {p['id'] for p in people}
        self.person_ids = [key for key in self.person_ids if key in keys]
        self.people_button.setText(f'人物标签 · {len(self.person_ids)}')
        self.people_button.setToolTip('、'.join(p['name'] + '（' + p['code'] + '）' for p in people if p['id'] in self.person_ids) or '选择文章关联的人物')
        if not expanded:
            return
        while self.shortcut_grid.count():
            item = self.shortcut_grid.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        for i, person in enumerate(people):
            button = QPushButton(person['name'] + '\n' + person['code'])
            button.setToolTip(person['name'] + '\n按上方“人物引用方式”插入代号或小圆形头像')
            if person.get('avatar'):
                from northdiary.services.person_media import circular_avatar
                from PySide6.QtGui import QPixmap
                button.setIcon(QIcon(QPixmap.fromImage(circular_avatar(person['avatar']))))
                button.setIconSize(QSize(24, 24))
            button.setMaximumWidth(155)
            button.setMinimumWidth(78)
            button.clicked.connect(lambda checked=False, key=person['id']: self.insert_person_reference(key))
            self.shortcut_grid.addWidget(button, i//2, i%2)
        if not people:
            self.shortcut_grid.addWidget(label('暂无人物，请先在左侧人物档案中新建。'), 0, 0, 1, 2)
        content_height = self.shortcut_body.sizeHint().height() + 2*self.people_shortcuts.frameWidth()
        self.people_shortcuts.setFixedHeight(min(230, max(96, content_height)))

    def toggle_people_shortcuts(self, expanded):
        self.people_expand.setArrowType(Qt.ArrowType.UpArrow if expanded else Qt.ArrowType.DownArrow)
        self.people_expand.setAccessibleName('收起人物引用' if expanded else '展开人物引用')
        self.people_expand.setToolTip('收起人物引用' if expanded else '展开人物引用：插入代号或头像')
        if expanded:
            self.refresh_people()
        self.people_shortcuts.setVisible(expanded and not self.outside)

    def insert_person_code(self, code):
        if not self.current_id or self.editor.isReadOnly(): return
        self.editor.insertPlainText(code)
        self.editor.setFocus()

    def insert_person_reference(self, key):
        if not self.current_id or self.editor.isReadOnly(): return
        person = PeopleRepository(self.database).get(key)
        if self.person_reference_mode.currentIndex() == 0:
            self.insert_person_code(person['code']); return
        if not person.get('avatar'):
            QMessageBox.information(self, '请先设置头像', '请在人物档案中编辑此人物，选择一张头像图片。')
            return
        from tempfile import TemporaryDirectory
        from northdiary.services.person_media import circular_avatar
        try:
            with TemporaryDirectory() as temporary:
                source = Path(temporary) / ('人物头像-' + person['id'] + '.png')
                if not circular_avatar(person['avatar']).save(str(source), 'PNG'):
                    raise OSError('无法生成头像图片')
                relative = self.attachments.add(self.current_id, source)
            self.editor.insert_person_avatar(relative, person['name'])
            self.update_properties(); self.editor.setFocus()
        except Exception as error:
            self.fail(error)

    def open_people(self):
        if not self.save(True): return
        from northdiary.ui.people_dialog import PeopleDialog
        dialog = PeopleDialog(self.database, self, attachments=self.attachments)
        dialog.exec()
        dialog.deleteLater()
        self.refresh_people()

    def pick_people(self):
        if not self.current_id or self.editor.isReadOnly() or not self.save(True): return
        from northdiary.ui.people_dialog import PeopleDialog
        dialog = PeopleDialog(self.database, self, selected=self.person_ids, attachments=self.attachments)
        if dialog.exec() == dialog.DialogCode.Accepted:
            self.person_ids = list(dialog.selected)
            self.mark_dirty()
            self.refresh_people()
            self.save(True)
        else:
            self.refresh_people()
        dialog.deleteLater()

    def remember_header_state(self, collapsed):
        self.ui_settings.setValue('header_collapsed', collapsed)
        self.ui_settings.sync()

    def open_timeline_overview(self):
        if not self.save(True):
            return
        from northdiary.ui.timeline_overview import TimelineOverview
        dialog = TimelineOverview(self.repository, self.attachments, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()

    def open_about(self):
        dialog = AboutDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()

    def open_random_memory(self):
        if not self.save(True):
            return
        from northdiary.ui.memory_dialog import MemoryDialog
        dialog = MemoryDialog(self.repository, self.attachments, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()

    def closeEvent(self, event):
        if not self.lyrics_board.shutdown():
            event.ignore()
            QTimer.singleShot(150, self.close)
            return
        if self.save(True):
            if not self.ai_studio.runtime.shutdown():
                event.ignore()
                return
            self.timeline_preview_timer.stop()
            self.pending_timeline_date = None
            self.autumn_scene.shutdown()
            event.accept()
        else:
            event.ignore()



