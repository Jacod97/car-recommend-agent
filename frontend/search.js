const PAGE_SIZE = 40;

// 홈이나 다른 화면에서 넘어오면 그 조건으로 시작한다
const parameters = new URLSearchParams(window.location.search);
const filters = filtersFromParameters(parameters);
let sort = SORT_KEYS[parameters.get("sort")] ? parameters.get("sort") : "recent";
let panel = null; // 왼쪽 필터 (filter-panel.js)
let total = 0;
let shownCount = 0;
let requestId = 0; // 늦게 온 이전 응답은 버린다

const elements = {
  searchInput: document.getElementById("search-input"),
  filterSidebar: document.getElementById("filter-sidebar"),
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

const moreButton = createElement("button", "outline-button more-button", "더 보기");
moreButton.type = "button";
moreButton.hidden = true;
elements.listingGrid.after(moreButton);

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

function showError(message) {
  elements.listingGrid.replaceChildren(createElement("p", "load-error", message));
  elements.resultCount.textContent = "-";
  elements.emptyState.hidden = true;
  moreButton.hidden = true;
}

// offset 0이면 목록을 새로 그리고, 아니면 뒤에 붙인다
async function loadPage(offset) {
  const id = ++requestId;
  let page;
  try {
    page = await fetchListings(filters, sort, PAGE_SIZE, offset);
  } catch (error) {
    if (id === requestId) showError(error.message);
    return;
  }
  if (id !== requestId) return;

  total = page.total;
  shownCount = offset + page.items.length;
  const cards = page.items.map((listing) => createListingCard(listing));
  if (offset === 0) elements.listingGrid.replaceChildren(...cards);
  else elements.listingGrid.append(...cards);
  elements.resultCount.textContent = formatPrice(total);
  elements.emptyState.hidden = total > 0;
  moreButton.hidden = shownCount >= total;
}

function render() {
  panel?.sync();
  elements.searchInput.value = filters.searchText;
  elements.sortSelect.value = sort;

  const chips = createRemovableChips(render);
  elements.appliedChips.replaceChildren(...chips);
  elements.appliedFilters.hidden = chips.length === 0;

  loadPage(0);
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
  elements.dialogCount.textContent = formatPrice(total);
  elements.consultWithoutButton.hidden = !hasConditions;
  elements.consultWithButton.textContent = hasConditions ? "이 조건으로 상담" : "상담 시작";
  elements.consultDialog.showModal();
}

// 이벤트 연결

setupHeaderSearch((text) => {
  filters.searchText = text;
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

moreButton.addEventListener("click", () => loadPage(shownCount));

// 시작: 필터 선택지를 받아 온 뒤 그린다

loadFacets()
  .then(({ facets }) => {
    // 모델만 넘어오면(예: 홈의 인기 모델) 그 제조사도 고른 것으로 둔다
    for (const model of filters.selected.model) {
      const maker = makerOfModel(model);
      if (maker) filters.selected.maker.add(maker);
    }
    panel = createFilterPanel(elements.filterSidebar, filters, facets, render);
    render();
  })
  .catch((error) => showError(error.message));
