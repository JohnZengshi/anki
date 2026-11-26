"""Install an Anki note type for single- and multiple-answer questions."""

import argparse
from pathlib import Path

from anki.collection import Collection


NOTE_TYPE = "选择题（单选 / 多选）"
LEGACY_NOTE_TYPE = "四选一 · 单选题"
DECK = "选择题示例"
TAG = "single_choice_template_sample"
FIELDS = {
    "题干": "你在浏览器里打开一篇以前收藏的文章，网页能正常收到服务器的响应，但返回的 HTTP 状态码是 404。根据这个状态码，下面哪一项最准确地描述了发生的情况？",
    "A": "服务器已成功处理请求，并返回了浏览器所请求的文章内容。这通常对应 HTTP 200。",
    "B": "服务器收到了请求，但找不到该地址对应的目标资源。文章可能已被移走、删除，或者网址有误。",
    "C": "服务器在处理请求时遇到了意外错误，因此没能完成请求。这通常对应 HTTP 500。",
    "D": "服务器表示该资源已经永久迁移，并提供了新的访问地址供浏览器跳转。这通常对应 HTTP 301。",
    "答案": "B",
    "解析": "404 Not Found 表示服务器找不到目标资源。200 表示成功，500 表示服务器内部错误，301 表示永久重定向。",
    "题型": "",
    "E": "",
    "F": "",
    "G": "",
    "H": "",
    "额外选项": "",
}

OPTIONS = "ABCDEFGH"
EXTRA_OPTIONS = """<div class="extra-options" hidden>{{额外选项}}</div>"""
RENDER_EXTRA = """
  const extra = quiz.querySelector(".extra-options");
  const rows = extra.cloneNode(true);
  for (const br of rows.querySelectorAll("br")) br.replaceWith("\\n");
  for (const block of rows.querySelectorAll("div, p")) block.append("\\n");
  const list = quiz.querySelector(".buttons, .choices");
  const editing = list.classList.contains("buttons");
  function optionCode(index) {
    let code = "";
    for (let number = index + 1; number > 0; number = Math.floor((number - 1) / 26)) {
      code = String.fromCharCode(65 + (number - 1) % 26) + code;
    }
    return code;
  }
  rows.textContent.split("\\n").map(row => row.trim()).filter(Boolean).forEach((text, index) => {
    const code = optionCode(index + 8);
    const option = document.createElement(editing ? "button" : "li");
    if (editing) {
      option.type = "button";
      option.dataset.option = code;
    }
    const label = document.createElement("b");
    label.textContent = code;
    const content = document.createElement(editing ? "span" : "div");
    content.textContent = text;
    option.append(label, content);
    list.append(option);
  });
"""


def options_html(interactive: bool) -> str:
    rows = []
    for letter in OPTIONS:
        field = "{{" + letter + "}}"
        if interactive:
            item = f'<button type="button" data-option="{letter}"><b>{letter}</b><span>{field}</span></button>'
        else:
            item = f'<li><b>{letter}</b><div>{field}</div></li>'
        rows.append("{{#" + letter + "}}" + item + "{{/" + letter + "}}")
    return "\n".join(rows)


QUESTION = """<div class="question">{{题干}}</div>
<ol class="choices">""" + options_html(False) + "</ol>"

FRONT = """{{#题干}}
<main class="quiz">
<div class="label">单选题</div>
<div class="question">{{题干}}</div>
<div class="buttons" role="group" aria-label="答案选项">
""" + options_html(True) + """
</div>
""" + EXTRA_OPTIONS + """
<span class="mode" hidden>{{题型}}</span>
<span class="key" hidden>{{答案}}</span>
<button class="submit" type="button" hidden disabled>提交答案</button>
<div class="feedback" role="status"></div>
<script>
(() => {
  const quiz = document.querySelector(".quiz");
""" + RENDER_EXTRA + """
  const buttons = Array.from(quiz.querySelectorAll("button[data-option]"));
  const key = new Set(quiz.querySelector(".key").textContent.trim().toUpperCase()
    .split(/[\\s,，、]+/).filter(Boolean));
  const mode = quiz.querySelector(".mode").textContent.trim();
  const multiple = mode === "多选" || (mode !== "单选" && key.size > 1);
  const submit = quiz.querySelector(".submit");
  const feedback = quiz.querySelector(".feedback");
  const selected = new Set();
  const correct = buttons.filter(button => key.has(button.dataset.option));

  quiz.querySelector(".label").textContent = multiple ? "多选题" : "单选题";
  submit.hidden = !multiple;

  function grade() {
    if (!key.size || correct.length !== key.size || (!multiple && key.size !== 1)) {
      feedback.textContent = "请检查答案字段中的选项字母。";
      return;
    }
    const passed = selected.size === key.size && correct.every(button => selected.has(button));
    for (const button of buttons) {
      button.disabled = true;
      button.classList.toggle("correct", key.has(button.dataset.option));
      button.classList.toggle("incorrect", selected.has(button) && !key.has(button.dataset.option));
    }
    submit.disabled = true;
    feedback.dataset.result = passed ? "correct" : "incorrect";
    feedback.textContent = passed
      ? "答对了！翻面查看解析。"
      : "答错了。正确答案是 " + correct.map(button => button.dataset.option).join("、") + "，翻面查看解析。";
  }

  for (const button of buttons) {
    if (multiple) button.setAttribute("aria-pressed", "false");
    button.addEventListener("click", () => {
      if (selected.has(button)) selected.delete(button);
      else selected.add(button);
      if (multiple) {
        button.setAttribute("aria-pressed", String(selected.has(button)));
        submit.disabled = selected.size === 0;
      } else {
        grade();
        selected.clear();
      }
    });
  }
  submit.addEventListener("click", grade);
})();
</script>
</main>
{{/题干}}"""

BACK = """<main class="quiz">
""" + QUESTION + """
""" + EXTRA_OPTIONS + """
<hr id="answer">
<section class="solution">
  <div class="answer">正确答案 <b>{{答案}}</b></div>
  {{#解析}}<div class="explanation">{{解析}}</div>{{/解析}}
</section>
<script>
(() => {
  const quiz = document.querySelector(".quiz");
""" + RENDER_EXTRA + """
})();
</script>
</main>"""

CSS = """.card {
  --canvas: #f2f1eb;
  --paper: #fcfbf7;
  --ink: #202a27;
  --line: #c9d1c8;
  --accent: #1c6152;
  --tint: #e4eee7;
  --good: #1c6152;
  --good-bg: #dbeee3;
  --error: #943b31;
  --error-bg: #f8e7e2;
  background: var(--canvas);
  color: var(--ink);
  font: 17px/1.6 Geist, "Microsoft YaHei UI", system-ui, sans-serif;
}

.card.nightMode, .nightMode .card, .card.night_mode, .night_mode .card {
  --canvas: #171d1a;
  --paper: #212a25;
  --ink: #e8eee8;
  --line: #526158;
  --accent: #a1dac5;
  --tint: #2e4037;
  --good: #a8e0c6;
  --good-bg: #293f34;
  --error: #ffc1b4;
  --error-bg: #49302c;
}

.quiz {
  box-sizing: border-box;
  font-size: clamp(13px, min(2.3vw, 3.5vh), 19px);
  width: min(100%, 40em);
  margin: .55em auto;
  padding: .95em 1.15em;
  background: var(--paper);
  border: 1px solid var(--line);
  border-top: 4px solid var(--accent);
  border-radius: 12px;
  color: var(--ink);
  text-align: left;
  overflow-wrap: anywhere;
}
.label { color: var(--accent); font-size: .8em; font-weight: 700; }
.question { margin: .25em 0 .65em; font-size: 1.5em; font-weight: 750; line-height: 1.35; }
.buttons, .choices { display: flex; flex-direction: column; gap: .32em; }
.choices { padding: 0; margin: 0; list-style: none; }
.buttons button, .choices li {
  display: grid;
  grid-template-columns: 1.75em minmax(0, 1fr);
  gap: .6em;
  align-items: center;
  min-height: 2.45em;
  box-sizing: border-box;
  padding: .25em .55em;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--paper);
  color: var(--ink);
  font: inherit;
  text-align: left;
}
.quiz .buttons button {
  width: 100%;
  margin: 0;
  white-space: normal;
  cursor: pointer;
}
.buttons button b, .choices li b, .answer b {
  display: inline-grid;
  place-items: center;
  min-width: 1.65em;
  min-height: 1.65em;
  border-radius: .55em;
  background: var(--tint);
  color: var(--accent);
  font: 700 .85em/1 Consolas, monospace;
}
.buttons button:not(:disabled):hover { border-color: var(--accent); background: var(--tint); }
.buttons button[aria-pressed="true"]:not(:disabled) { border-color: var(--accent); background: var(--tint); }
.quiz .submit {
  margin: .65em 0 0;
  padding: .35em .9em;
  border: 1px solid var(--accent);
  border-radius: 12px;
  background: var(--tint);
  color: var(--accent);
  font: inherit;
}
.quiz .submit[hidden] { display: none; }
.quiz .submit:not(:disabled) { cursor: pointer; }
.quiz .submit:disabled { opacity: .65; }
.buttons button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.buttons button:disabled { cursor: default; opacity: 1; }
.buttons button.correct, .feedback[data-result="correct"], .solution {
  color: var(--good);
  background: var(--good-bg);
}
.buttons button.incorrect, .feedback[data-result="incorrect"] {
  color: var(--error);
  background: var(--error-bg);
}
.buttons button:is(.correct, .incorrect) { border-color: currentColor; }
.buttons button:is(.correct, .incorrect) b { color: inherit; background: var(--paper); }
.feedback:not(:empty), .solution { margin-top: .55em; padding: .4em .6em; border-radius: 12px; }
.feedback { font-size: .9em; font-weight: 650; }
#answer { margin: .65em 0 0; border: 0; border-top: 1px solid var(--line); }
.answer { display: flex; align-items: center; gap: .5em; font-weight: 750; }
.answer b { background: var(--paper); }
.explanation { margin-top: .25em; color: var(--ink); }

@media (prefers-reduced-motion: no-preference) {
  .buttons button { transition: transform 110ms ease-out; }
  .buttons button:not(:disabled):active { transform: scale(.99); }
}
"""


def install(collection: Collection) -> int:
    model = collection.models.by_name(NOTE_TYPE) or collection.models.by_name(LEGACY_NOTE_TYPE)
    existing_ids = collection.find_notes(f"tag:{TAG}")
    if model is not None:
        names = [field["name"] for field in model["flds"]]
        if names not in (list(FIELDS), list(FIELDS)[:-1], list(FIELDS)[:7]):
            raise ValueError(f"已有同名笔记类型，但字段不同：{NOTE_TYPE}")
    if existing_ids:
        if len(existing_ids) != 1 or model is None or collection.get_note(existing_ids[0]).mid != model["id"]:
            raise ValueError(f"示例标签已被其他笔记使用：{TAG}")

    undo_entry = collection.add_custom_undo_entry("安装单选题模板")
    if model is None:
        model = collection.models.new(NOTE_TYPE)
        for name in FIELDS:
            collection.models.add_field(model, collection.models.new_field(name))
        template = collection.models.new_template("单选题")
        template["qfmt"] = FRONT
        template["afmt"] = BACK
        collection.models.add_template(model, template)
        model["css"] = CSS
        collection.models.add(model)
    else:
        template, = model["tmpls"]
        if (model["name"], names, template["qfmt"], template["afmt"], model["css"]) != (
            NOTE_TYPE, list(FIELDS), FRONT, BACK, CSS
        ):
            for name in list(FIELDS)[len(names):]:
                collection.models.add_field(model, collection.models.new_field(name))
            template["qfmt"] = FRONT
            template["afmt"] = BACK
            model["css"] = CSS
            model["name"] = NOTE_TYPE
            collection.models.update_dict(model)

    if existing_ids:
        collection.merge_undo_entries(undo_entry)
        return existing_ids[0]

    note = collection.new_note(model)
    for name, value in FIELDS.items():
        note[name] = value
    note.add_tag(TAG)
    collection.add_note(note, collection.decks.id(DECK))
    collection.merge_undo_entries(undo_entry)
    return note.id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("collection", type=Path, help="Path to a closed Anki collection.anki2")
    args = parser.parse_args()
    collection = Collection(str(args.collection.resolve()))
    try:
        note_id = install(collection)
        note = collection.get_note(note_id)
        card, = note.cards()
        print(f"note_id={note_id} card_id={card.id}")
    finally:
        collection.close()


if __name__ == "__main__":
    main()
