const BUDGET_STEPS = [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000];
const BODY_TYPES = ["경차", "준중형", "중형", "대형", "SUV", "RV"];
const ROW_LISTING_COUNT = 12;
const POPULAR_MODEL_COUNT = 10;

const MODEL_TAB_GROUPS = {
  전체: null,
  "경차·준중형": ["경차", "준중형"],
  "중형·대형": ["중형", "대형"],
  "SUV·RV": ["SUV", "RV"],
};

const AGENT_SUGGESTIONS = [
  "첫 차 사려는데 뭐가 좋을지 모르겠어",
  "아이 둘이랑 주말에 장거리 다닐 차 찾아",
  "월 실수령 300인데 얼마짜리 차가 괜찮아?",
];

const BUDGET_AGENT_MESSAGE = "예산을 얼마로 잡아야 할지 모르겠어";

const THEMES = [
  { label: "무사고", icon: "icon-shield", parameters: { accident: "무사고" } },
  { label: "가격 내린 차", icon: "icon-price-down", parameters: { priceDrop: "1" } },
  { label: "1만km 이하", icon: "icon-gauge", parameters: { mileageMaximum: 10000 } },
  { label: "1년 이내 신차급", icon: "icon-sparkle", parameters: { yearMinimum: LATEST_MODEL_YEAR } },
  { label: "전기차", icon: "icon-bolt", parameters: { fuel: "전기" } },
  { label: "하이브리드", icon: "icon-leaf", parameters: { fuel: "하이브리드" } },
  { label: "가족용 SUV·RV", icon: "icon-family", parameters: { bodyType: "SUV,RV" } },
  { label: "첫 차 추천받기", icon: "icon-chat", parameters: { message: "첫 차 사려는데 뭐가 좋을지 모르겠어" }, isAgent: true },
];

const heroState = {
  activeTab: "model",
  maker: "",
  model: "",
  budgetMinimum: null,
  budgetMaximum: null,
  bodyTypes: new Set(),
};

const elements = {
  totalCount: document.getElementById("total-count"),
  searchTabs: document.querySelectorAll(".search-tab"),
  searchPanels: document.querySelectorAll(".search-panel"),
  makerSelect: document.getElementById("maker-select"),
  modelSelect: document.getElementById("model-select"),
  budgetMinimum: document.getElementById("budget-minimum"),
  budgetMaximum: document.getElementById("budget-maximum"),
  bodyTypeChips: document.getElementById("body-type-chips"),
  heroSearchButton: document.getElementById("hero-search-button"),
  heroSearchCount: document.getElementById("hero-search-count"),
  budgetHint: document.getElementById("budget-hint"),
  budgetAgentLink: document.getElementById("budget-agent-link"),
  agentForm: document.getElementById("agent-form"),
  agentInput: document.getElementById("agent-input"),
  agentSuggestions: document.getElementById("agent-suggestions"),
  themeList: document.getElementById("theme-list"),
  newListings: document.getElementById("new-listings"),
  priceDropListings: document.getElementById("price-drop-listings"),
  modelTabs: document.getElementById("model-tabs"),
  modelGrid: document.getElementById("model-grid"),
  reviewGrid: document.getElementById("review-grid"),
};

function goTo(url) {
  window.location.href = url;
}

// 고른 조건은 내차사기(매물 목록)로, 추천 상담은 설문을 거쳐 AI 상담으로, 후기 질문은 바로 AI 상담으로 넘긴다
function searchPageUrl(parameters) {
  return pageUrl("search.html", parameters);
}

function surveyPageUrl(parameters) {
  return pageUrl("survey.html", parameters);
}

function chatPageUrl(parameters) {
  return pageUrl("chat.html", parameters);
}

function addOption(select, value, label) {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = label;
  select.append(option);
}

// 상단 검색 카드

function fillMakerOptions() {
  const makers = [...new Set(LISTINGS.map((listing) => listing.maker))];
  for (const maker of makers) addOption(elements.makerSelect, maker, maker);
}

function fillModelOptions() {
  elements.modelSelect.replaceChildren();
  addOption(elements.modelSelect, "", "모델 전체");
  const models = [
    ...new Set(
      LISTINGS.filter((listing) => !heroState.maker || listing.maker === heroState.maker).map((listing) => listing.model),
    ),
  ].sort((first, second) => first.localeCompare(second, "ko"));
  for (const model of models) addOption(elements.modelSelect, model, model);
}

function fillBudgetOptions() {
  for (const amount of BUDGET_STEPS) {
    addOption(elements.budgetMinimum, amount, `${formatPrice(amount)}만원`);
    addOption(elements.budgetMaximum, amount, `${formatPrice(amount)}만원`);
  }
}

function renderBodyTypeChips() {
  for (const bodyType of BODY_TYPES) {
    const chip = createElement("button", "chip", bodyType);
    chip.type = "button";
    chip.setAttribute("aria-pressed", "false");
    chip.addEventListener("click", () => {
      const isSelected = !heroState.bodyTypes.has(bodyType);
      if (isSelected) heroState.bodyTypes.add(bodyType);
      else heroState.bodyTypes.delete(bodyType);
      chip.setAttribute("aria-pressed", String(isSelected));
      updateHeroCount();
    });
    elements.bodyTypeChips.append(chip);
  }
}

function selectTab(tabName) {
  heroState.activeTab = tabName;
  for (const tab of elements.searchTabs) tab.setAttribute("aria-selected", String(tab.dataset.tab === tabName));
  for (const panel of elements.searchPanels) panel.hidden = panel.dataset.panel !== tabName;
  elements.budgetHint.hidden = tabName !== "budget";
  updateHeroCount();
}

function heroMatches(listing) {
  if (heroState.activeTab === "model") {
    if (heroState.maker && listing.maker !== heroState.maker) return false;
    if (heroState.model && listing.model !== heroState.model) return false;
  }
  if (heroState.activeTab === "budget") {
    if (heroState.budgetMinimum !== null && listing.price < heroState.budgetMinimum) return false;
    if (heroState.budgetMaximum !== null && listing.price > heroState.budgetMaximum) return false;
  }
  if (heroState.activeTab === "bodyType") {
    if (heroState.bodyTypes.size > 0 && !heroState.bodyTypes.has(listing.bodyType)) return false;
  }
  return true;
}

function heroParameters() {
  if (heroState.activeTab === "model") return { maker: heroState.maker, model: heroState.model };
  if (heroState.activeTab === "budget") {
    return { priceMinimum: heroState.budgetMinimum, priceMaximum: heroState.budgetMaximum };
  }
  return { bodyType: [...heroState.bodyTypes].join(",") };
}

function updateHeroCount() {
  const count = LISTINGS.filter(heroMatches).length;
  elements.heroSearchCount.textContent = formatPrice(count);
  elements.heroSearchButton.disabled = count === 0;
}

function readSelectNumber(select) {
  return select.value === "" ? null : Number(select.value);
}

// AI 상담 카드

function renderAgentSuggestions() {
  for (const suggestion of AGENT_SUGGESTIONS) {
    const chip = createElement("button", "agent-suggestion", suggestion);
    chip.type = "button";
    chip.addEventListener("click", () => goTo(surveyPageUrl({ message: suggestion })));
    elements.agentSuggestions.append(chip);
  }
}

// 테마

function renderThemes() {
  for (const theme of THEMES) {
    const item = createElement("a", theme.isAgent ? "theme-item theme-item-agent" : "theme-item");
    item.href = theme.isAgent ? surveyPageUrl(theme.parameters) : searchPageUrl(theme.parameters);
    const icon = createElement("span", "theme-icon");
    icon.append(createIcon(theme.icon));
    item.append(icon, createElement("span", "theme-label", theme.label));
    elements.themeList.append(item);
  }
}

// 매물 가로 목록

function renderCardRow(container, listings) {
  container.replaceChildren(...listings.map(createListingCard));
}

function renderScrollButtons() {
  for (const group of document.querySelectorAll(".scroll-buttons")) {
    const row = document.getElementById(group.dataset.target);
    for (const [direction, symbolId, label] of [
      [-1, "chevron-left", "이전"],
      [1, "chevron-right", "다음"],
    ]) {
      const button = createElement("button", "scroll-button");
      button.type = "button";
      button.setAttribute("aria-label", label);
      button.append(createIcon(symbolId));
      button.addEventListener("click", () => {
        row.scrollBy({ left: direction * row.clientWidth, behavior: "smooth" });
      });
      group.append(button);
    }
  }
}

// 인기 모델

function summarizeModels() {
  const groups = new Map();
  for (const listing of LISTINGS) {
    const key = `${listing.maker} ${listing.model}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(listing);
  }

  return [...groups.values()]
    .map((listings) => {
      const prices = listings.map((listing) => listing.price);
      const years = listings.map((listing) => listing.year);
      const averagePrice = prices.reduce((total, price) => total + price, 0) / prices.length;
      return {
        maker: listings[0].maker,
        model: listings[0].model,
        bodyType: listings[0].bodyType,
        color: listings[0].color,
        count: listings.length,
        yearMinimum: Math.min(...years),
        yearMaximum: Math.max(...years),
        averagePrice: Math.round(averagePrice / 10) * 10,
      };
    })
    .sort((first, second) => second.count - first.count || second.averagePrice - first.averagePrice);
}

function renderModelTabs(modelSummaries) {
  for (const tabName of Object.keys(MODEL_TAB_GROUPS)) {
    const tab = createElement("button", "model-tab", tabName);
    tab.type = "button";
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-selected", String(tabName === "전체"));
    tab.addEventListener("click", () => {
      for (const otherTab of elements.modelTabs.children) otherTab.setAttribute("aria-selected", "false");
      tab.setAttribute("aria-selected", "true");
      renderModelGrid(modelSummaries, MODEL_TAB_GROUPS[tabName]);
    });
    elements.modelTabs.append(tab);
  }
}

function renderModelGrid(modelSummaries, bodyTypes) {
  const visibleModels = modelSummaries
    .filter((summary) => !bodyTypes || bodyTypes.includes(summary.bodyType))
    .slice(0, POPULAR_MODEL_COUNT);

  const cards = visibleModels.map((summary, index) => {
    const card = createElement("a", "model-card");
    card.href = searchPageUrl({ model: summary.model });

    const image = createElement("div", "model-image");
    image.append(createCarImage(summary.color, "model-car"));

    const yearRange =
      summary.yearMinimum === summary.yearMaximum
        ? `${summary.yearMinimum}년`
        : `${summary.yearMinimum}~${summary.yearMaximum}년`;

    card.append(
      createElement("span", "model-rank", String(index + 1)),
      image,
      createElement("p", "model-name", `${summary.maker} ${summary.model}`),
      createElement("p", "model-summary", `${yearRange} · 평균 ${formatPrice(summary.averagePrice)}만원`),
      createElement("p", "model-count", `매물 ${summary.count}대`),
    );
    return card;
  });
  elements.modelGrid.replaceChildren(...cards);
}

// 타 본 사람들 이야기

function renderReviews() {
  for (const review of REVIEWS) {
    const card = createElement("article", "review-card");
    const askButton = createElement("a", "review-ask", "AI에게 더 물어보기");
    askButton.href = chatPageUrl({ message: `${review.model} 실제로 타 보면 어때?` });

    const footer = createElement("div", "review-footer");
    footer.append(createElement("span", "review-source", review.source), askButton);

    card.append(createElement("h3", "review-model", review.model), createElement("p", "review-text", review.text), footer);
    elements.reviewGrid.append(card);
  }
}

// 이벤트 연결

setupHeaderSearch();

for (const tab of elements.searchTabs) {
  tab.addEventListener("click", () => selectTab(tab.dataset.tab));
}

elements.makerSelect.addEventListener("change", () => {
  heroState.maker = elements.makerSelect.value;
  heroState.model = "";
  fillModelOptions();
  updateHeroCount();
});

elements.modelSelect.addEventListener("change", () => {
  heroState.model = elements.modelSelect.value;
  updateHeroCount();
});

elements.budgetMinimum.addEventListener("change", () => {
  heroState.budgetMinimum = readSelectNumber(elements.budgetMinimum);
  updateHeroCount();
});

elements.budgetMaximum.addEventListener("change", () => {
  heroState.budgetMaximum = readSelectNumber(elements.budgetMaximum);
  updateHeroCount();
});

elements.heroSearchButton.addEventListener("click", () => goTo(searchPageUrl(heroParameters())));

elements.budgetAgentLink.href = surveyPageUrl({ message: BUDGET_AGENT_MESSAGE });

elements.agentForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = elements.agentInput.value.trim();
  goTo(surveyPageUrl(message ? { message } : {}));
});

// 시작

elements.totalCount.textContent = formatPrice(LISTINGS.length);
fillMakerOptions();
fillModelOptions();
fillBudgetOptions();
renderBodyTypeChips();
updateHeroCount();
renderAgentSuggestions();
renderThemes();

renderCardRow(
  elements.newListings,
  [...LISTINGS].sort((first, second) => first.daysListed - second.daysListed).slice(0, ROW_LISTING_COUNT),
);
renderCardRow(
  elements.priceDropListings,
  LISTINGS.filter((listing) => listing.previousPrice)
    .sort((first, second) => second.previousPrice - second.price - (first.previousPrice - first.price))
    .slice(0, ROW_LISTING_COUNT),
);
renderScrollButtons();

const modelSummaries = summarizeModels();
renderModelTabs(modelSummaries);
renderModelGrid(modelSummaries, null);
renderReviews();
