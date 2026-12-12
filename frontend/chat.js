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
  filterRecommendations: false, // "추천 안에서 보기": 받아 둔 추천을 지금 필터로만 거른다. 새 추천이 오면 푼다
  facets: null, // 필터 선택지 (GET /listings?include_facets=true)
  draft: null, // 필터 서랍에서 고치는 중인 필터
  drawerPanel: null,
  pendingFilters: null, // 팝업에서 쓸 곳을 고르기 전의 새 필터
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
  editFiltersButton: document.getElementById("edit-filters-button"),
  filterDrawer: document.getElementById("filter-drawer"),
  drawerFilters: document.getElementById("drawer-filters"),
  closeDrawerButton: document.getElementById("close-drawer-button"),
  drawerResetButton: document.getElementById("drawer-reset-button"),
  drawerApplyButton: document.getElementById("drawer-apply-button"),
  applyDialog: document.getElementById("apply-dialog"),
  applyDialogChips: document.getElementById("apply-dialog-chips"),
  applyWithinButton: document.getElementById("apply-within-button"),
  applyRecommendButton: document.getElementById("apply-recommend-button"),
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

// 예산 계산식: 처음 예산을 정한 답변에 한 번 붙는다(budget_notice). 수식은 MathML로 그려 기호가 깨지지 않게 한다

const MATH_NAMESPACE = "http://www.w3.org/1998/Math/MathML";

function mathElement(tag, ...children) {
  const element = document.createElementNS(MATH_NAMESPACE, tag);
  element.append(...children);
  return element;
}

const formatNumber = (value) => Number(value).toLocaleString("ko-KR", { maximumFractionDigits: 2 });
const mn = (value) => mathElement("mn", formatNumber(value));
const mo = (symbol) => mathElement("mo", symbol);
// 괄호가 옆 분수 높이만큼 늘어나지 않게 감싼 것 안에서만 쓴다
const parenthesized = (...children) => {
  const [open, close] = [mo("("), mo(")")];
  open.setAttribute("stretchy", "false");
  close.setAttribute("stretchy", "false");
  return mrow(open, ...children, close);
};
const mi = (name) => mathElement("mi", name);
const mrow = (...children) => mathElement("mrow", ...children);
const fraction = (numerator, denominator) => mathElement("mfrac", mrow(...numerator), mrow(...denominator));

function formula(...children) {
  const element = mathElement("math", mrow(...children));
  element.setAttribute("display", "inline");
  return element;
}

function formulaStep(label, hint, expression, result, approximate = false) {
  const step = createElement("div", "formula-step");
  const title = createElement("p", "formula-label", label);
  if (hint) title.append(createElement("span", "formula-hint", hint));
  const line = createElement("p", "formula-line");
  line.append(formula(...expression, mo(approximate ? "≈" : "="), mn(result)), createElement("span", "formula-unit", "만원"));
  step.append(title, line);
  return step;
}

function createBudgetNotice(notice) {
  const { inputs, values } = notice;
  const box = createElement("section", "budget-notice");
  box.setAttribute("aria-label", "예산 계산");
  box.append(createElement("p", "budget-notice-title", "예산 계산"), createElement("p", "budget-notice-summary", notice.summary));

  const steps = createElement("div", "formula-steps");
  const monthlyRate = fraction([mn(inputs.loan_rate)], [mn(12)]);
  const annuity = fraction(
    [mn(1), mo("−"), mathElement("msup", parenthesized(mn(1), mo("+"), mi("r")), mrow(mo("−"), mn(inputs.loan_months)))],
    [mi("r")],
  );
  const canLoan = values.burden_line > inputs.maintenance_monthly;
  steps.append(
    formulaStep("월 실수령", "연봉에서 세금·보험료를 뺀 월급", [fraction([mn(inputs.annual_salary), mo("×"), mn(inputs.take_home_ratio)], [mn(12)])], values.take_home_monthly),
    formulaStep("월 여유", "실수령 − 고정 지출", [mn(values.take_home_monthly), mo("−"), mn(inputs.fixed_expense_monthly)], values.monthly_room),
    formulaStep("차에 쓸 월 한도", "할부 + 유지비", [mn(values.monthly_room), mo("×"), mn(inputs.car_budget_ratio)], values.burden_line),
    canLoan
      ? formulaStep(
          "할부 가능 금액",
          `월 한도에서 유지비 ${formatNumber(inputs.maintenance_monthly)}만원을 빼고 ${inputs.loan_months}개월 할부`,
          [parenthesized(mn(values.burden_line), mo("−"), mn(inputs.maintenance_monthly)), mo("×"), annuity],
          values.loan,
          true,
        )
      : formulaStep("할부 가능 금액", "유지비만으로 월 한도를 넘음", [mn(values.burden_line), mo("−"), mn(inputs.maintenance_monthly), mo("<"), mn(0)], 0),
    formulaStep(
      "무리 없는 최대 차값",
      "현금을 더하고 이전·등록비를 뺀 차값",
      [fraction([mn(values.loan), mo("+"), mn(inputs.cash)], [mn(1 + inputs.transfer_cost_ratio)])],
      values.price_at_line,
      true,
    ),
  );
  box.append(steps);

  const rate = createElement("p", "budget-notice-foot");
  rate.append(formula(mi("r"), mo("="), monthlyRate), ` 연 ${formatNumber(inputs.loan_rate * 100)}% 월 이율 · 유지비는 보험·유류·정비`);
  box.append(rate);
  if (notice.note) box.append(createElement("p", "budget-notice-note", notice.note));
  return box;
}

// 에이전트 답변. 추천이면 옆 목록을 추천 매물로 바꾼다
function renderReply(reply, openRecommendations = true) {
  if (reply.budget_notice) {
    if (state.messageCount === 0) showConversation();
    elements.chatMessages.append(createBudgetNotice(reply.budget_notice));
  }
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
    state.filterRecommendations = false;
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

// 바뀐 필터를 반영한다. 받아 둔 추천이 있으면 다시 추천받을지, 추천 안에서 거를지 팝업으로 묻는다
function commitFilters(next) {
  if (sameFilters(next, state.filters)) return;
  if (state.recommendations.length === 0 || state.busy) {
    state.filters = next;
    changeFilters();
    return;
  }
  state.pendingFilters = next;
  const labels = describeFilters(next).map((item) => item.label);
  elements.applyDialogChips.replaceChildren(
    ...(labels.length > 0 ? labels : ["조건 없음"]).map((label) => createElement("span", "dialog-chip", label)),
  );
  elements.applyDialog.showModal();
}

// 다시 추천: 바꾼 조건만 보낸다(메시지 없이)
function recommendWithFilters() {
  state.filters = state.pendingFilters;
  state.pendingFilters = null;
  state.filtersChanged = false;
  elements.applyDialog.close();

  const labels = describeFilters(state.filters).map((item) => item.label);
  const line = createElement("div", "message-filters");
  line.append(createIcon("filter-icon"), (labels.length > 0 ? labels : ["조건 없음"]).join(" · "));
  if (state.messageCount === 0) showConversation();
  elements.chatMessages.append(line);
  renderListings();
  send({ filters: filtersToApi(state.filters) });
}

// 추천 안에서 보기: 에이전트에는 다음 메시지 때 알린다
function filterWithinRecommendations() {
  state.filters = state.pendingFilters;
  state.pendingFilters = null;
  state.filtersChanged = true;
  state.filterRecommendations = true;
  state.sort = "recommended";
  elements.sortSelect.value = state.sort;
  elements.applyDialog.close();
  openPanel();
}

function openDrawer() {
  if (!state.facets) return;
  state.draft = cloneFilters(state.filters);
  state.drawerPanel = createFilterPanel(elements.drawerFilters, state.draft, state.facets, () => {});
  elements.filterDrawer.hidden = false;
}

function closeDrawer() {
  elements.filterDrawer.hidden = true;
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
          // 지금 필터를 복사해 그 조건만 지운 뒤 반영한다
          const next = cloneFilters(state.filters);
          describeFilters(next).find((candidate) => candidate.label === item.label)?.remove();
          commitFilters(next);
        });
        return chip;
      }),
    );
  }
}

// 추천 매물이 사용자가 정한 기준을 넘은 항목 (exceeds). 숫자 기준은 딱 자르지 않아서 조금 넘는 좋은 매물도 추천한다
function exceedLabel(item, listing) {
  if (item.kind === "budget") return `예산 +${formatPrice(item.over)}만원`;
  if (item.kind === "price") return `가격 기준 +${formatPrice(item.over)}만원`;
  if (item.kind === "mileage") return `주행 기준 +${formatMileage(item.over)}`;
  if (item.kind === "year") return `연식 기준 ${listing.year < item.limit ? "−" : "+"}${item.over}년`;
  return null;
}

function createRecommendationCard(recommendation) {
  const listing = fromApiListing(recommendation.listing);
  const card = createListingCard(listing, recommendation.rank);
  const body = card.querySelector(".listing-body");
  const labels = (recommendation.exceeds ?? []).map((item) => exceedLabel(item, listing)).filter(Boolean);
  if (labels.length > 0) {
    const row = createElement("div", "listing-exceeds");
    row.append(...labels.map((label) => createElement("span", "exceed-badge", label)));
    body.append(row);
  }
  body.append(createElement("p", "listing-reason", recommendation.reason));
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
    const shown = state.filterRecommendations
      ? state.recommendations.filter((item) => matchesListing(fromApiListing(item.listing), state.filters))
      : state.recommendations;
    const emptyText = state.filterRecommendations ? "조건에 맞는 추천 매물이 없어요." : "아직 추천한 매물이 없어요. 원하는 차를 말씀해 주세요.";
    showListings(shown.map(createRecommendationCard), shown.length, emptyText);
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
  const next = cloneFilters(state.filters);
  next.searchText = text;
  commitFilters(next);
});

elements.editFiltersButton.addEventListener("click", openDrawer);
elements.closeDrawerButton.addEventListener("click", closeDrawer);
elements.drawerResetButton.addEventListener("click", () => {
  Object.assign(state.draft, createEmptyFilters());
  state.drawerPanel.sync();
});
elements.drawerApplyButton.addEventListener("click", () => {
  closeDrawer();
  commitFilters(state.draft);
});

elements.applyRecommendButton.addEventListener("click", recommendWithFilters);
elements.applyWithinButton.addEventListener("click", filterWithinRecommendations);
elements.applyDialog.addEventListener("click", (event) => {
  if (event.target === elements.applyDialog) elements.applyDialog.close(); // 바깥을 누르면 바꾸지 않고 닫는다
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
  // 모델 필터를 API 값(제조사:모델)으로 바꾸려면 모델 목록이 필요하다. 필터 서랍도 이 선택지로 그린다
  state.facets = (await loadFacets().catch(() => null))?.facets ?? null;
  elements.editFiltersButton.disabled = !state.facets;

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
