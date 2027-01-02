"""Reading a screen, giving it an ID, and listing what can be done on it."""

from works_on_my_phone.phone.actions import Action, find, possible_actions
from works_on_my_phone.phone.screen import HOME, Screen, read_screen


def node(text="", box="[0,100][720,200]", inside="", **more) -> str:
    details = {"text": text, "class": "android.widget.TextView", "package": "com.example.notes", "bounds": box}
    details |= {"clickable": "true", "enabled": "true"} | {k.replace("_", "-"): v for k, v in more.items()}
    words = " ".join(f'{key}="{value}"' for key, value in details.items())
    return f"<node {words}>{inside}</node>"


def screen(*nodes: str, activity: str = ".Main") -> Screen:
    whole = node(box="[0,0][720,1280]", clickable="false", inside="".join(nodes))
    return read_screen(f"<hierarchy>{whole}</hierarchy>", activity)


def words(of: Screen) -> list[str]:
    return [text for _, text in possible_actions(of)]


def test_a_button_is_listed_with_its_place():
    assert words(screen(node("Save")))[0] == 'Tap "Save" (top centre)'


def test_an_icon_without_words_is_named_after_its_id():
    icon = node(resource_id="com.example.notes:id/btn_addNote")
    assert words(screen(icon))[0] == 'Tap "btn add note" (top centre)'


def test_a_row_is_named_after_the_text_inside_it():
    row = node(inside=node("Shopping", clickable="false") + node("Milk, eggs", clickable="false"))
    assert words(screen(row))[0] == 'Tap "Shopping" (top centre, Milk, eggs)'


def test_rows_in_a_list_can_be_held():
    rows = node(clickable="false", inside=node("Shopping")).replace("TextView", "ListView", 1)
    assert 'Press and hold "Shopping" (top centre)' in words(screen(rows))


def test_a_text_box_is_named_after_the_words_before_it():
    title = node("Title", "[0,100][720,150]", clickable="false")
    box = node("my note", "[0,160][720,220]").replace("TextView", "EditText")
    assert words(screen(title, box))[:2] == [
        'Type "test" in the text box "Title" (top centre, now "my note")',
        'Empty the text box "Title" (top centre, now "my note")',
    ]


def test_pages_are_swiped_and_lists_are_scrolled():
    pages = node(scrollable="true", clickable="false").replace("TextView", "ViewPager")
    rows = node(scrollable="true", clickable="false").replace("TextView", "ListView")
    assert words(screen(pages))[0].startswith("Swipe to the next page")
    assert words(screen(rows))[0].startswith("Scroll down")


def test_buttons_that_cannot_be_used_are_left_out():
    off = node("Off", enabled="false")
    keyboard = node("Q", package="com.android.inputmethod.latin")
    covered = node("Search", "[600,0][720,96]")
    on_top = node("Move", "[590,0][710,96]")
    assert not screen(off).elements
    assert [e.label for e in screen(keyboard, covered, on_top).elements] == ["Move"]


def test_the_same_screen_has_the_same_id_when_only_numbers_or_typed_text_change():
    def with_values(clock: str, typed: str) -> str:
        return screen(node(clock), node(typed, "[0,300][720,400]").replace("TextView", "EditText")).id

    assert with_values("4:55 PM", "") == with_values("5:01 PM", "hello")


def test_different_screens_have_different_ids():
    ids = {screen(node("Save")).id, screen(node("Send")).id, screen(node("Save"), activity=".Edit").id}
    assert len(ids) == 3


def test_a_button_is_found_again_after_it_moved():
    action, _ = possible_actions(screen(node("Save")))[0]
    moved = screen(node("Cancel"), node("Save", "[0,900][720,1000]"))
    assert find(moved, action).middle == (360, 950)
    assert find(screen(node("Cancel")), action) is None


def test_two_buttons_with_the_same_words_are_told_apart():
    two = screen(node("Delete"), node("Delete", "[0,900][720,1000]"))
    second = [a for a, _ in possible_actions(two) if a.on and a.on[3] == 1][0]
    assert second.words() == 'Tap "Delete" (number 2)'
    assert find(two, second).middle == (360, 950)


def test_a_closed_app_can_only_be_opened_again():
    assert possible_actions(Screen(HOME, "", (), (), (0, 0))) == [(Action("open"), "Open the app again")]


def test_an_action_survives_saving():
    for action, _ in possible_actions(screen(node("Save"), node("x").replace("TextView", "EditText"))):
        assert Action.from_json(action.to_json()) == action


def test_a_drop_down_list_is_tapped_not_scrolled():
    choice = node(inside=node("System default", clickable="false"), scrollable="true").replace("TextView", "Spinner", 1)
    assert words(screen(choice))[0] == 'Tap "System default" (top centre)'


def test_a_small_window_on_a_turned_phone_is_a_different_screen():
    """The window itself stays upright, so its shape does not say how the phone is held."""
    window = node(box="[300,100][700,600]", clickable="false", inside=node("Search", "[300,500][700,600]"))
    upright = read_screen(f'<hierarchy rotation="0">{window}</hierarchy>')
    turned = read_screen(f'<hierarchy rotation="1">{window}</hierarchy>')
    assert upright.id != turned.id
    assert "Turn the phone sideways" in words(upright)
    assert "Turn the phone back upright" in words(turned)
