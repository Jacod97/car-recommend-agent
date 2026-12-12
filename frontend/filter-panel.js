// 접이식 필터 목록. 내차사기의 왼쪽 필터와 AI 상담의 필터 서랍이 같이 쓴다.
// createFilterPanel(root, filters, facets, onChange): root 안에 그리고, 고칠 때마다 filters를 바꾼 뒤 onChange()를 부른다.
// 바깥에서 filters를 바꾸면(칩 지우기, 초기화) 돌려받은 sync()로 화면을 맞춘다.

const PRICE_STEPS = [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000];

const PRICE_PRESETS = [
  { label: "~1천", minimum: null, maximum: 1000 },
  { label: "1천~2천", minimum: 1000, maximum: 2000 },
  { label: "2천~3천", minimum: 2000, maximum: 3000 },
  { label: "3천~4천", minimum: 3000, maximum: 4000 },
  { label: "4천~5천", minimum: 4000, maximum: 5000 },
  { label: "5천~", minimum: 5000, maximum: null },
];

const MILEAGE_CHOICES = [
  { label: "1만km 이하", value: 10000 },
  { label: "3만km 이하", value: 30000 },
  { label: "5만km 이하", value: 50000 },
  { label: "10만km 이하", value: 100000 },
];

function createFilterPanel(root, filters, facets, onChange) {
  const checks = [];
  const gridButtons = [];
  const modelLists = [];
  const presetButtons = [];
  const mileageButtons = [];
  const selects = {};
  let priceDropCheckbox;

  function change() {
    sync();
    onChange();
  }

  function toggle(key, value) {
    const values = filters.selected[key];
    if (values.has(value)) values.delete(value);
    else values.add(value);
    change();
  }

  function section(title, note, ...children) {
    const element = createElement("section", "filter-section");
    const header = createElement("button", "filter-section-header");
    header.type = "button";
    header.setAttribute("aria-expanded", "true");
    const label = createElement("span", "", title);
    if (note) label.append(" ", createElement("small", "", note));
    header.append(label, createIcon("chevron-right"));

    const body = createElement("div", "filter-section-body");
    body.append(...children);
    header.addEventListener("click", () => {
      const isExpanded = header.getAttribute("aria-expanded") === "true";
      header.setAttribute("aria-expanded", String(!isExpanded));
      body.hidden = isExpanded;
    });
    element.append(header, body);
    return element;
  }

  function checkRow(key, value, label, count) {
    const row = createElement("label", "check-row");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.dataset.key = key;
    checkbox.value = value;
    checkbox.addEventListener("change", () => toggle(key, value));
    checks.push(checkbox);
    row.append(checkbox, createElement("span", "check-label", label), createElement("span", "check-count", formatPrice(count)));
    return row;
  }

  function checkList(key) {
    const list = createElement("div", "check-list");
    for (const value of FILTER_CHOICES[key]) {
      const label = key === "source" ? SOURCE_LABELS[value] : value;
      list.append(checkRow(key, value, label, FACET_COUNTS[key]?.get(value) ?? 0));
    }
    return list;
  }

  function gridButton(label, onClick, registry) {
    const button = createElement("button", "grid-button", label);
    button.type = "button";
    button.addEventListener("click", onClick);
    registry.push(button);
    return button;
  }

  function bodyTypeGrid() {
    const grid = createElement("div", "button-grid");
    for (const value of FILTER_CHOICES.bodyType) {
      const button = gridButton(value, () => toggle("bodyType", value), gridButtons);
      button.dataset.key = "bodyType";
      button.dataset.value = value;
      grid.append(button);
    }
    return grid;
  }

  // 제조사를 고르면 그 아래에 모델 목록이 펼쳐진다
  function makerTree() {
    const tree = createElement("div", "maker-tree");
    for (const maker of FILTER_CHOICES.maker) {
      const group = createElement("div", "maker-group");
      const makerRow = checkRow("maker", maker, maker, FACET_COUNTS.maker?.get(maker) ?? 0);
      makerRow.classList.add("maker-row");

      const modelList = createElement("div", "model-list");
      modelList.dataset.maker = maker;
      for (const item of facets.models.filter((model) => model.brand === maker)) {
        modelList.append(checkRow("model", item.label, item.label, item.count));
      }
      modelLists.push(modelList);
      group.append(makerRow, modelList);
      tree.append(group);
    }
    return tree;
  }

  function rangeSelect(key, placeholder, values, format) {
    const select = document.createElement("select");
    for (const [value, label] of [["", placeholder], ...values.map((value) => [value, format(value)])]) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.append(option);
    }
    select.addEventListener("change", () => {
      filters[key] = select.value === "" ? null : Number(select.value);
      change();
    });
    selects[key] = select;
    return select;
  }

  function rangeRow(minimumKey, maximumKey, values, format) {
    const row = createElement("div", "range-row");
    row.append(rangeSelect(minimumKey, "최소", values, format), createElement("span", "", "~"), rangeSelect(maximumKey, "최대", values, format));
    return row;
  }

  function pricePresets() {
    const grid = createElement("div", "button-grid button-grid-compact");
    for (const preset of PRICE_PRESETS) {
      grid.append(
        gridButton(preset.label, () => {
          const isActive = filters.priceMinimum === preset.minimum && filters.priceMaximum === preset.maximum;
          filters.priceMinimum = isActive ? null : preset.minimum;
          filters.priceMaximum = isActive ? null : preset.maximum;
          change();
        }, presetButtons),
      );
    }
    return grid;
  }

  function mileageGrid() {
    const grid = createElement("div", "button-grid");
    for (const choice of MILEAGE_CHOICES) {
      grid.append(
        gridButton(choice.label, () => {
          filters.mileageMaximum = filters.mileageMaximum === choice.value ? null : choice.value;
          change();
        }, mileageButtons),
      );
    }
    return grid;
  }

  function priceDropRow() {
    const row = createElement("label", "check-row check-row-separated");
    priceDropCheckbox = document.createElement("input");
    priceDropCheckbox.type = "checkbox";
    priceDropCheckbox.addEventListener("change", () => {
      filters.priceDropOnly = priceDropCheckbox.checked;
      change();
    });
    row.append(priceDropCheckbox, createElement("span", "check-label", "가격 내린 매물만"));
    return row;
  }

  // 화면을 filters에 맞춘다
  function sync() {
    // 제조사를 해제하면 그 제조사의 모델도 고른 조건에서 뺀다
    for (const model of [...filters.selected.model]) {
      if (!filters.selected.maker.has(makerOfModel(model))) filters.selected.model.delete(model);
    }
    for (const checkbox of checks) checkbox.checked = filters.selected[checkbox.dataset.key].has(checkbox.value);
    for (const button of gridButtons) {
      button.setAttribute("aria-pressed", String(filters.selected[button.dataset.key].has(button.dataset.value)));
    }
    for (const modelList of modelLists) {
      const hasSelectedModel = [...modelList.querySelectorAll("input")].some((input) => input.checked);
      modelList.hidden = !filters.selected.maker.has(modelList.dataset.maker) && !hasSelectedModel;
    }
    PRICE_PRESETS.forEach((preset, index) => {
      const isActive = filters.priceMinimum === preset.minimum && filters.priceMaximum === preset.maximum;
      presetButtons[index].setAttribute("aria-pressed", String(isActive));
    });
    MILEAGE_CHOICES.forEach((choice, index) => {
      mileageButtons[index].setAttribute("aria-pressed", String(filters.mileageMaximum === choice.value));
    });
    for (const [key, select] of Object.entries(selects)) select.value = filters[key] ?? "";
    priceDropCheckbox.checked = filters.priceDropOnly;
  }

  const years = [...facets.years].sort((first, second) => first - second);
  const priceFormat = (value) => `${formatPrice(value)}만원`;
  root.replaceChildren(
    section("차종", "여러 개 선택", bodyTypeGrid()),
    section("제조사 · 모델", "여러 개 선택", makerTree()),
    section("가격", "만원", rangeRow("priceMinimum", "priceMaximum", PRICE_STEPS, priceFormat), pricePresets()),
    section("연식", null, rangeRow("yearMinimum", "yearMaximum", years, (value) => `${value}년`)),
    section("주행거리", null, mileageGrid()),
    section("연료", null, checkList("fuel")),
    section("사고 여부", null, checkList("accident")),
    section("판매처", null, checkList("source"), priceDropRow()),
  );
  sync();
  return { sync };
}
