const TOP_RANK_COUNT = 5;
const TITLE_LENGTH = 20;
const ACCIDENT_ORDER = { 무사고: 0, 단순교환: 1, 사고: 2 };

const parameters = new URLSearchParams(window.location.search);
const sampleSession = SAMPLE_SESSIONS.find((session) => session.id === parameters.get("session"));
const survey = surveyFromParameters(sampleSession ? new URLSearchParams() : parameters);

// 희망 가격을 넘는 매물. 목업은 뒤로 미루기만 하고, 실제로는 점수 계산에서 넘은 만큼 깎는다
function isOverPrice(listing) {
  return survey.price !== null && listing.price > survey.price;
}

// 설문 범위: 희망 가격의 1.2배까지, 고른 차종만
function matchesSurvey(listing) {
  if (survey.price !== null && listing.price > survey.price * PRICE_SEARCH_RATIO) return false;
  if (survey.carTypes.size === 0) return true;
  return [...survey.carTypes].some((type) => SURVEY_CAR_TYPES[type].includes(listing.bodyType));
}

const SORT_COMPARATORS = {
  // 목업용 추천순. 에이전트가 연결되기 전까지 희망 가격 이하, 무사고, 짧은 주행거리 순으로 둔다
  recommended: (first, second) =>
    isOverPrice(first) - isOverPrice(second) ||
    ACCIDENT_ORDER[first.accident] - ACCIDENT_ORDER[second.accident] ||
    first.mileage - second.mileage,
  recent: (first, second) => first.daysListed - second.daysListed,
  priceAscending: (first, second) => first.price - second.price,
  priceDescending: (first, second) => second.price - first.price,
  yearDescending: (first, second) => second.year - first.year || first.mileage - second.mileage,
  mileageAscending: (first, second) => first.mileage - second.mileage,
};

const FIRST_REPLY =
  "목업 화면이라 아직 에이전트가 연결되지 않았어요. 예시로 매물 목록을 옆에 열어 둘게요. 연결되면 대화 내용으로 니즈를 정리해서 이 목록의 순위를 다시 매겨요.";
const NEXT_REPLY = "목업 화면이라 아직 답변이 연결되지 않았어요. 연결되면 이 내용을 반영해서 옆 목록의 순위가 바뀌어요.";
const FILTER_INTRO =
  "내차사기에서 고르신 조건으로 상담을 시작할게요. 이 조건에 맞는 매물을 옆에 모았어요. 예산이나 주로 누가 어디에 타는지 알려 주시면 이 안에서 맞는 차를 골라 드려요.";

const state = {
  filters: filtersFromParameters(sampleSession ? new URLSearchParams(sampleSession.parameters) : parameters),
  sort: "recommended",
  title: sampleSession?.title ?? "새 상담",
  messageCount: 0,
  hasShownListings: false,
};

const elements = {
  menuChat: document.getElementById("menu-chat"),
  sessionList: document.getElementById("session-list"),
  workspaceMain: document.getElementById("workspace-main"),
  chatColumn: document.getElementById("chat-column"),
  sessionTitle: document.getElementById("session-title"),
  openPanelButton: document.getElementById("open-panel-button"),
  openPanelLabel: document.getElementById("open-panel-label"),
  chatEmpty: document.getElementById("chat-empty"),
  chatMessages: document.getElementById("chat-messages"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  sendButton: document.getElementById("send-button"),
  chatSuggestions: document.getElementById("chat-suggestions"),
  listingPanel: document.getElementById("listing-panel"),
  resultCount: document.getElementById("result-count"),
  sortSelect: document.getElementById("sort-select"),
  closePanelButton: document.getElementById("close-panel-button"),
  filterChips: document.getElementById("filter-chips"),
  editFiltersLink: document.getElementById("edit-filters-link"),
  listingGrid: document.getElementById("listing-grid"),
  emptyState: document.getElementById("empty-state"),
};

// 세션 목록 (클로드 웹의 대화 목록처럼)

function renderSessionList() {
  const items = [];
  if (!sampleSession) {
    const current = createElement("span", "session-item is-active");
    current.append(createElement("span", "session-item-title", state.title), createElement("span", "session-item-date", "지금"));
    items.push(current);
  }
  for (const session of SAMPLE_SESSIONS) {
    const item = createElement("a", session === sampleSession ? "session-item is-active" : "session-item");
    item.href = pageUrl("chat.html", { session: session.id });
    item.append(createElement("span", "session-item-title", session.title), createElement("span", "session-item-date", session.date));
    items.push(item);
  }
  elements.sessionList.replaceChildren(...items);
}

function setTitle(title) {
  state.title = title.length > TITLE_LENGTH ? `${title.slice(0, TITLE_LENGTH)}…` : title;
  elements.sessionTitle.textContent = state.title;
  renderSessionList();
}

// 채팅

function showConversation() {
  elements.chatColumn.classList.remove("is-empty");
  elements.chatEmpty.hidden = true;
  elements.chatMessages.hidden = false;
  elements.chatSuggestions.hidden = true;
}

function addMessage(role, text) {
  if (state.messageCount === 0) showConversation();
  state.messageCount += 1;
  elements.chatMessages.append(createElement("div", `message message-${role}`, text));
  elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
}

function sendMessage(text) {
  const trimmed = text.trim();
  if (!trimmed) return;

  if (state.title === "새 상담") setTitle(trimmed);
  addMessage("user", trimmed);
  elements.chatInput.value = "";
  resizeChatInput();

  setTimeout(() => {
    if (state.hasShownListings) {
      addMessage("agent", NEXT_REPLY);
    } else {
      addMessage("agent", FIRST_REPLY);
      openPanel();
    }
  }, 600);
}

// 설문으로 시작한 상담: 설문 요약을 맨 위에 두고 바로 추천한다

function surveyReply(hasAnswers) {
  if (!hasAnswers) {
    return "(예시 답변) 설문을 건너뛰셔서 조건 없이 시세보다 싼 매물 위주로 골랐어요. 원하는 가격이나 차종을 말씀해 주시면 좁혀 드려요.";
  }
  const parts = ["(예시 답변) 설문 내용으로 바로 추천했어요."];
  if (survey.price !== null) {
    const limit = formatPrice(Math.round(survey.price * PRICE_SEARCH_RATIO));
    parts.push(`${formatPrice(survey.price)}만원을 기준으로 ${limit}만원까지 찾았고, 희망 가격을 넘는 매물은 다른 점이 아주 좋을 때만 위로 올렸어요.`);
  }
  if (survey.salary !== null || survey.fixedExpense !== null || survey.cash !== null) {
    parts.push("재무 정보로 계산한 가격 상한을 넘는 매물에는 \"소득 대비 무리\"를 표시해요.");
  }
  parts.push("마음에 안 드는 점을 말씀해 주시면 다시 골라 드려요.");
  return parts.join(" ");
}

function startWithSurvey(message) {
  const labels = describeSurvey(survey);
  if (labels.length > 0) {
    showConversation();
    const summary = createElement("div", "survey-summary");
    summary.append(createElement("span", "survey-summary-title", "설문"), ...labels.map((label) => createElement("span", "survey-summary-chip", label)));
    const edit = createElement("a", "survey-summary-edit", "설문 수정");
    edit.href = pageUrl("survey.html", { ...surveyToParameters(survey), message });
    summary.append(edit);
    elements.chatMessages.append(summary);
  }
  setTitle(message ?? (labels.length > 0 ? labels.join(" · ") : "추천 상담"));
  if (message) addMessage("user", message);
  setTimeout(() => {
    addMessage("agent", surveyReply(labels.length > 0));
    openPanel();
  }, 600);
}

function resizeChatInput() {
  const input = elements.chatInput;
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
  elements.sendButton.disabled = input.value.trim() === "";
}

// 매물 목록: 열리면 화면이 반으로 갈라진다

function openPanel() {
  state.hasShownListings = true;
  elements.listingPanel.hidden = false;
  elements.workspaceMain.classList.add("is-split");
  elements.openPanelButton.hidden = true;
  renderListings();
}

function closePanel() {
  elements.listingPanel.hidden = true;
  elements.workspaceMain.classList.remove("is-split");
  elements.openPanelButton.hidden = false;
}

function renderFilterChips() {
  const items = describeFilters(state.filters);
  if (items.length === 0) {
    const emptyLabel = describeSurvey(survey).length > 0 ? "조건 없음 · 설문 기준으로 고른 매물" : "조건 없음 · 전체 매물";
    elements.filterChips.replaceChildren(createElement("span", "filter-chips-empty", emptyLabel));
  } else {
    elements.filterChips.replaceChildren(
      ...items.map((item) => {
        const chip = createElement("button", "removable-chip", item.label);
        chip.type = "button";
        chip.setAttribute("aria-label", `${item.label} 지우기`);
        chip.append(createIcon("close-icon"));
        chip.addEventListener("click", () => {
          item.remove();
          renderListings();
        });
        return chip;
      }),
    );
  }
  elements.editFiltersLink.href = pageUrl("search.html", filtersToParameters(state.filters));
}

function renderListings() {
  const listings = LISTINGS.filter((listing) => matchesFilters(listing, state.filters) && matchesSurvey(listing)).sort(
    SORT_COMPARATORS[state.sort],
  );
  const showRank = state.sort === "recommended";
  elements.listingGrid.replaceChildren(
    ...listings.map((listing, index) => createListingCard(listing, showRank && index < TOP_RANK_COUNT ? index + 1 : undefined)),
  );
  elements.resultCount.textContent = formatPrice(listings.length);
  elements.openPanelLabel.textContent = `매물 ${formatPrice(listings.length)}대 보기`;
  elements.emptyState.hidden = listings.length > 0;
  renderFilterChips();
}

// 이벤트 연결

setupHeaderSearch((text) => {
  state.filters.searchText = text;
  openPanel();
});

elements.chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(elements.chatInput.value);
});

elements.chatInput.addEventListener("input", resizeChatInput);

elements.chatInput.addEventListener("keydown", (event) => {
  if (!isSubmitKey(event)) return;
  event.preventDefault();
  elements.chatForm.requestSubmit();
});

for (const suggestion of elements.chatSuggestions.querySelectorAll(".suggestion")) {
  suggestion.addEventListener("click", () => sendMessage(suggestion.textContent));
}

elements.sortSelect.addEventListener("change", () => {
  state.sort = elements.sortSelect.value;
  renderListings();
});

elements.closePanelButton.addEventListener("click", closePanel);
elements.openPanelButton.addEventListener("click", openPanel);

// 시작
//   chat.html?survey=done&...     설문을 마치고 온 새 상담. 설문 요약 + 바로 추천
//   chat.html?survey=skip         설문을 건너뛴 새 상담. 조건 없이 추천
//   chat.html                     새 상담. 채팅만 보임
//   chat.html?message=...         새 상담을 그 메시지로 시작
//   chat.html?bodyType=SUV&...    내차사기의 "AI와 상담하기"에서 조건을 넘겨받음. 처음부터 갈라진 화면
//   chat.html?session=family-suv  예시 세션 열기

const initialMessage = sampleSession ? null : parameters.get("message");
const fromSurvey = !sampleSession && parameters.has("survey");
const initialSort = SORT_COMPARATORS[parameters.get("sort")] ? parameters.get("sort") : null;
const opensWithListings = !sampleSession && !fromSurvey && (hasFilters(state.filters) || initialSort !== null);

elements.menuChat.setAttribute("aria-current", "page");
elements.sessionTitle.textContent = state.title;
renderSessionList();

if (sampleSession) {
  for (const message of sampleSession.messages) addMessage(message.role, message.text);
  openPanel();
} else if (fromSurvey) {
  startWithSurvey(initialMessage);
} else if (opensWithListings) {
  const filterLabels = describeFilters(state.filters).map((item) => item.label);
  setTitle(filterLabels.length > 0 ? filterLabels.join(" · ") : "전체 매물");
  state.sort = initialSort ?? "recent";
  elements.sortSelect.value = state.sort;
  addMessage("agent", FILTER_INTRO);
  openPanel();
}

if (initialMessage && !fromSurvey) sendMessage(initialMessage);
else if (!sampleSession && !opensWithListings) elements.chatInput.focus();
