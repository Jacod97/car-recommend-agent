// 홈, 내차사기, AI 상담 화면이 함께 쓰는 값과 함수

const SOURCE_LABELS = {
  hyundai: "현대 인증중고차",
  kia: "기아 인증중고차",
  heydealer: "헤이딜러",
  kcar: "케이카",
  encar: "엔카",
};

const ACCIDENT_CLASSES = {
  무사고: "accident-good",
  단순교환: "accident-caution",
  사고: "accident-danger",
  "정보 없음": "accident-caution",
};

const COLOR_CLASSES = {
  흰색: "car-white",
  검정: "car-black",
  회색: "car-gray",
  은색: "car-silver",
  파랑: "car-blue",
  남색: "car-navy",
  빨강: "car-red",
};

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";

const SYMBOL_LIBRARY = `
<svg class="symbol-library" aria-hidden="true">
  <symbol id="car-shape" viewBox="0 0 120 48">
    <path fill="currentColor" d="M10 33c0-5 3-8 8-9l12-3 14-10c3-2 6-3 10-3h22c4 0 7 1 10 4l10 9 14 3c4 1 6 4 6 8v4c0 2-1 3-3 3h-10.5a10.5 10.5 0 0 0-21 0H40.5a10.5 10.5 0 0 0-21 0H13c-2 0-3-1-3-3z"/>
    <path fill="#ffffff" fill-opacity="0.55" d="M34 21l11-8c2-1.5 4-2 7-2h6v10zM62 11h12c3 0 5 1 7 3l7 7H62z"/>
    <circle cx="30" cy="39" r="8" fill="#262b33"/>
    <circle cx="92" cy="39" r="8" fill="#262b33"/>
    <circle cx="30" cy="39" r="3.5" fill="#c8cdd5"/>
    <circle cx="92" cy="39" r="3.5" fill="#c8cdd5"/>
  </symbol>
  <symbol id="search-icon" viewBox="0 0 24 24">
    <circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/>
    <path d="M20 20l-4-4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  </symbol>
  <symbol id="send-icon" viewBox="0 0 24 24">
    <path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
  </symbol>
  <symbol id="chevron-left" viewBox="0 0 24 24">
    <path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  </symbol>
  <symbol id="chevron-right" viewBox="0 0 24 24">
    <path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  </symbol>
  <symbol id="plus-icon" viewBox="0 0 24 24">
    <path d="M12 5v14M5 12h14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  </symbol>
  <symbol id="close-icon" viewBox="0 0 24 24">
    <path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  </symbol>
  <symbol id="filter-icon" viewBox="0 0 24 24">
    <path d="M4 6h16M7 12h10M10 18h4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  </symbol>
  <symbol id="icon-sparkle" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M11 3l1.9 5.1L18 10l-5.1 1.9L11 17l-1.9-5.1L4 10l5.1-1.9z"/>
      <path d="M18.5 15.5v5M16 18h5"/>
    </g>
  </symbol>
  <symbol id="icon-shield" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/>
      <path d="M8.5 12l2.5 2.5 4.5-5"/>
    </g>
  </symbol>
  <symbol id="icon-price-down" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M12 4v12"/>
      <path d="M6.5 10.5L12 16l5.5-5.5"/>
      <path d="M5 20h14"/>
    </g>
  </symbol>
  <symbol id="icon-gauge" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 17a8 8 0 1 1 16 0"/>
      <path d="M12 17l3.5-4.5"/>
    </g>
  </symbol>
  <symbol id="icon-bolt" viewBox="0 0 24 24">
    <path d="M13 3L5 13.5h6l-1 7.5 8-10.5h-6z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
  </symbol>
  <symbol id="icon-leaf" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M5 19c0-8 5-13 14-14-1 9-6 14-14 14z"/>
      <path d="M5 19l7-7"/>
    </g>
  </symbol>
  <symbol id="icon-family" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="8.5" cy="8" r="3"/>
      <circle cx="16.5" cy="9.5" r="2.5"/>
      <path d="M3.5 20c0-3 2.2-5.5 5-5.5s5 2.5 5 5.5"/>
      <path d="M14 20c0-2.4 1.2-4.5 2.8-4.5S20 17.6 20 20"/>
    </g>
  </symbol>
  <symbol id="icon-chat" viewBox="0 0 24 24">
    <g fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 5h16v11H9.5L5 19.5V16H4z"/>
      <path d="M8 9.5h8M8 12.5h5"/>
    </g>
  </symbol>
</svg>`;

document.body.insertAdjacentHTML("afterbegin", SYMBOL_LIBRARY);

// 표시 형식

function formatPrice(price) {
  return price === null || price === undefined ? "-" : Math.round(price).toLocaleString("ko-KR");
}

function formatMileage(mileage) {
  if (mileage === null || mileage === undefined) return "주행거리 정보 없음";
  if (mileage < 10000) return `${mileage.toLocaleString("ko-KR")}km`;
  const tenThousands = (mileage / 10000).toFixed(1).replace(/\.0$/, "");
  return `${tenThousands}만km`;
}

function normalizeText(text) {
  return text.replace(/\s+/g, "").toLowerCase();
}

function pageUrl(page, parameters = {}) {
  const entries = Object.entries(parameters).filter(([, value]) => value !== "" && value !== null && value !== undefined);
  const query = new URLSearchParams(entries).toString();
  return query ? `${page}?${query}` : page;
}

// 필터: 내차사기 화면에서 고르고, 주소로 AI 상담 화면에 넘긴다

const FILTER_SET_KEYS = ["source", "maker", "model", "bodyType", "fuel", "accident"];
const FILTER_NUMBER_KEYS = ["priceMinimum", "priceMaximum", "yearMinimum", "yearMaximum", "mileageMaximum"];

// 제조사·차종·연료·판매처는 loadFacets가 매물 DB 기준으로 채운다
const FILTER_CHOICES = {
  source: Object.keys(SOURCE_LABELS),
  maker: [],
  bodyType: [],
  fuel: [],
  accident: ["무사고", "단순교환", "사고"],
};

function createEmptyFilters() {
  return {
    selected: Object.fromEntries(FILTER_SET_KEYS.map((key) => [key, new Set()])),
    priceMinimum: null,
    priceMaximum: null,
    yearMinimum: null,
    yearMaximum: null,
    mileageMaximum: null,
    priceDropOnly: false,
    searchText: "",
  };
}

function filtersFromParameters(parameters) {
  const filters = createEmptyFilters();
  for (const key of FILTER_SET_KEYS) {
    for (const value of (parameters.get(key) ?? "").split(",")) {
      if (value) filters.selected[key].add(value);
    }
  }
  for (const key of FILTER_NUMBER_KEYS) {
    const text = parameters.get(key);
    if (text && !Number.isNaN(Number(text))) filters[key] = Number(text);
  }
  filters.priceDropOnly = parameters.get("priceDrop") === "1";
  filters.searchText = parameters.get("search") ?? "";
  return filters;
}

function filtersToParameters(filters) {
  const parameters = {};
  for (const key of FILTER_SET_KEYS) {
    if (filters.selected[key].size > 0) parameters[key] = [...filters.selected[key]].join(",");
  }
  for (const key of FILTER_NUMBER_KEYS) {
    if (filters[key] !== null) parameters[key] = filters[key];
  }
  if (filters.priceDropOnly) parameters.priceDrop = "1";
  if (filters.searchText) parameters.search = filters.searchText;
  return parameters;
}

function hasFilters(filters) {
  return Object.keys(filtersToParameters(filters)).length > 0;
}

function cloneFilters(filters) {
  const selected = Object.fromEntries(Object.entries(filters.selected).map(([key, values]) => [key, new Set(values)]));
  return { ...filters, selected };
}

function sameFilters(first, second) {
  const canonical = (filters) =>
    JSON.stringify([
      FILTER_SET_KEYS.map((key) => [...filters.selected[key]].sort()),
      FILTER_NUMBER_KEYS.map((key) => filters[key]),
      filters.priceDropOnly,
      filters.searchText,
    ]);
  return canonical(first) === canonical(second);
}

// 받아 둔 매물(fromApiListing)이 필터에 맞는지. 추천 매물 안에서만 거를 때 쓴다. 규칙은 백엔드 db.filter_parts와 같다
function matchesListing(listing, filters) {
  const selected = filters.selected;
  const allows = (key, value) => selected[key].size === 0 || selected[key].has(value);
  if (selected.maker.size > 0 || selected.model.size > 0) {
    // 모델은 같은 제조사 안에서만 좁힌다: 현대·기아 + 쏘렌토 → 기아는 쏘렌토만, 현대는 전체
    const makersWithModel = new Set([...selected.model].map(makerOfModel));
    const byModel = selected.model.has(listing.model);
    const byMaker = selected.maker.has(listing.maker) && !makersWithModel.has(listing.maker);
    if (!byModel && !byMaker) return false;
  }
  if (!allows("bodyType", listing.bodyType) || !allows("fuel", listing.fuel)) return false;
  if (!allows("accident", listing.accident) || !allows("source", listing.source)) return false;
  const within = (value, minimum, maximum) =>
    (minimum === null || (value ?? -Infinity) >= minimum) && (maximum === null || (value ?? Infinity) <= maximum);
  if (!within(listing.price, filters.priceMinimum, filters.priceMaximum)) return false;
  if (!within(listing.year, filters.yearMinimum, filters.yearMaximum)) return false;
  if (!within(listing.mileage, null, filters.mileageMaximum)) return false;
  if (filters.priceDropOnly && !(listing.previousPrice > listing.price)) return false;
  if (filters.searchText) {
    return normalizeText(`${listing.maker}${listing.model}${listing.trim ?? ""}`).includes(normalizeText(filters.searchText));
  }
  return true;
}

function makerOfModel(model) {
  return MODEL_MAKERS[model];
}

function rangeLabel(minimum, maximum, format) {
  if (minimum !== null && maximum !== null) return `${format(minimum)}~${format(maximum)}`;
  if (minimum !== null) return `${format(minimum)} 이상`;
  return `${format(maximum)} 이하`;
}

// 고른 조건을 화면에 보여 줄 목록으로 바꾼다. 각 항목의 remove는 그 조건만 지운다
function describeFilters(filters) {
  const items = [];
  for (const key of FILTER_SET_KEYS) {
    for (const value of filters.selected[key]) {
      items.push({
        label: key === "source" ? SOURCE_LABELS[value] : value,
        remove: () => filters.selected[key].delete(value),
      });
    }
  }
  if (filters.priceMinimum !== null || filters.priceMaximum !== null) {
    items.push({
      label: rangeLabel(filters.priceMinimum, filters.priceMaximum, (value) => `${formatPrice(value)}만원`),
      remove: () => {
        filters.priceMinimum = null;
        filters.priceMaximum = null;
      },
    });
  }
  if (filters.yearMinimum !== null || filters.yearMaximum !== null) {
    items.push({
      label: rangeLabel(filters.yearMinimum, filters.yearMaximum, (value) => `${value}년`),
      remove: () => {
        filters.yearMinimum = null;
        filters.yearMaximum = null;
      },
    });
  }
  if (filters.mileageMaximum !== null) {
    items.push({
      label: `${formatMileage(filters.mileageMaximum)} 이하`,
      remove: () => {
        filters.mileageMaximum = null;
      },
    });
  }
  if (filters.priceDropOnly) {
    items.push({
      label: "가격 내린 매물",
      remove: () => {
        filters.priceDropOnly = false;
      },
    });
  }
  if (filters.searchText) {
    items.push({
      label: `"${filters.searchText}"`,
      remove: () => {
        filters.searchText = "";
      },
    });
  }
  return items;
}

// 화면 요소

function createElement(tagName, className, text) {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function createIcon(symbolId, className) {
  const svg = document.createElementNS(SVG_NAMESPACE, "svg");
  svg.setAttribute("aria-hidden", "true");
  if (className) svg.setAttribute("class", className);
  const use = document.createElementNS(SVG_NAMESPACE, "use");
  use.setAttribute("href", `#${symbolId}`);
  svg.append(use);
  return svg;
}

function createCarImage(colorName, className) {
  const svg = createIcon("car-shape", `${className} ${COLOR_CLASSES[colorName] ?? "car-gray"}`);
  svg.setAttribute("viewBox", "0 0 120 48");
  return svg;
}

// 매물 사진(없으면 모델 대표 이미지)을 보여 준다. 둘 다 없거나 못 불러오면 차 그림으로 대신한다
function createListingVisual(listing, container) {
  const car = createCarImage(listing.color, "listing-car");
  if (!listing.imageUrl) return car;
  const photo = document.createElement("img");
  photo.className = "listing-photo";
  photo.src = listing.imageUrl;
  photo.alt = `${listing.maker} ${listing.model}`;
  photo.loading = "lazy";
  photo.referrerPolicy = "no-referrer";
  container.classList.add("has-photo");
  if (listing.imageType === "model") container.classList.add("is-model");
  photo.addEventListener("error", () => {
    container.classList.remove("has-photo");
    container.querySelector(".image-type-badge")?.remove();
    photo.replaceWith(car);
  });
  return photo;
}

// rank가 있으면 추천 순위 배지를 붙인다
function createListingCard(listing, rank) {
  const card = createElement("article", "listing-card");

  const image = createElement("div", "listing-image");
  image.append(
    createListingVisual(listing, image),
    createElement("span", `source-badge source-${listing.source}`, SOURCE_LABELS[listing.source]),
  );
  if (listing.imageUrl && listing.imageType === "model") image.append(createElement("span", "image-type-badge", "대표 이미지"));
  if (rank) image.append(createElement("span", "rank-badge", `추천 ${rank}`));

  const priceBox = createElement("div", "listing-price-box");
  if (listing.previousPrice) {
    const previousPrice = createElement("p", "listing-previous-price");
    previousPrice.append(
      createElement("s", "", formatPrice(listing.previousPrice)),
      createElement("span", "price-drop", `${formatPrice(listing.previousPrice - listing.price)}만원↓`),
    );
    priceBox.append(previousPrice);
  }
  const price = createElement("p", "listing-price");
  price.append(createElement("strong", "", formatPrice(listing.price)), "만원");
  priceBox.append(price);

  const footer = createElement("div", "listing-footer");
  footer.append(createElement("span", `accident-badge ${ACCIDENT_CLASSES[listing.accident]}`, listing.accident), priceBox);

  const body = createElement("div", "listing-body");
  body.append(
    createElement("p", "listing-maker", listing.maker),
    createElement("h3", "listing-name", listing.model),
    createElement("p", "listing-trim", listing.trim),
    createElement("p", "listing-specs", `${listing.year}년 · ${formatMileage(listing.mileage)} · ${listing.fuel}`),
    footer,
  );

  card.append(image, body);
  return card;
}

// 한글 조합 중 Enter는 글자 확정이므로 보내지 않는다
function isSubmitKey(event) {
  return event.key === "Enter" && !event.shiftKey && !event.isComposing;
}

// 상단 바 모델명 검색: Enter를 누르면 내차사기에서 그 모델을 찾는다
function setupHeaderSearch(onSubmit) {
  const searchInput = document.getElementById("search-input");
  searchInput.addEventListener("keydown", (event) => {
    if (!isSubmitKey(event)) return;
    const text = searchInput.value.trim();
    if (onSubmit) onSubmit(text);
    else window.location.href = pageUrl("search.html", { search: text });
  });
}

// 설문: 새 상담을 시작할 때 받는다. 모두 선택이고, 주소로 AI 상담 화면에 넘긴다

const PRICE_SEARCH_RATIO = 1.2; // 희망 가격의 1.2배까지 찾는다
const SURVEY_NUMBER_KEYS = ["price", "salary", "fixedExpense", "cash"];
const SURVEY_CAR_TYPES = { 경차: "light", 세단: "sedan", SUV: "suv" }; // 화면 이름 → API 값
const SURVEY_USAGE_CODES = { 출퇴근: "commute", "주말 여가": "weekend", "가족 이동": "family", "장거리 운행": "long_distance" };
const SURVEY_USAGES = Object.keys(SURVEY_USAGE_CODES);
const SURVEY_AGE_GROUPS = { "20대": "20s", "30대": "30s", "40대": "40s", "50대": "50s", "60대 이상": "60s" };
const SURVEY_KEYS = [...SURVEY_NUMBER_KEYS, "carType", "usage", "age", "survey"];

function surveyFromParameters(parameters) {
  const survey = { carTypes: new Set(), usages: new Set() };
  for (const key of SURVEY_NUMBER_KEYS) {
    const text = parameters.get(key);
    survey[key] = text && !Number.isNaN(Number(text)) ? Number(text) : null;
  }
  for (const value of (parameters.get("carType") ?? "").split(",")) {
    if (SURVEY_CAR_TYPES[value]) survey.carTypes.add(value);
  }
  for (const value of (parameters.get("usage") ?? "").split(",")) {
    if (SURVEY_USAGES.includes(value)) survey.usages.add(value);
  }
  survey.ageGroup = SURVEY_AGE_GROUPS[parameters.get("age")] ? parameters.get("age") : null;
  return survey;
}

function surveyToParameters(survey) {
  const parameters = {};
  for (const key of SURVEY_NUMBER_KEYS) {
    if (survey[key] !== null) parameters[key] = survey[key];
  }
  if (survey.carTypes.size > 0) parameters.carType = [...survey.carTypes].join(",");
  if (survey.usages.size > 0) parameters.usage = [...survey.usages].join(",");
  if (survey.ageGroup) parameters.age = survey.ageGroup;
  return parameters;
}

function describeSurvey(survey) {
  const labels = [];
  if (survey.price !== null) labels.push(`${formatPrice(survey.price)}만원 희망`);
  if (survey.salary !== null) labels.push(`연봉 ${formatPrice(survey.salary)}만원`);
  if (survey.fixedExpense !== null) labels.push(`고정 지출 월 ${formatPrice(survey.fixedExpense)}만원`);
  if (survey.cash !== null) labels.push(`현금 ${formatPrice(survey.cash)}만원`);
  if (survey.ageGroup) labels.push(survey.ageGroup);
  return [...labels, ...survey.carTypes, ...survey.usages];
}

// 설문 → API Profile
function surveyToProfile(survey) {
  return {
    price: survey.price,
    annual_salary: survey.salary,
    fixed_expense_monthly: survey.fixedExpense,
    cash: survey.cash,
    car_types: [...survey.carTypes].map((type) => SURVEY_CAR_TYPES[type]),
    usages: [...survey.usages].map((usage) => SURVEY_USAGE_CODES[usage]),
    age_group: SURVEY_AGE_GROUPS[survey.ageGroup] ?? null,
  };
}

// 백엔드 API (docs/api-spec.md)
// 화면은 백엔드가 같은 주소로 열어 준다(http://localhost:8000/app/). 파일로 바로 열면 localhost:8000을 부른다

const API_BASE = window.location.protocol === "file:" ? "http://localhost:8000" : "";
const ACCIDENT_LABELS = { no_accident: "무사고", simple_repair: "단순교환", accident: "사고" };
const ACCIDENT_CODES = { 무사고: "no_accident", 단순교환: "simple_repair", 사고: "accident" };
const SORT_KEYS = {
  recent: "recent",
  priceAscending: "price_asc",
  priceDescending: "price_desc",
  yearDescending: "year_desc",
  mileageAscending: "mileage_asc",
};
const MODEL_MAKERS = {}; // 모델 → 제조사
const FACET_COUNTS = {}; // 필터 키 → Map(값 → 대수)

async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, { credentials: "include", ...options });
  } catch {
    throw new Error("서버에 연결할 수 없어요. 백엔드가 켜져 있는지 확인해 주세요.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.error?.message ?? `요청에 실패했어요 (${response.status})`);
  return body;
}

function apiGet(path, query) {
  const text = query ? `?${query}` : "";
  return apiRequest(`${path}${text}`);
}

// SSE로 답하는 POST. 받은 이벤트마다 onEvent(이름, 데이터)를 부른다
async function apiStream(path, body, onEvent) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("서버에 연결할 수 없어요. 백엔드가 켜져 있는지 확인해 주세요.");
  }
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(error?.error?.message ?? `요청에 실패했어요 (${response.status})`);
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      const name = block.match(/^event: (.*)$/m)?.[1];
      const data = block.match(/^data: (.*)$/m)?.[1];
      if (name && data) onEvent(name, JSON.parse(data));
    }
  }
}

function apiQuery(values) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item !== null && item !== undefined && item !== false && item !== "") query.append(key, item);
    }
  }
  return query;
}

// API Listing → 화면 매물
function fromApiListing(item) {
  return {
    source: item.source,
    id: item.id,
    maker: item.brand,
    model: item.model,
    trim: item.trim ?? item.name,
    year: item.year,
    mileage: item.mileage,
    price: item.price,
    previousPrice: item.previous_price,
    fuel: item.fuel,
    accident: ACCIDENT_LABELS[item.accident] ?? "정보 없음",
    bodyType: item.body_type,
    color: item.color,
    imageUrl: item.image_url?.startsWith("/") ? `${API_BASE}${item.image_url}` : item.image_url,
    imageType: item.image_type,
    url: item.url,
  };
}

// 화면 필터 → API Filters
function filtersToApi(filters) {
  const values = (key) => [...filters.selected[key]];
  return {
    q: filters.searchText || null,
    brand: values("maker"),
    model: values("model").filter((model) => MODEL_MAKERS[model]).map((model) => `${MODEL_MAKERS[model]}:${model}`),
    body_type: values("bodyType"),
    fuel: values("fuel"),
    accident: values("accident").map((label) => ACCIDENT_CODES[label]).filter(Boolean),
    source: values("source"),
    price_min: filters.priceMinimum,
    price_max: filters.priceMaximum,
    year_min: filters.yearMinimum,
    year_max: filters.yearMaximum,
    mileage_max: filters.mileageMaximum,
    price_drop: filters.priceDropOnly,
  };
}

async function fetchListings(filters, sort = "recent", limit = 20, offset = 0) {
  const query = apiQuery({ ...filtersToApi(filters), sort: SORT_KEYS[sort] ?? "recent", limit, offset });
  const body = await apiGet("/listings", query);
  return { items: body.items.map(fromApiListing), total: body.total };
}

// 필터 선택지와 대수를 매물 DB에서 받아 온다. { total, facets }
async function loadFacets() {
  const body = await apiGet("/listings", "limit=1&include_facets=true");
  const facets = body.facets;
  const values = (items) => items.map((item) => item.value).filter(Boolean);
  const counts = (items) => new Map(items.map((item) => [item.value, item.count]));
  FILTER_CHOICES.maker = values(facets.brands);
  FILTER_CHOICES.bodyType = values(facets.body_types);
  FILTER_CHOICES.fuel = values(facets.fuels);
  FILTER_CHOICES.source = values(facets.sources).filter((source) => SOURCE_LABELS[source]);
  Object.assign(FACET_COUNTS, {
    maker: counts(facets.brands),
    bodyType: counts(facets.body_types),
    fuel: counts(facets.fuels),
    source: counts(facets.sources),
    accident: new Map(facets.accidents.map((item) => [ACCIDENT_LABELS[item.value], item.count])),
  });
  for (const item of facets.models) MODEL_MAKERS[item.label] ??= item.brand;
  return { total: body.total, facets };
}
