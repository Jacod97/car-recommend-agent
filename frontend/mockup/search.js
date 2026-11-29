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

const SORT_COMPARATORS = {
  recent: (first, second) => first.daysListed - second.daysListed,
  priceAscending: (first, second) => first.price - second.price,
  priceDescending: (first, second) => second.price - first.price,
  yearDescending: (first, second) => second.year - first.year || first.mileage - second.mileage,
  mileageAscending: (first, second) => first.mileage - second.mileage,
};

// 홈이나 AI 상담의 "조건 수정"에서 넘어오면 그 조건으로 시작한다
const parameters = new URLSearchParams(window.location.search);
const filters = filtersFromParameters(parameters);
let sort = SORT_COMPARATORS[parameters.get("sort")] ? parameters.get("sort") : "recent";

const elements = {
  searchInput: document.getElementById("search-input"),
  makerTree: document.getElementById("maker-tree"),
  priceMinimum: document.getElementById("price-minimum"),
  priceMaximum: document.getElementById("price-maximum"),
  pricePresets: document.getElementById("price-presets"),
  yearMinimum: document.getElementById("year-minimum"),
  yearMaximum: document.getElementById("year-maximum"),
  mileageButtons: document.getElementById("mileage-buttons"),
  priceDropOnly: document.getElementById("price-drop-only"),
  resultCount: document.getElementById("result-count"),
  sortSelect: document.getElementById("sort-select"),
  appliedFilters: document.getElementById("applied-filters"),
  appliedChips: document.getElementById("applied-chips"),
  resetButton: document.getElementById("reset-button"),
  emptyResetButton: document.getElementById("empty-reset-button"),
  listingGrid: document.getElementById("listing-grid"),
  emptyState: document.getElementById("empty-state"),
  consultButton: document.getElementById("consult-button"),
  consultDialog: document.getElementById("consult-dialog"),
  dialogDescription: document.getElementById("dialog-description"),
  dialogChips: document.getElementById("dialog-chips"),
  dialogCount: document.getElementById("dialog-count"),
  consultWithoutButton: document.getElementById("consult-without-button"),
  consultWithButton: document.getElementById("consult-with-button"),
};

function countListings(key, value) {
  return LISTINGS.filter((listing) => listing[key] === value).length;
}

function addOption(select, value, label) {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = label;
  select.append(option);
}

function toggleValue(key, value) {
  const values = filters.selected[key];
  if (values.has(value)) values.delete(value);
  else values.add(value);
  render();
}

// 왼쪽 필터 만들기

function setupAccordion() {
  for (const header of document.querySelectorAll(".filter-section-header")) {
    header.addEventListener("click", () => {
      const isExpanded = header.getAttribute("aria-expanded") === "true";
      header.setAttribute("aria-expanded", String(!isExpanded));
      header.nextElementSibling.hidden = isExpanded;
    });
  }
}

function createCheckRow(key, value, label, count) {
  const row = createElement("label", "check-row");
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.dataset.key = key;
  checkbox.value = value;
  checkbox.addEventListener("change", () => toggleValue(key, value));
  row.append(checkbox, createElement("span", "check-label", label), createElement("span", "check-count", formatPrice(count)));
  return row;
}

function renderChoiceFilters() {
  for (const container of document.querySelectorAll("[data-filter]")) {
    const key = container.dataset.filter;
    for (const value of FILTER_CHOICES[key]) {
      const label = key === "source" ? SOURCE_LABELS[value] : value;
      if (container.classList.contains("button-grid")) {
        const button = createElement("button", "grid-button", label);
        button.type = "button";
        button.dataset.key = key;
        button.dataset.value = value;
        button.addEventListener("click", () => toggleValue(key, value));
        container.append(button);
      } else {
        container.append(createCheckRow(key, value, label, countListings(key, value)));
      }
    }
  }
}

// 제조사를 고르면 그 아래에 모델 목록이 펼쳐진다
function renderMakerTree() {
  for (const maker of FILTER_CHOICES.maker) {
    const group = createElement("div", "maker-group");
    const makerRow = createCheckRow("maker", maker, maker, countListings("maker", maker));
    makerRow.classList.add("maker-row");

    const modelCounts = new Map();
    for (const listing of LISTINGS) {
      if (listing.maker === maker) modelCounts.set(listing.model, (modelCounts.get(listing.model) ?? 0) + 1);
    }
    const modelList = createElement("div", "model-list");
    modelList.dataset.maker = maker;
    for (const [model, count] of [...modelCounts.entries()].sort((first, second) => second[1] - first[1])) {
      modelList.append(createCheckRow("model", model, model, count));
    }

    group.append(makerRow, modelList);
    elements.makerTree.append(group);
  }
}

function renderRangeControls() {
  for (const amount of PRICE_STEPS) {
    addOption(elements.priceMinimum, amount, `${formatPrice(amount)}만원`);
    addOption(elements.priceMaximum, amount, `${formatPrice(amount)}만원`);
  }
  const years = [...new Set(LISTINGS.map((listing) => listing.year))].sort((first, second) => first - second);
  for (const year of years) {
    addOption(elements.yearMinimum, year, `${year}년`);
    addOption(elements.yearMaximum, year, `${year}년`);
  }

  for (const preset of PRICE_PRESETS) {
    const button = createElement("button", "grid-button", preset.label);
    button.type = "button";
    button.addEventListener("click", () => {
      const isActive = filters.priceMinimum === preset.minimum && filters.priceMaximum === preset.maximum;
      filters.priceMinimum = isActive ? null : preset.minimum;
      filters.priceMaximum = isActive ? null : preset.maximum;
      render();
    });
    elements.pricePresets.append(button);
  }

  for (const choice of MILEAGE_CHOICES) {
    const button = createElement("button", "grid-button", choice.label);
    button.type = "button";
    button.addEventListener("click", () => {
      filters.mileageMaximum = filters.mileageMaximum === choice.value ? null : choice.value;
      render();
    });
    elements.mileageButtons.append(button);
  }
}

// 화면을 filters에 맞춘다

function syncControls() {
  // 제조사를 해제하면 그 제조사의 모델도 고른 조건에서 뺀다
  for (const model of [...filters.selected.model]) {
    if (!filters.selected.maker.has(makerOfModel(model))) filters.selected.model.delete(model);
  }

  for (const checkbox of document.querySelectorAll(".check-row input[data-key]")) {
    checkbox.checked = filters.selected[checkbox.dataset.key].has(checkbox.value);
  }
  for (const button of document.querySelectorAll(".grid-button[data-key]")) {
    button.setAttribute("aria-pressed", String(filters.selected[button.dataset.key].has(button.dataset.value)));
  }
  for (const modelList of document.querySelectorAll(".model-list")) {
    const maker = modelList.dataset.maker;
    const hasSelectedModel = [...modelList.querySelectorAll("input")].some((input) => input.checked);
    modelList.hidden = !filters.selected.maker.has(maker) && !hasSelectedModel;
  }

  PRICE_PRESETS.forEach((preset, index) => {
    const isActive = filters.priceMinimum === preset.minimum && filters.priceMaximum === preset.maximum;
    elements.pricePresets.children[index].setAttribute("aria-pressed", String(isActive));
  });
  MILEAGE_CHOICES.forEach((choice, index) => {
    elements.mileageButtons.children[index].setAttribute("aria-pressed", String(filters.mileageMaximum === choice.value));
  });

  elements.priceMinimum.value = filters.priceMinimum ?? "";
  elements.priceMaximum.value = filters.priceMaximum ?? "";
  elements.yearMinimum.value = filters.yearMinimum ?? "";
  elements.yearMaximum.value = filters.yearMaximum ?? "";
  elements.priceDropOnly.checked = filters.priceDropOnly;
  elements.searchInput.value = filters.searchText;
  elements.sortSelect.value = sort;
}

function createRemovableChips(onRemove) {
  return describeFilters(filters).map((item) => {
    const chip = createElement("button", "removable-chip", item.label);
    chip.type = "button";
    chip.setAttribute("aria-label", `${item.label} 지우기`);
    chip.append(createIcon("close-icon"));
    chip.addEventListener("click", () => {
      item.remove();
      onRemove();
    });
    return chip;
  });
}

function matchingListings() {
  return LISTINGS.filter((listing) => matchesFilters(listing, filters));
}

function render() {
  syncControls();

  const listings = matchingListings().sort(SORT_COMPARATORS[sort]);
  elements.listingGrid.replaceChildren(...listings.map((listing) => createListingCard(listing)));
  elements.resultCount.textContent = formatPrice(listings.length);
  elements.emptyState.hidden = listings.length > 0;

  const chips = createRemovableChips(render);
  elements.appliedChips.replaceChildren(...chips);
  elements.appliedFilters.hidden = chips.length === 0;
}

// AI와 상담하기 팝업: 확인하면 지금 필터값을 상담 화면으로 넘긴다

function openConsultDialog() {
  const chips = describeFilters(filters).map((item) => createElement("span", "dialog-chip", item.label));
  const hasConditions = chips.length > 0;

  elements.dialogChips.replaceChildren(...chips);
  elements.dialogChips.hidden = !hasConditions;
  elements.dialogDescription.textContent = hasConditions
    ? "아래 조건을 AI 상담에 넘겨서, 그 안에서 나에게 맞는 차를 함께 찾아요."
    : "아직 고른 조건이 없어요. 전체 매물에서 상담을 시작해요.";
  elements.dialogCount.textContent = formatPrice(matchingListings().length);
  elements.consultWithoutButton.hidden = !hasConditions;
  elements.consultWithButton.textContent = hasConditions ? "이 조건으로 상담" : "상담 시작";
  elements.consultDialog.showModal();
}

// 이벤트 연결

setupHeaderSearch((text) => {
  filters.searchText = text;
  render();
});

for (const [select, key] of [
  [elements.priceMinimum, "priceMinimum"],
  [elements.priceMaximum, "priceMaximum"],
  [elements.yearMinimum, "yearMinimum"],
  [elements.yearMaximum, "yearMaximum"],
]) {
  select.addEventListener("change", () => {
    filters[key] = select.value === "" ? null : Number(select.value);
    render();
  });
}

elements.priceDropOnly.addEventListener("change", () => {
  filters.priceDropOnly = elements.priceDropOnly.checked;
  render();
});

elements.sortSelect.addEventListener("change", () => {
  sort = elements.sortSelect.value;
  render();
});

function resetFilters() {
  Object.assign(filters, createEmptyFilters());
  render();
}

elements.resetButton.addEventListener("click", resetFilters);
elements.emptyResetButton.addEventListener("click", resetFilters);

elements.consultButton.addEventListener("click", openConsultDialog);
elements.consultWithButton.addEventListener("click", () => {
  window.location.href = pageUrl("chat.html", filtersToParameters(filters));
});
elements.consultWithoutButton.addEventListener("click", () => {
  window.location.href = "survey.html";
});

// 팝업 바깥(어두운 부분)을 누르면 닫는다
elements.consultDialog.addEventListener("click", (event) => {
  if (event.target === elements.consultDialog) elements.consultDialog.close();
});

// 시작

// 모델만 넘어오면(예: 홈의 인기 모델) 그 제조사도 고른 것으로 둔다
for (const model of filters.selected.model) {
  const maker = makerOfModel(model);
  if (maker) filters.selected.maker.add(maker);
}

setupAccordion();
renderChoiceFilters();
renderMakerTree();
renderRangeControls();
render();
