// 설문: 새 상담을 시작할 때 한 번 받는다. 모두 선택이고, 답은 주소로 AI 상담 화면에 넘긴다
//   survey.html                    새 상담
//   survey.html?message=...        홈에서 쓴 메시지를 설문 뒤 상담으로 넘긴다
//   survey.html?price=2700&...     "설문 수정"에서 이전 답을 채워서 연다

const PRICE_PRESETS = [1000, 1500, 2000, 2500, 3000, 4000];

const parameters = new URLSearchParams(window.location.search);
const survey = surveyFromParameters(parameters);
const passThrough = Object.fromEntries([...parameters].filter(([key]) => !SURVEY_KEYS.includes(key)));

const numberInputs = {
  price: document.getElementById("price-input"),
  salary: document.getElementById("salary-input"),
  fixedExpense: document.getElementById("fixed-expense-input"),
  cash: document.getElementById("cash-input"),
};

function createOption(label, isPressed, onClick) {
  const button = createElement("button", "survey-option", label);
  button.type = "button";
  button.setAttribute("aria-pressed", String(isPressed));
  button.addEventListener("click", onClick);
  return button;
}

function renderPricePresets() {
  const price = readNumber(numberInputs.price);
  document.getElementById("price-presets").replaceChildren(
    ...PRICE_PRESETS.map((value) =>
      createOption(`${formatPrice(value)}만원`, price === value, () => {
        numberInputs.price.value = value;
        renderPricePresets();
      }),
    ),
  );
}

// 차종: "상관없음"은 아무것도 고르지 않은 상태다
function renderCarTypes() {
  const options = Object.keys(SURVEY_CAR_TYPES).map((type) =>
    createOption(type, survey.carTypes.has(type), () => {
      if (survey.carTypes.has(type)) survey.carTypes.delete(type);
      else survey.carTypes.add(type);
      renderCarTypes();
    }),
  );
  options.push(
    createOption("상관없음", survey.carTypes.size === 0, () => {
      survey.carTypes.clear();
      renderCarTypes();
    }),
  );
  document.getElementById("car-type-options").replaceChildren(...options);
}

function renderUsages() {
  document.getElementById("usage-options").replaceChildren(
    ...SURVEY_USAGES.map((usage) =>
      createOption(usage, survey.usages.has(usage), () => {
        if (survey.usages.has(usage)) survey.usages.delete(usage);
        else survey.usages.add(usage);
        renderUsages();
      }),
    ),
  );
}

function readNumber(input) {
  const value = Number(input.value);
  return input.value === "" || Number.isNaN(value) || value < 0 ? null : value;
}

function goToChat(answered) {
  if (answered) {
    for (const [key, input] of Object.entries(numberInputs)) survey[key] = readNumber(input);
  }
  const answers = answered ? surveyToParameters(survey) : {};
  window.location.href = pageUrl("chat.html", { ...passThrough, ...answers, survey: answered ? "done" : "skip" });
}

for (const [key, input] of Object.entries(numberInputs)) {
  if (survey[key] !== null) input.value = survey[key];
}
numberInputs.price.addEventListener("input", renderPricePresets);

document.getElementById("survey-form").addEventListener("submit", (event) => {
  event.preventDefault();
  goToChat(true);
});
document.getElementById("skip-button").addEventListener("click", () => goToChat(false));

setupHeaderSearch();
renderPricePresets();
renderCarTypes();
renderUsages();
