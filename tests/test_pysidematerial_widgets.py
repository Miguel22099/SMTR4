"""Tests for ``SMTR4.PySideMaterial`` widgets and mixins."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QSizePolicy,
    QWidget,
)

from SMTR4.core.events import Event
from SMTR4.core.filters import Filter, TextFilter
from SMTR4.core.state import StateVar
from SMTR4.definitions import IllegalExpression
from SMTR4.PySideMaterial.core import Font, Stretch
from SMTR4.PySideMaterial.widgets import (
    BottomBar,
    BottomBarButton,
    Button,
    CheckBox,
    CheckBoxGroup,
    ClickableContainer,
    Column,
    Container,
    Dialog,
    Dropdown,
    Image,
    ImageState,
    InteractiveImage,
    Label,
    LineEdit,
    ListWidget,
    MainWindow,
    Menu,
    MenuBar,
    MWidget,
    PlainTextEdit,
    RadioGroup,
    Row,
    ScreenManager,
    ScrollArea,
    Survey,
    Table,
    TemporalScreen,
    TextEdit,
    Tree,
)


class TestWidgetPropsMixin:
    def test_fluent_configuration_returns_self(self, qapp):
        widget = MWidget()

        assert widget.withFixedSize(120, 40) is widget
        assert widget.minimumWidth() == widget.maximumWidth() == 120
        assert widget.minimumHeight() == widget.maximumHeight() == 40

        widget.withMinimumSize(30, None)
        widget.withMaximumSize(500, None)
        assert widget.minimumWidth() == 30
        assert widget.maximumWidth() == 500

        widget.withSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        assert widget.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
        assert widget.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Fixed

        font = Font("Arial", 12)
        widget.withFont(font)
        assert widget.font().family() == "Arial"

        widget.withStyleSheet("color: red;")
        assert widget.styleSheet() == "color: red;"

        assert widget.withStretch(2) is widget
        assert widget._stretch == 2

        alignment = Qt.AlignmentFlag.AlignRight
        assert widget.withAlignment(alignment) is widget
        assert widget._alignment == alignment

        layout = Column()
        assert widget.withLayout(layout) is widget
        assert widget.layout() is layout

    def test_with_widget_name_renames_stylesheet_selector(self, qapp):
        widget = MWidget()
        widget.setStyleSheet("#oldName { color: red; }")

        widget.withWidgetName("oldName")
        assert widget.objectName() == "oldName"
        assert "#oldName {" in widget.styleSheet()

        widget.withWidgetName("newName")
        assert widget.objectName() == "newName"
        assert "#newName {" in widget.styleSheet()
        assert "#oldName" not in widget.styleSheet()

    def test_with_widget_name_does_nothing_when_no_old_name(self, qapp):
        widget = MWidget()
        widget.setStyleSheet("color: red;")

        widget.withWidgetName("name")

        assert widget.objectName() == "name"
        assert widget.styleSheet() == "color: red;"

    def test_bordered_scopes_rule_and_replaces_previous_border(self, qapp):
        widget = MWidget()

        assert widget.bordered(color="#fff", width=2, radius=4, style="dashed") is widget
        assert widget.objectName().startswith("_bordered_")
        selector = f"#{widget.objectName()}"
        assert (
            f"{selector} {{ border: 2px dashed #fff; border-radius: 4px; }}"
            in widget.styleSheet()
        )

        widget.bordered(color="#000", width=1, radius=0)
        assert widget.styleSheet().count("border:") == 1
        assert f"{selector} {{ border: 1px solid #000; border-radius: 0px; }}" in (
            widget.styleSheet()
        )

    def test_enabled_by_state_var(self, qapp):
        widget = MWidget()
        state = StateVar(False)

        assert widget.enabledBy(state) is widget
        assert widget.isEnabled() is False

        state.set_value(True)
        assert widget.isEnabled() is True

    def test_enabled_by_event_defaults_to_disabled(self, qapp):
        widget = MWidget()
        event = Event[[bool]]()

        widget.enabledBy(event)
        assert widget.isEnabled() is False

        event.emit(True)
        assert widget.isEnabled() is True

    def test_hidden_by_state_var_and_event(self, qapp):
        widget = MWidget()
        state = StateVar(False)

        widget.hiddenBy(state)
        assert widget.isHidden() is False

        state.set_value(True)
        assert widget.isHidden() is True

        other = MWidget()
        event = Event[[bool]]()
        other.hiddenBy(event)
        assert other.isHidden() is True

        event.emit(False)
        assert other.isHidden() is False

    def test_hidden_until_event(self, qapp):
        widget = MWidget()
        event = Event[[]]()

        widget.hiddenUntil(event)
        assert widget.isHidden() is True

        event.emit()
        assert widget.isHidden() is False

    def test_enabled_by_all_conditions(self, qapp):
        widget = MWidget()
        first = StateVar(True)
        second = StateVar(False)

        widget.enabledByAll(first, second)
        assert widget.isEnabled() is False

        second.set_value(True)
        assert widget.isEnabled() is True

        first.set_value(False)
        assert widget.isEnabled() is False

    def test_enabled_by_all_without_conditions(self, qapp):
        disabled = MWidget().enabledByAll()
        enabled = MWidget().enabledByAll(disabled=False)

        assert disabled.isEnabled() is False
        assert enabled.isEnabled() is True

    def test_execute_in_runs_once(self, qapp):
        widget = MWidget()
        calls = []

        assert widget.executeIn(lambda: calls.append(True), 1) is widget
        QTest.qWait(50)

        assert calls == [True]

    def test_execute_interval_and_named_timer(self, qapp):
        widget = MWidget()
        calls = []

        assert widget.executeInterval(lambda: calls.append(True), 5, "timer") is widget

        assert hasattr(widget, "timer")
        QTest.qWait(40)
        widget.timer.stop()

        assert len(calls) >= 1

    def test_with_properties_creates_named_subclass(self, qapp):
        Custom = MWidget.withProperties("MyWidget", lambda widget: widget.setToolTip("tip"))
        instance = Custom()

        assert Custom.__name__ == "MyWidget"
        assert isinstance(instance, MWidget)
        assert instance.objectName() == "MyWidget"
        assert instance.toolTip() == "tip"


class TestButtonsAndTextMixins:
    def test_button_callbacks(self, qapp):
        button = Button("Go")
        clicked = []
        pressed = []
        released = []
        toggled = []

        assert button.onClick(lambda: clicked.append(True)) is button
        button.onPress(lambda: pressed.append(True))
        button.onRelease(lambda: released.append(True))
        button.setCheckable(True)
        button.onToggle(toggled.append)

        button.click()
        button.setChecked(True)

        assert clicked == [True]
        assert pressed == [True]
        assert released == [True]
        assert toggled == [True]

    def test_label_text_by_event(self, qapp):
        label = Label("initial")
        event = Event[[str]]()

        assert label.textBy(event) is label
        event.emit("updated")

        assert label.text() == "updated"

    def test_set_text_mixin_clear_and_clean(self, qapp):
        label = Label("something")

        label.clear()
        assert label.text() == ""

        label.setText("again")
        label.clean()
        assert label.text() == ""

    def test_line_edit_with_max_length_and_filter(self, qapp):
        line = LineEdit()

        assert line.withMaxLength(3) is line
        assert line.maxLength() == 3

        line.insert("abcdef")
        assert line.text() == "abc"

        filtered = LineEdit().withFilter(Filter.NumberFilter)
        filtered.setText("a1b2c3")
        assert filtered.text() == "123"

        letters = LineEdit().withFilter(TextFilter().Allowed("abc"))
        letters.setText("axbxc")
        assert letters.text() == "abc"

    def test_line_edit_write_on_state_and_text_edited(self, qapp):
        line = LineEdit()
        state = StateVar("")
        edited = []

        line.writeOn(state)
        line.onTextEdited(edited.append)

        line.setText("hello")
        line.textEdited.emit("manual")

        assert state.value == "hello"
        assert edited == ["manual"]

    def test_rich_text_editors_write_on_state(self, qapp):
        edit = TextEdit()
        state = StateVar("")

        edit.writeOn(state)
        edit.setPlainText("rich")
        assert state.value == "rich"

        plain = PlainTextEdit()
        plain_state = StateVar("")
        plain.writeOn(plain_state)
        plain.setPlainText("plain")
        assert plain_state.value == "plain"

    def test_rich_text_on_text_changed(self, qapp):
        edit = TextEdit()
        calls = []

        edit.onTextChanged(lambda *_: calls.append(True))
        edit.setPlainText("x")

        assert calls

        plain = PlainTextEdit()
        plain_calls = []
        plain.onTextChanged(lambda *_: plain_calls.append(True))
        plain.setPlainText("y")

        assert plain_calls

    def test_checkbox_check_on_and_check_by_and_clear(self, qapp):
        checkbox = CheckBox("Accept")
        event = Event[[bool]]()
        state = StateVar(False)
        toggles = []
        states = []

        reflected = []
        checkbox.checkOn(event)
        event.connect(reflected.append)
        checkbox.checkBy(state)
        checkbox.onCheck(toggles.append)
        checkbox.onCheck(lambda value: states.append(value))
        checkbox.onStateChanged(states.append)

        checkbox.setChecked(True)
        assert reflected == [True]
        assert toggles == [True]

        state.set_value(False)
        assert checkbox.isChecked() is False
        assert reflected == [True, False]

        checkbox.setChecked(True)
        checkbox.clear()
        assert checkbox.isChecked() is False

        checkbox.setChecked(True)
        checkbox.clean()
        assert checkbox.isChecked() is False
        assert 2 in states

    def test_clickable_container_click(self, qapp):
        container = ClickableContainer()
        clicks = []

        assert container.onClick(lambda: clicks.append(True)) is container
        container.clicked.emit()
        assert clicks == [True]

        QTest.mouseClick(container, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert len(clicks) == 2


class TestLayouts:
    def test_row_setup_items_margins_spacing_and_alignment(self, qapp):
        first = Label("a").withStretch(2).withAlignment(Qt.AlignmentFlag.AlignLeft)
        inner = Column()
        row = Row(
            first,
            inner,
            Stretch(3),
            spacing=5,
            margins=(1, 2, 3, 4),
        )

        assert row.count() == 3
        assert row.spacing() == 5
        margins = row.contentsMargins()
        assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
            1,
            2,
            3,
            4,
        )
        assert row.stretch(0) == 2
        assert row.itemAt(0).alignment() == Qt.AlignmentFlag.AlignLeft
        assert row.itemAt(1).layout() is inner
        assert row.itemAt(2).spacerItem() is not None

    def test_column_setup(self, qapp):
        column = Column(Label("a"), Label("b"), spacing=3)

        assert column.count() == 2
        assert column.spacing() == 3

    def test_layout_with_properties(self, qapp):
        seen = []

        Custom = Row.withProperties(lambda layout: seen.append(layout))
        instance = Custom(Label("x"))

        assert isinstance(instance, Row)
        assert Custom.__name__ == "Standardized[Row]"
        assert seen == [instance]
        assert instance.count() == 1

    def test_container_hosts_layout(self, qapp):
        layout = Column(Label("a"))
        container = Container(layout)

        assert container.layout() is layout


class TestListsTablesTrees:
    def test_list_widget(self, qapp):
        calls = []
        widget = ListWidget("a", "b", "c", currentRow=1)

        assert widget.count() == 3
        assert widget.currentRow() == 1
        assert widget.item(1).text() == "b"

        assert widget.bindAction(calls.append) is widget
        assert calls == [widget]

    def test_table_add_select_clear(self, qapp):
        table = Table("Name", "Age")
        selected = []

        assert table.columnCount() == 2
        assert table.horizontalHeaderItem(0).text() == "Name"
        assert table.addRow("Ana", "30", data={"id": 1}) is table
        assert table.rowCount() == 1
        assert table.item(0, 0).text() == "Ana"
        assert table.selectedData is None

        table.onSelect(selected.append)
        table.selectRow(0)

        assert table.selectedData == {"id": 1}
        assert {"id": 1} in selected

        table.clear()
        assert table.rowCount() == 0

    def test_tree_branches_and_selection(self, qapp):
        tree = Tree("Name")
        selected = []
        current = []

        assert tree.addBranch("Parent", data=1) is tree
        tree.addBranch("Child", data=2, parent=tree.topLevelItem(0))
        parent = tree.topLevelItem(0)
        child = parent.child(0)

        assert parent.text(0) == "Parent"
        assert child.text(0) == "Child"
        assert tree.selectedData is None

        tree.onSelect(selected.append)
        tree.onCurrent(current.append)

        assert tree.selectData(2) is tree
        assert tree.selectedData == 2
        assert selected == [2]
        assert current == [2]

        tree.selectData(1)
        assert tree.selectedData == 1
        assert selected == [2, 1]
        assert current == [2, 1]

        tree.selectData(999)
        assert tree.selectedData == 1

        tree.addBranch("NoData")
        no_data = tree.topLevelItem(2)
        tree.setCurrentItem(no_data)
        assert tree.selectedData is None
        assert current[-1] is None
        assert selected == [2, 1]


class TestImages:
    def test_image_displays_pixmap(self, qapp):
        pixmap = QPixmap(10, 20)
        image = Image(pixmap)

        assert image.pixmap().width() == 10
        assert image.pixmap().height() == 20

    def test_image_state_requires_images(self, qapp):
        with pytest.raises(ValueError, match="at least one image"):
            ImageState([])

    def test_image_state_clamps_and_emits_index(self, qapp):
        images = [QPixmap(1, 1), QPixmap(2, 2), QPixmap(3, 3)]
        state = ImageState(images)
        changes = []
        state.indexChanged.connect(changes.append)

        assert state.pixmap().width() == 1

        state.setIndex(-5)
        assert state.pixmap().width() == 1
        state.setIndex(99)
        assert state.pixmap().width() == 3
        state.setIndex(1)
        assert state.pixmap().width() == 2

        assert changes == [0, 2, 1]

    def test_interactive_image_scales_pixmap_event(self, qapp):
        image = InteractiveImage(scale_x=20, scale_y=40)
        source = Event[[QPixmap]]()

        assert image.imagePathBy(Event[[str]]()) is image
        assert image.pixmapBy(source) is image

        source.emit(QPixmap(10, 10))

        assert image.pixmap().width() == 20
        assert image.pixmap().height() == 40

    def test_interactive_image_loads_path_event(self, qapp, tmp_path):
        source_image = QImage(10, 10, QImage.Format.Format_RGB32)
        source_image.fill(Qt.GlobalColor.red)
        path = tmp_path / "source.png"
        assert source_image.save(str(path))

        image = InteractiveImage(scale_x=20, scale_y=30)
        paths = Event[[str]]()
        image.imagePathBy(paths)

        paths.emit(str(path))

        assert image.pixmap().width() == 20
        assert image.pixmap().height() == 30


class TestScreenManager:
    def test_eager_screens_materialized_at_construction(self, qapp):
        first = MWidget()
        second = MWidget()
        manager = ScreenManager(first, second)

        assert manager.content == [first, second]
        assert manager.index == 0
        assert manager.maxIndex == 1
        assert manager.canGoBack is False
        assert manager.canGoForward is True

    def test_navigation_with_eager_and_lazy_screens(self, qapp):
        first = MWidget()
        lazy = MWidget()
        calls = []

        def factory():
            calls.append(True)
            return lazy

        manager = ScreenManager(first, factory, MWidget())
        changes = []
        manager.indexChanged.connect(changes.append)

        assert calls == []
        assert manager.maxIndex == 0

        manager.nextScreen()
        assert calls == [True]
        assert manager.index == 1

        manager.nextScreen()
        assert manager.index == 2
        assert manager.canGoForward is False

        manager.prevScreen()
        assert manager.index == 1
        manager.prevScreen()
        assert manager.index == 0
        assert manager.canGoBack is False
        assert changes == [1, 2, 1, 0]

    def test_leaving_frontier_deletes_lazy_screen(self, qapp):
        first = MWidget()
        calls = []

        def factory():
            calls.append(len(calls))
            return MWidget()

        manager = ScreenManager(first, factory)
        changes = []
        manager.indexChanged.connect(changes.append)

        manager.nextScreen()
        assert calls == [0]
        assert manager.index == 1
        assert manager.maxIndex == 1

        manager.prevScreen()
        assert manager.index == 0
        assert manager.maxIndex == 0

        manager.nextScreen()
        assert calls == [0, 1]
        assert manager.index == 1
        assert changes == [1, 0, 1]

    def test_set_index_clamps_and_emits(self, qapp):
        manager = ScreenManager(MWidget(), MWidget(), MWidget())
        changes = []
        manager.indexChanged.connect(changes.append)

        manager.setIndex(99)
        assert manager.index == 2
        manager.setIndex(-10)
        assert manager.index == 0
        assert changes == [1, 2, 1, 0]

        manager.goToStart()
        assert manager.index == 0

    def test_set_index_materializes_lazy_leading_screen(self, qapp):
        calls = []

        def factory():
            calls.append(True)
            return MWidget()

        manager = ScreenManager(factory, MWidget())

        assert calls == [True]
        assert manager.index == 0

        manager.setIndex(1)
        assert manager.index == 1

    def test_empty_manager_operations_are_safe(self, qapp):
        manager = ScreenManager()

        manager.nextScreen()
        manager.prevScreen()
        manager.setIndex(0)
        manager.goToStart()

        assert manager.index == 0
        assert manager.canGoBack is False
        assert manager.canGoForward is False

    def test_add_screen(self, qapp):
        eager = MWidget()
        lazy_calls = []

        def factory():
            lazy_calls.append(True)
            return MWidget()

        manager = ScreenManager(factory, factory)
        assert len(lazy_calls) == 1  # leading lazy screen materialized
        assert manager.maxIndex == 0

        assert manager.addScreen(eager) is manager
        assert len(manager.content) == 3
        assert manager.maxIndex == 0  # pending lazy screens block materialization

        manager.nextScreen()
        assert len(lazy_calls) == 2
        assert manager.index == 1

    def test_add_screen_to_empty_manager(self, qapp):
        eager = MWidget()
        manager = ScreenManager()

        assert manager.addScreen(eager) is manager
        assert manager.maxIndex == 0
        assert manager.content == [eager]

    def test_add_lazy_screen_to_empty_manager_materializes_it(self, qapp):
        calls = []

        def factory():
            calls.append(True)
            return MWidget()

        manager = ScreenManager()
        manager.addScreen(factory)

        assert calls == [True]
        assert manager.maxIndex == 0

    def test_insert_screen_at_end_keeps_lazy_screen_pending(self, qapp):
        calls = []

        def factory():
            calls.append(True)
            return MWidget()

        manager = ScreenManager(MWidget())
        assert manager.insertScreen(1, factory) is manager

        assert calls == []
        assert len(manager.content) == 2
        assert manager.canGoForward is True

        manager.nextScreen()
        assert calls == [True]
        assert manager.index == 1

    def test_insert_screen_before_materialized_section(self, qapp):
        calls = []

        def factory():
            calls.append(True)
            return MWidget()

        manager = ScreenManager(MWidget())
        changes = []
        manager.indexChanged.connect(changes.append)

        assert manager.insertScreen(0, factory) is manager

        assert calls == [True]
        assert manager.maxIndex == 1
        assert changes == [manager.index]


class TestSurveyAndGroups:
    def test_survey_tracks_field_status(self, qapp):
        name = LineEdit()
        email = LineEdit()
        survey = Survey(("Name", name), ("Email", email))
        any_events = []
        all_events = []
        survey.anyTextFieldFilled.connect(any_events.append)
        survey.allTextFieldFilled.connect(all_events.append)

        assert isinstance(survey.layout(), QFormLayout)
        assert len(survey.formStatus) == 2
        assert [status.value for status in survey.formStatus] == ["", ""]

        name.setText("Ana")
        assert survey.formStatus[0].value == "Ana"
        assert any_events[-1] is True
        assert all_events[-1] is False

        email.setText("ana@example.com")
        assert any_events[-1] is True
        assert all_events[-1] is True

        survey.clear()
        assert name.text() == ""
        assert email.text() == ""
        assert any_events[-1] is False
        assert all_events[-1] is False

    def test_survey_creates_line_edits_for_string_entries(self, qapp):
        survey = Survey("Name")

        assert survey.layout().rowCount() == 1
        assert len(survey.findChildren(LineEdit)) == 1

    def test_check_box_group(self, qapp):
        group = CheckBoxGroup("A", "B", "C", defaultOn=1)
        checkboxes = {checkbox.text(): checkbox for checkbox in group.findChildren(QCheckBox)}
        any_events = []
        all_events = []
        group.anyChecked.connect(any_events.append)
        group.allChecked.connect(all_events.append)

        assert [status.value for status in group.checkStatus] == [False, True, False]
        assert group.selectedIndex == (1,)
        assert group.anyChecked.value is True
        assert group.allChecked.value is False

        checkboxes["A"].setChecked(True)
        checkboxes["C"].setChecked(True)
        assert group.selectedIndex == (0, 1, 2)
        assert group.allChecked.value is True
        assert group.anyChecked.value is True

        checkboxes["B"].setChecked(False)
        assert group.allChecked.value is False
        assert group.anyChecked.value is True
        assert checkboxes["B"].isChecked() is False

        group.clear()
        assert group.selectedIndex == ()
        assert group.anyChecked.value is False
        assert group.allChecked.value is False
        assert any_events[-1] is False
        assert all_events[-1] is False

    def test_check_box_group_clear_on_event_and_grid_layout(self, qapp):
        group = CheckBoxGroup(
            "A", "B", "C", defaultOn=0, orientation=QGridLayout(), columns=2
        )
        clear_event = Event[[]]()
        group.clearOn(clear_event)

        layout = group.layout()
        assert isinstance(layout, QGridLayout)
        assert layout.count() == 3
        assert layout.itemAtPosition(0, 0) is not None
        assert layout.itemAtPosition(1, 0) is not None

        assert group.selectedIndex == (0,)
        clear_event.emit()
        assert group.selectedIndex == ()

    def test_radio_group(self, qapp):
        group = RadioGroup("A", "B", "C", defaultOn=1)
        radios = {radio.text(): radio for radio in group.findChildren(type(group._buttons[0]))}
        changes = []
        group.indexChanged.connect(changes.append)

        assert group.selectedIndex == 1
        assert group.anyChecked.value is True

        radios["C"].setChecked(True)
        assert group.selectedIndex == 2
        assert changes[-1] == 2

        group.clear()
        assert group.selectedIndex is None
        assert changes[-1] == -1
        assert group.anyChecked.value is False

        group.clear()  # nothing checked -> no event
        assert changes.count(-1) == 1

    def test_radio_group_without_default(self, qapp):
        group = RadioGroup("A", "B")

        assert group.selectedIndex is None
        assert group.anyChecked.value is False


class TestDropdown:
    def test_options_payloads_and_placeholder(self, qapp):
        dropdown = Dropdown("One", ("Two", 2), ("Three", 3), placeholder="Choose")

        assert dropdown.count() == 3
        assert dropdown.currentIndex() == -1
        assert dropdown.selectedData is None
        assert dropdown.dataAt(0) is None
        assert dropdown.dataAt(1) == 2
        assert dropdown.placeholderText() == "Choose"

        assert dropdown.addOption("Four", 4) is dropdown
        assert dropdown.count() == 4
        assert dropdown.dataAt(3) == 4

    def test_callbacks_on_selection_change(self, qapp):
        dropdown = Dropdown("One", ("Two", 2), ("Three", 3))
        data_changes = []
        text_changes = []
        index_changes = []
        activated = []

        dropdown.onDataChange(data_changes.append)
        dropdown.onTextChange(text_changes.append)
        dropdown.onIndexChange(index_changes.append)
        dropdown.onActivated(activated.append)

        dropdown.setCurrentIndex(2)

        assert data_changes == [3]
        assert text_changes == ["Three"]
        assert index_changes == [2]

        dropdown.activated.emit(2)
        assert activated == [2]

    def test_write_on_state_and_clear(self, qapp):
        dropdown = Dropdown("One", ("Two", 2))
        state = StateVar("")
        dropdown.writeOn(state)

        dropdown.setCurrentIndex(1)
        assert state.value == "Two"

        dropdown.clear()
        assert dropdown.currentIndex() == -1
        assert dropdown.selectedData is None

    def test_initial_text_and_editable(self, qapp):
        dropdown = Dropdown("One", ("Two", 2), text="Two")
        assert dropdown.currentText() == "Two"
        assert dropdown.selectedData == 2

        editable = Dropdown("One", editable=True)
        assert editable.isEditable() is True


class TestMenus:
    def test_menu_actions_separator_and_submenu(self, qapp):
        menu = Menu()
        triggered = []

        assert menu.action(
            "Open",
            shortcut="Ctrl+O",
            on_trigger=lambda: triggered.append(True),
            checkable=True,
        ) is menu
        action = menu.actions()[0]
        assert action.text() == "Open"
        assert action.isCheckable() is True
        assert action.shortcut().toString() == "Ctrl+O"

        action.trigger()
        assert triggered == [True]

        assert menu.separator() is menu
        assert menu.actions()[-1].isSeparator() is True

        child = Menu()
        child.action("Child")
        assert menu.subMenu(child) is menu
        assert child.menuAction() in menu.actions()

    def test_toggle_action_syncs_with_state(self, qapp):
        menu = Menu()
        state = StateVar(True)

        assert menu.toggleAction("Auto", state) is menu
        action = menu.actions()[0]
        assert action.isCheckable() is True
        assert action.isChecked() is True

        action.setChecked(False)
        assert state.value is False

        state.set_value(True)
        assert action.isChecked() is True

    def test_menu_bar(self, qapp):
        file_menu = Menu()
        file_menu.setTitle("File")
        edit_menu = Menu()
        edit_menu.setTitle("Edit")

        bar = MenuBar(file_menu, edit_menu)

        assert len(bar.actions()) == 2
        assert bar.actions()[0].text() == "File"


class TestDialogs:
    def test_dialog_content_and_buttons_order(self, qapp):
        dialog = Dialog(Label("body"))

        assert dialog._body.count() == 1
        assert dialog.withContent(Label("extra")) is dialog
        assert dialog.withButtons(
            QDialogButtonBox.StandardButton.Ok, QDialogButtonBox.StandardButton.Cancel
        ) is dialog

        buttons = dialog.buttonBox.standardButtons()
        assert buttons & QDialogButtonBox.StandardButton.Ok
        assert buttons & QDialogButtonBox.StandardButton.Cancel
        assert dialog._body.indexOf(dialog.buttonBox) == dialog._body.count() - 1

        dialog.withContent(Label("late"))
        assert dialog._body.indexOf(dialog.buttonBox) == dialog._body.count() - 1

    def test_dialog_with_layout_appends_to_body(self, qapp):
        dialog = Dialog()
        dialog.withButtons(QDialogButtonBox.StandardButton.Ok)
        initial = dialog._body.count()

        assert dialog.withLayout(Column(Label("nested"))) is dialog

        assert dialog._body.count() == initial + 1
        assert dialog._body.indexOf(dialog.buttonBox) == dialog._body.count() - 1

    def test_dialog_ok_and_cancel_buttons(self, qapp):
        dialog = Dialog()
        accepted = []
        rejected = []
        dialog.accepted.connect(lambda: accepted.append(True))
        dialog.rejected.connect(lambda: rejected.append(True))

        dialog.withOkCancel()
        ok_button = next(
            button
            for button in dialog.buttonBox.buttons()
            if dialog.buttonBox.buttonRole(button)
            == QDialogButtonBox.ButtonRole.AcceptRole
        )
        ok_button.click()
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert accepted == [True]

        dialog2 = Dialog()
        rejected2 = []
        dialog2.rejected.connect(lambda: rejected2.append(True))
        dialog2.withCancelButton()
        cancel_button = next(
            button
            for button in dialog2.buttonBox.buttons()
            if dialog2.buttonBox.buttonRole(button)
            == QDialogButtonBox.ButtonRole.RejectRole
        )
        cancel_button.click()
        assert dialog2.result() == QDialog.DialogCode.Rejected
        assert rejected2 == [True]

    def test_dialog_standard_ok_button(self, qapp):
        dialog = Dialog()
        dialog.withButtons(QDialogButtonBox.StandardButton.Ok)

        dialog.buttonBox.button(QDialogButtonBox.StandardButton.Ok).click()

        assert dialog.result() == QDialog.DialogCode.Accepted

    def test_dialog_custom_buttons(self, qapp):
        dialog = Dialog()
        custom = Button("Custom")

        assert dialog.withButton(custom) is dialog
        assert custom in dialog.buttonBox.buttons()

        ok = Button("Accept")
        cancel = Button("Discard")
        dialog2 = Dialog().withOkCancel(ok, cancel)
        assert ok in dialog2.buttonBox.buttons()
        assert cancel in dialog2.buttonBox.buttons()

    def test_dialog_with_ok_button_defaults(self, qapp):
        dialog = Dialog()
        assert dialog.withOkButton() is dialog
        assert dialog.withCancelButton() is dialog
        assert len(dialog.buttonBox.buttons()) == 2


class TestMiscWidgets:
    def test_main_window_helpers(self, qapp):
        window = MainWindow()
        menu_bar = MenuBar()
        central = Label("center")

        assert window.withMenu(menu_bar) is window
        assert window.menuBar() is menu_bar
        assert window.withCentralWidget(central) is window
        assert window.centralWidget() is central

        with pytest.raises(IllegalExpression, match="cannot be changed"):
            window.withLayout(Column())

    def test_bottom_bar(self, qapp):
        left_one = BottomBarButton("L1")
        left_two = BottomBarButton("L2")
        right_one = BottomBarButton("R1")

        assert left_one.text() == "L1"
        assert left_one.objectName() == "BottomBarButton"
        assert left_one.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Maximum
        assert left_one.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Fixed

        bar = BottomBar([left_one, left_two], [right_one])
        layout = bar.layout()
        assert layout.count() == 4
        assert layout.itemAt(2).spacerItem() is not None
        assert layout.spacing() == 2
        margins = layout.contentsMargins()
        assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (
            5,
            5,
            5,
            5,
        )
        assert layout.itemAt(0).alignment() == Qt.AlignmentFlag.AlignLeft
        assert bar.sizePolicy().horizontalPolicy() == QSizePolicy.Policy.Expanding
        assert bar.sizePolicy().verticalPolicy() == QSizePolicy.Policy.MinimumExpanding
        assert len(bar.findChildren(BottomBarButton)) == 3

    def test_bottom_bar_button_with_icon(self, qapp):
        icon = QPixmap(4, 4)
        button = BottomBarButton("Icon", icon=icon)

        assert not button.icon().isNull()

    def test_scroll_area(self, qapp):
        content_layout = Column(Label("content"))
        scroll = ScrollArea(content_layout)

        assert scroll.widgetResizable() is True
        assert scroll.content.layout() is content_layout
        assert scroll.widget() is scroll.content

        seen = []
        assert scroll.withContentSettings(
            lambda content: content.setObjectName("inner"),
            lambda content: seen.append(content),
        ) is scroll
        assert scroll.content.objectName() == "inner"
        assert seen == [scroll.content]

    def test_temporal_screen_finishment(self, qapp):
        layout = Column()
        screen = TemporalScreen(layout, life_time=60_000)
        finished = []

        assert screen.layout() is layout
        assert screen.onLifeTimeFinished(lambda: finished.append(True)) is screen

        screen.finish_existence()

        assert finished == [True]
        assert screen.parent() is None

    def test_temporal_screen_timer_emits_lifetime_finished(self, qapp):
        screen = TemporalScreen(Column(), life_time=5)
        finished = []
        screen.onLifeTimeFinished(lambda: finished.append(True))

        QTest.qWait(100)

        assert finished == [True]
