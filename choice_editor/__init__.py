"""Install choice controls in the Anki desktop editor."""

import json
from pathlib import Path

from aqt import gui_hooks
from aqt.qt import QTimer
from aqt.reviewer import RefreshNeeded

INLINE_SCRIPT = Path(__file__).with_name("inline.js").read_text(encoding="utf-8")
SAVE_COMMAND = "choiceEditorSave:"
CHOICE_FIELDS = ("答案", "题型", "额外选项")


def install_inline_controls(editor):
    editor.web.eval(INLINE_SCRIPT)


def load_legacy_note(editor):
    note = getattr(editor, "note", None)
    if note is not None:
        payload = json.dumps({"id": note.id, "mid": note.mid, "fields": note.fields})
        editor.web.eval(f"window.choiceEditorLoadLegacy?.({payload})")


def schedule_reviewer_refresh(editor, note_id):
    mw = editor.mw
    reviewer = mw.reviewer
    if mw.state != "review" or reviewer.card is None or reviewer.card.nid != note_id:
        return
    timer = getattr(reviewer, "_choice_refresh_timer", None)
    if timer is None:
        timer = QTimer(mw)
        timer.setSingleShot(True)

        def refresh():
            if mw.state == "review" and reviewer.card is not None and reviewer.card.nid == timer.note_id:
                if reviewer._refresh_needed != RefreshNeeded.QUEUES:
                    reviewer._refresh_needed = RefreshNeeded.NOTE_TEXT
                reviewer.refresh_if_needed()

        timer.timeout.connect(refresh)
        reviewer._choice_refresh_timer = timer
    timer.note_id = note_id
    timer.start(180)


def save_legacy_choice(handled, message, editor):
    if handled[0]:
        return handled
    note = getattr(editor, "note", None)
    if note is None:
        return handled
    if not message.startswith(SAVE_COMMAND):
        if getattr(editor, "_choice_controlled_note", None) == (note.id, note.mid):
            parts = message.split(":", 3)
            if len(parts) == 4 and parts[0] in {"key", "blur"} and parts[2] == str(note.id):
                if parts[1].isdigit() and int(parts[1]) in (note.keys().index(field) for field in CHOICE_FIELDS):
                    return True, None
        return handled
    payload = json.loads(message[len(SAVE_COMMAND):])
    if (note.id, note.mid) != (payload["id"], payload["mid"]):
        return True, False
    if any(field not in note for field in CHOICE_FIELDS):
        return True, False
    editor._choice_controlled_note = (note.id, note.mid)
    changed = False
    for field, value in zip(CHOICE_FIELDS, payload["values"], strict=True):
        if note[field] != value:
            note[field] = value
            changed = True
    if changed and not editor.addMode:
        changes = editor.mw.col.update_note(note)
        gui_hooks.operation_did_execute(changes, editor)
        schedule_reviewer_refresh(editor, note.id)
    return True, True


gui_hooks.editor_did_init.append(install_inline_controls)
gui_hooks.editor_did_load_note.append(load_legacy_note)
gui_hooks.webview_did_receive_js_message.append(save_legacy_choice)
