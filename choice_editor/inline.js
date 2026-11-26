(() => {
  const modeName = "题型";
  const answerName = "答案";
  const extrasName = "额外选项";
  let current;
  let legacyNote;
  let pending = false;
  const style = document.createElement("style");
  style.textContent = `
    .choice-hidden-editor { display: none !important; }
    .choice-inline { padding: 5px 8px; }
    .choice-inline select { min-width: 9em; }
    .choice-inline-row { display: flex; gap: 8px; align-items: center; margin-bottom: 5px; }
    .choice-inline-row input { flex: 1; min-width: 0; }
    .choice-inline-row label { min-width: 2em; }
    .choice-fields { display: flex; flex-direction: column; }
    .choice-mode-first { order: -1; }
    .choice-answer-last { order: 1; }
    .choice-explanation-last { order: 2; }
    .choice-answer-list { display: flex; flex-wrap: wrap; gap: 6px 14px; }
    .choice-answer-list label { display: inline-flex; gap: 4px; align-items: center; cursor: pointer; }
  `;
  document.head.append(style);

  function areaFor(name) {
    const label = [...document.querySelectorAll(".field-container .label-name")]
      .find(element => element.textContent.trim() === name);
    return label?.closest(".field-container")?.querySelector(".editing-area");
  }

  function optionCode(index) {
    let code = "";
    for (let number = index + 1; number > 0; number = Math.floor((number - 1) / 26)) {
      code = String.fromCharCode(65 + (number - 1) % 26) + code;
    }
    return code;
  }

  function decode(markup) {
    const body = new DOMParser().parseFromString(markup, "text/html").body;
    for (const br of body.querySelectorAll("br")) br.replaceWith("\n");
    for (const block of body.querySelectorAll("div, p")) block.append("\n");
    return body.textContent;
  }

  function encode(text) {
    const element = document.createElement("span");
    element.textContent = text;
    return element.innerHTML;
  }

  function refresh() {
    let info = legacyNote;
    if (!info) {
      if (typeof getNoteInfo !== "function" || typeof setFields !== "function") return;
      try {
        info = getNoteInfo();
      } catch {
        return;
      }
    }
    const key = info?.mid + ":" + info?.id;
    if (current?.key === key && current.modeArea.isConnected && current.extrasArea.isConnected) return;
    const modeArea = areaFor(modeName);
    const answerArea = areaFor(answerName);
    const extrasArea = areaFor(extrasName);
    for (const control of document.querySelectorAll(".choice-inline")) control.remove();
    for (const area of document.querySelectorAll(".choice-hidden-editor")) area.classList.remove("choice-hidden-editor");
    const layoutClasses = ["choice-mode-first", "choice-fields", "choice-answer-last", "choice-explanation-last"];
    for (const field of document.querySelectorAll(layoutClasses.map(name => "." + name).join(", "))) {
      field.classList.remove(...layoutClasses);
    }
    if (!modeArea || !answerArea || !extrasArea || info?.fields?.length !== 13) {
      current = undefined;
      return;
    }
    current = {key, modeArea, extrasArea};
    const names = ["题干", "A", "B", "C", "D", "答案", "解析", modeName, "E", "F", "G", "H", extrasName];

    const modePanel = document.createElement("div");
    modePanel.className = "choice-inline";
    const mode = document.createElement("select");
    mode.setAttribute("aria-label", modeName);
    for (const [label, value] of [["自动判断", ""], ["单选", "单选"], ["多选", "多选"]]) {
      mode.add(new Option(label, value));
    }
    mode.value = decode(info.fields[7]).trim();
    if (mode.selectedIndex < 0) mode.selectedIndex = 0;
    modePanel.append(mode);
    modeArea.before(modePanel);
    modeArea.classList.add("choice-hidden-editor");
    modeArea.closest(".field-container")?.classList.add("choice-mode-first");
    modeArea.closest(".fields")?.classList.add("choice-fields");

    const answers = new Set(decode(info.fields[5]).trim().toUpperCase().split(/[\s,，、]+/).filter(Boolean));
    const answerPanel = document.createElement("div");
    answerPanel.className = "choice-inline choice-answer-list";
    answerPanel.setAttribute("role", "group");
    answerPanel.setAttribute("aria-label", answerName);
    answerArea.before(answerPanel);
    answerArea.classList.add("choice-hidden-editor");
    answerArea.closest(".field-container")?.classList.add("choice-answer-last");
    areaFor("解析")?.closest(".field-container")?.classList.add("choice-explanation-last");

    const extraPanel = document.createElement("div");
    extraPanel.className = "choice-inline";
    const list = document.createElement("div");
    const add = document.createElement("button");
    add.type = "button";
    add.textContent = "添加选项";
    extraPanel.append(list, add);
    extrasArea.before(extraPanel);
    extrasArea.classList.add("choice-hidden-editor");

    async function save() {
      const extras = [...list.querySelectorAll("input")]
        .map(input => input.value.trim()).filter(Boolean).map(encode).join("<br>");
      const values = [[5, [...answers].join(", ")], [7, mode.value], [12, extras]];
      if (legacyNote) {
        if (legacyNote !== info) return;
        const payload = {id: info.id, mid: info.mid, values: values.map(([, value]) => value)};
        for (const [index, value] of values) info.fields[index] = value;
        pycmd("choiceEditorSave:" + JSON.stringify(payload));
        return;
      }
      await saveNow(true);
      const latest = getNoteInfo();
      if (latest.mid + ":" + latest.id !== key) return;
      const fields = [...latest.fields];
      fields[5] = [...answers].join(", ");
      fields[7] = mode.value;
      fields[12] = extras;
      setFields(names, fields);
      await saveNow(true);
    }

    function updateAnswers() {
      const extras = [...list.querySelectorAll("input")].filter(input => input.value.trim());
      const codes = [..."ABCDEFGH", ...extras.map((_, index) => optionCode(index + 8))];
      for (const code of answers) if (!codes.includes(code)) answers.delete(code);
      if (mode.value === "单选" && answers.size > 1) {
        const first = answers.values().next().value;
        answers.clear();
        answers.add(first);
      }
      answerPanel.replaceChildren();
      for (const code of codes) {
        const label = document.createElement("label");
        const input = document.createElement("input");
        input.type = mode.value === "单选" ? "radio" : "checkbox";
        input.name = "choice-correct-answer";
        input.checked = answers.has(code);
        input.dataset.choiceCode = code;
        input.addEventListener("change", () => {
          if (input.type === "radio") answers.clear();
          if (input.checked) answers.add(code);
          else answers.delete(code);
          save();
        });
        label.append(input, code);
        answerPanel.append(label);
      }
      updateAvailability();
    }

    function updateAvailability() {
      for (const input of answerPanel.querySelectorAll("input")) {
        const code = input.dataset.choiceCode;
        if (code.length !== 1 || !"ABCDEFGH".includes(code)) continue;
        const host = areaFor(code)?.querySelector(".rich-text-editable");
        const editable = host?.shadowRoot?.querySelector("[contenteditable]");
        const content = editable?.innerHTML ?? info.fields[names.indexOf(code)] ?? "";
        input.disabled = host?.classList.contains("empty") ||
          (!decode(content).replace(/[\u200a-\u200d\ufeff]/g, "").trim() &&
            !/<(?:img|audio|video)\b/i.test(content));
      }
    }

    function renumber() {
      [...list.children].forEach((row, index) => {
        const label = optionCode(index + 8);
        row.querySelector("label").textContent = label;
        row.querySelector("input").setAttribute("aria-label", label);
      });
    }

    function append(text = "") {
      const row = document.createElement("div");
      row.className = "choice-inline-row";
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.type = "text";
      input.value = text;
      input.addEventListener("change", () => {
        updateAnswers();
        save();
      });
      input.addEventListener("keydown", event => {
        if (event.key === "Enter") {
          event.preventDefault();
          event.stopPropagation();
          input.blur();
        }
      });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "删除";
      remove.addEventListener("click", () => {
        const index = [...list.querySelectorAll("input")].filter(field => field.value.trim()).indexOf(input);
        if (index >= 0) {
          const count = [...list.querySelectorAll("input")].filter(field => field.value.trim()).length;
          const shifted = [];
          for (let offset = index + 1; offset < count; offset++) {
            if (answers.delete(optionCode(offset + 8))) shifted.push(optionCode(offset + 7));
          }
          answers.delete(optionCode(index + 8));
          for (const code of shifted) answers.add(code);
        }
        row.remove();
        renumber();
        updateAnswers();
        save();
      });
      row.append(label, input, remove);
      list.append(row);
      renumber();
      return input;
    }

    mode.addEventListener("change", () => {
      updateAnswers();
      save();
    });
    add.addEventListener("click", () => append().focus());
    for (const line of decode(info.fields[12]).split("\n")) {
      if (line.trim()) append(line.trim());
    }
    updateAnswers();
    answerPanel.addEventListener("pointerenter", updateAvailability);
  }

  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      refresh();
    });
  }
  new MutationObserver(schedule).observe(document.body, {
    childList: true, characterData: true, subtree: true,
  });
  window.choiceEditorLoadLegacy = note => {
    if (legacyNote?.id !== note.id || legacyNote?.mid !== note.mid ||
        legacyNote.fields[5] !== note.fields[5] || legacyNote.fields[7] !== note.fields[7] ||
        legacyNote.fields[12] !== note.fields[12]) {
      current = undefined;
      legacyNote = note;
    }
    schedule();
  };
  schedule();
})();
