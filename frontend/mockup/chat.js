const TITLE_LENGTH = 20;
const PANEL_LISTING_COUNT = 60;

const parameters = new URLSearchParams(window.location.search);
const survey = surveyFromParameters(parameters);

const FILTER_INTRO =
  "내차사기에서 고르신 조건으로 상담을 시작할게요. 이 조건에 맞는 매물을 옆에 모았어요. 예산이나 주로 누가 어디에 타는지 알려 주시면 이 안에서 맞는 차를 골라 드려요.";
const WAITING_TEXT = "생각 중";

const state = {
  sessionId: null,
  filters: filtersFromParameters(parameters),
  filtersChanged: false, // 바뀐 필터는 다음 메시지에 실어 보낸다
  recommendations: [],
  sort: "recommended",
  title: "새 상담",
  messageCount: 0,
  busy: false,
  requestId: 0, // 늦게 온 이전 매물 목록 응답은 버린다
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

function formatDate(text) {
  const date = new Date(text);
  if (date.toDateString() === new Date().toDateString()) {
    return date.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });
  }
  return `${date.getMonth() + 1}월 ${date.getDate()}일`;
}

async function renderSessionList() {
  let sessions = [];
  try {
    sessions = (await apiGet("/chat/sessions", "limit=30")).items;
  } catch {
    // 목록을 못 받아도 상담은 이어 간다
  }
  const items = [];
  if (!sessions.some((session) => session.session_id === state.sessionId)) {
    const current = createElement("span", "session-item is-active");
    current.append(createElement("span", "session-item-title", state.title), createElement("span", "session-item-date", "지금"));
    items.push(current);
  }
  for (const session of sessions) {
    const item = createElement("a", session.session_id === state.sessionId ? "session-item is-active" : "session-item");
    item.href = pageUrl("chat.html", { session: session.session_id });
    item.append(createElement("span", "session-item-title", session.title), createElement("span", "session-item-date", formatDate(session.updated_at)));
    items.push(item);
  }
  elements.sessionList.replaceChildren(...items);
}

function setTitle(title) {
  state.title = title.length > TITLE_LENGTH ? `${title.slice(0, TITLE_LENGTH)}…` : title;
  elements.sessionTitle.textContent = state.title;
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
  const message = createElement("div", `message message-${role}`, text);
  elements.chatMessages.append(message);
  elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
  return message;
}

// 에이전트 답변. 추천이면 옆 목록을 추천 매물로 바꾼다
function renderReply(reply, openRecommendations = true) {
  const message = addMessage("agent", reply.text);
  if (reply.citations?.length > 0) {
    const list = createElement("ul", "message-citations");
    for (const citation of reply.citations) {
      const item = createElement("li");
      const link = createElement("a", "", `${citation.source} · ${citation.title}`);
      link.href = citation.url;
      link.target = "_blank";
      link.rel = "noopener";
      item.append(link);
      list.append(item);
    }
    message.append(list);
  }
  if (reply.type === "recommendation") {
    state.recommendations = reply.recommendations;
    if (openRecommendations) {
      state.sort = "recommended";
      elements.sortSelect.value = state.sort;
      openPanel();
    }
  }
}

// 답을 기다리는 동안 에이전트가 지금 하는 일을 한 줄로 보여 준다
function createProgress() {
  if (state.messageCount === 0) showConversation();
  const message = createElement("div", "message-status");
  const label = createElement("span", "status-text", WAITING_TEXT);
  message.append(createIcon("icon-sparkle", "status-icon"), label);
  elements.chatMessages.append(message);
  elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
  const add = (text) => {
    label.textContent = text;
    label.classList.remove("is-changed");
    void label.offsetWidth; // 글자가 바뀔 때마다 살짝 나타나는 효과를 다시 건다
    label.classList.add("is-changed");
  };
  return { message, add };
}

// POST /chat/stream. 진행 단계를 받다가 마지막에 답을 받는다. 기다리는 동안 입력을 막는다
async function send(body) {
  state.busy = true;
  elements.sendButton.disabled = true;
  const progress = createProgress();
  const pending = progress.message;
  try {
    let response = null;
    await apiStream("/chat/stream", { session_id: state.sessionId, ...body }, (name, data) => {
      if (name === "progress") progress.add(data.text);
      else if (name === "reply") response = data;
      else if (name === "error") throw new Error(data.error.message);
    });
    if (!response) throw new Error("답변을 받지 못했어요. 다시 시도해 주세요.");
    state.sessionId = response.session.session_id;
    history.replaceState(null, "", pageUrl("chat.html", { session: state.sessionId }));
    setTitle(response.session.title);
    pending.remove();
    renderReply(response.reply);
  } catch (error) {
    if (body.filters) state.filtersChanged = true;
    pending.replaceWith(createElement("div", "message message-agent is-error", error.message));
  } finally {
    state.busy = false;
    resizeChatInput();
    renderSessionList();
  }
}

function sendMessage(text) {
  const trimmed = text.trim();
  if (!trimmed || state.busy) return;

  if (state.title === "새 상담") setTitle(trimmed);
  addMessage("user", trimmed);
  elements.chatInput.value = "";
  resizeChatInput();

  const body = { message: trimmed };
  if (state.filtersChanged) {
    body.filters = filtersToApi(state.filters);
    state.filtersChanged = false;
  }
  send(body);
}

// 설문으로 시작한 상담: 설문 요약을 맨 위에 두고 묻지 않고 바로 추천한다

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

  const body = { profile: surveyToProfile(survey) };
  if (message) body.message = message;
  if (hasFilters(state.filters)) body.filters = filtersToApi(state.filters);
  send(body);
}

// 지난 상담 열기: GET /chat/sessions/{id}

function filtersFromApi(values) {
  const filters = createEmptyFilters();
  const add = (key, items) => items?.forEach((item) => filters.selected[key].add(item));
  add("maker", values.brand);
  add("model", values.model?.map((item) => item.split(":")[1]));
  add("bodyType", values.body_type);
  add("fuel", values.fuel);
  add("accident", values.accident?.map((code) => ACCIDENT_LABELS[code]));
  add("source", values.source);
  filters.priceMinimum = values.price_min ?? null;
  filters.priceMaximum = values.price_max ?? null;
  filters.yearMinimum = values.year_min ?? null;
  filters.yearMaximum = values.year_max ?? null;
  filters.mileageMaximum = values.mileage_max ?? null;
  filters.priceDropOnly = values.price_drop ?? false;
  filters.searchText = values.q ?? "";
  return filters;
}

async function loadSession(sessionId) {
  const data = await apiGet(`/chat/sessions/${encodeURIComponent(sessionId)}`);
  state.sessionId = data.session.session_id;
  state.filters = filtersFromApi(data.filters ?? {});
  setTitle(data.session.title);
  for (const message of data.messages) {
    if (message.role === "user") addMessage("user", message.text);
    else renderReply(message, false);
  }
  state.recommendations = data.active_recommendations;
  if (state.recommendations.length > 0) openPanel();
}

function resizeChatInput() {
  const input = elements.chatInput;
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
  elements.sendButton.disabled = state.busy || input.value.trim() === "";
}

// 매물 목록: 열리면 화면이 반으로 갈라진다
//   추천순: 에이전트가 고른 추천 매물(이유 포함)
//   그 외: 지금 필터로 GET /listings

function openPanel() {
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

// 필터를 바꾸면 추천은 그 필터로 다시 받아야 하므로 일반 목록으로 바꾼다
function changeFilters() {
  state.filtersChanged = true;
  if (state.sort === "recommended") {
    state.sort = "recent";
    elements.sortSelect.value = state.sort;
  }
  openPanel();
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
          changeFilters();
        });
        return chip;
      }),
    );
  }
  elements.editFiltersLink.href = pageUrl("search.html", filtersToParameters(state.filters));
}

function createRecommendationCard(recommendation) {
  const card = createListingCard(fromApiListing(recommendation.listing), recommendation.rank);
  card.querySelector(".listing-body").append(createElement("p", "listing-reason", recommendation.reason));
  return card;
}

function showListings(cards, total, emptyText) {
  elements.listingGrid.replaceChildren(...cards);
  elements.resultCount.textContent = formatPrice(total);
  elements.openPanelLabel.textContent = `매물 ${formatPrice(total)}대 보기`;
  elements.emptyState.firstElementChild.textContent = emptyText;
  elements.emptyState.hidden = cards.length > 0;
}

async function renderListings() {
  renderFilterChips();
  const id = ++state.requestId;

  if (state.sort === "recommended") {
    showListings(state.recommendations.map(createRecommendationCard), state.recommendations.length, "아직 추천한 매물이 없어요. 원하는 차를 말씀해 주세요.");
    return;
  }

  try {
    const page = await fetchListings(state.filters, state.sort, PANEL_LISTING_COUNT);
    if (id !== state.requestId) return;
    showListings(page.items.map((listing) => createListingCard(listing)), page.total, "조건에 맞는 매물이 없어요.");
  } catch (error) {
    if (id === state.requestId) showListings([], 0, error.message);
  }
}

// 이벤트 연결

setupHeaderSearch((text) => {
  state.filters.searchText = text;
  changeFilters();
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
//   chat.html?session=<id>        지난 상담 열기

const initialSessionId = parameters.get("session");
const initialMessage = parameters.get("message");
const fromSurvey = parameters.has("survey");
const initialSort = SORT_KEYS[parameters.get("sort")] ? parameters.get("sort") : null;
const opensWithListings = !initialSessionId && !fromSurvey && (hasFilters(state.filters) || initialSort !== null);

elements.menuChat.setAttribute("aria-current", "page");
elements.sessionTitle.textContent = state.title;

async function start() {
  // 모델 필터를 API 값(제조사:모델)으로 바꾸려면 모델 목록이 필요하다
  await loadFacets().catch(() => null);

  if (initialSessionId) {
    try {
      await loadSession(initialSessionId);
    } catch (error) {
      addMessage("agent", error.message);
    }
    renderSessionList();
    return;
  }

  renderSessionList();
  if (fromSurvey) {
    startWithSurvey(initialMessage);
    return;
  }
  if (opensWithListings) {
    const filterLabels = describeFilters(state.filters).map((item) => item.label);
    setTitle(filterLabels.length > 0 ? filterLabels.join(" · ") : "전체 매물");
    state.sort = initialSort ?? "recent";
    state.filtersChanged = true;
    elements.sortSelect.value = state.sort;
    addMessage("agent", FILTER_INTRO);
    openPanel();
  }
  if (initialMessage) sendMessage(initialMessage);
  else if (!opensWithListings) elements.chatInput.focus();
}

start();
