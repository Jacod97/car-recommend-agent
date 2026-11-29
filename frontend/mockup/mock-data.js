// 목업용 예시 데이터. 실제 수집 데이터가 아니다.
// 매물은 고정된 시드로 만들어서 실행할 때마다 같다.
// price, previousPrice: 만원 / mileage: km / daysListed: 등록 후 지난 날

const CURRENT_YEAR = 2026;
const LATEST_MODEL_YEAR = 2025;
const LISTING_COUNT = 180;

const SOURCES_BY_MAKER = {
  현대: ["hyundai", "heydealer", "kcar"],
  제네시스: ["hyundai", "heydealer", "kcar"],
  기아: ["kia", "heydealer", "kcar"],
};

const MODEL_CATALOG = [
  { maker: "현대", model: "아반떼", bodyType: "준중형", newPrice: 2300, firstYear: 2020, trims: [["1.6 스마트", "가솔린"], ["1.6 인스퍼레이션", "가솔린"], ["1.6 하이브리드 모던", "하이브리드"]] },
  { maker: "현대", model: "쏘나타", bodyType: "중형", newPrice: 3000, firstYear: 2020, trims: [["2.0 프리미엄", "가솔린"], ["2.0 LPi 프리미엄", "LPG"], ["2.0 하이브리드 익스클루시브", "하이브리드"]] },
  { maker: "현대", model: "그랜저", bodyType: "대형", newPrice: 4200, firstYear: 2020, trims: [["2.5 프리미엄", "가솔린"], ["1.6T 하이브리드 익스클루시브", "하이브리드"], ["3.5 캘리그래피", "가솔린"]] },
  { maker: "현대", model: "캐스퍼", bodyType: "경차", newPrice: 1600, firstYear: 2021, trims: [["1.0 스마트", "가솔린"], ["1.0T 인스퍼레이션", "가솔린"]] },
  { maker: "현대", model: "코나", bodyType: "SUV", newPrice: 2700, firstYear: 2020, trims: [["1.6T 모던", "가솔린"], ["1.6 하이브리드 프리미엄", "하이브리드"], ["1.6T 인스퍼레이션", "가솔린"]] },
  { maker: "현대", model: "투싼", bodyType: "SUV", newPrice: 3200, firstYear: 2020, trims: [["1.6T 모던", "가솔린"], ["2.0 디젤 프리미엄", "디젤"], ["1.6T 하이브리드 인스퍼레이션", "하이브리드"]] },
  { maker: "현대", model: "싼타페", bodyType: "SUV", newPrice: 4000, firstYear: 2020, trims: [["2.5T 프레스티지", "가솔린"], ["2.2 디젤 프레스티지", "디젤"], ["1.6T 하이브리드 캘리그래피", "하이브리드"]] },
  { maker: "현대", model: "팰리세이드", bodyType: "SUV", newPrice: 5000, firstYear: 2020, trims: [["3.8 프레스티지", "가솔린"], ["2.2 디젤 캘리그래피", "디젤"]] },
  { maker: "현대", model: "스타리아", bodyType: "RV", newPrice: 4000, firstYear: 2021, trims: [["투어러 9인승", "디젤"], ["라운지 7인승", "디젤"], ["LPi 투어러 11인승", "LPG"]] },
  { maker: "현대", model: "아이오닉 5", bodyType: "SUV", newPrice: 5500, firstYear: 2021, trims: [["스탠다드 익스클루시브", "전기"], ["롱레인지 프레스티지", "전기"]] },
  { maker: "기아", model: "모닝", bodyType: "경차", newPrice: 1400, firstYear: 2020, trims: [["1.0 트렌디", "가솔린"], ["1.0 프레스티지", "가솔린"]] },
  { maker: "기아", model: "레이", bodyType: "경차", newPrice: 1700, firstYear: 2020, trims: [["1.0 프레스티지", "가솔린"], ["1.0 시그니처", "가솔린"]] },
  { maker: "기아", model: "K5", bodyType: "중형", newPrice: 3000, firstYear: 2020, trims: [["2.0 트렌디", "가솔린"], ["2.0 LPi 노블레스", "LPG"], ["2.0 하이브리드 시그니처", "하이브리드"]] },
  { maker: "기아", model: "K8", bodyType: "대형", newPrice: 4300, firstYear: 2021, trims: [["2.5 노블레스", "가솔린"], ["1.6T 하이브리드 노블레스", "하이브리드"], ["3.5 시그니처", "가솔린"]] },
  { maker: "기아", model: "셀토스", bodyType: "SUV", newPrice: 2600, firstYear: 2020, trims: [["1.6T 트렌디", "가솔린"], ["1.6T 프레스티지", "가솔린"], ["1.6T 시그니처", "가솔린"]] },
  { maker: "기아", model: "스포티지", bodyType: "SUV", newPrice: 3300, firstYear: 2020, trims: [["1.6T 프레스티지", "가솔린"], ["2.0 디젤 노블레스", "디젤"], ["1.6T 하이브리드 시그니처", "하이브리드"]] },
  { maker: "기아", model: "쏘렌토", bodyType: "SUV", newPrice: 4100, firstYear: 2020, trims: [["2.5T 노블레스", "가솔린"], ["2.2 디젤 노블레스", "디젤"], ["1.6T 하이브리드 시그니처", "하이브리드"]] },
  { maker: "기아", model: "카니발", bodyType: "RV", newPrice: 4300, firstYear: 2020, trims: [["2.2 디젤 9인승 프레스티지", "디젤"], ["3.5 9인승 노블레스", "가솔린"], ["1.6T 하이브리드 9인승 시그니처", "하이브리드"]] },
  { maker: "기아", model: "니로", bodyType: "SUV", newPrice: 3000, firstYear: 2020, trims: [["1.6 하이브리드 트렌디", "하이브리드"], ["1.6 하이브리드 시그니처", "하이브리드"]] },
  { maker: "기아", model: "EV6", bodyType: "SUV", newPrice: 5600, firstYear: 2021, trims: [["롱레인지 라이트", "전기"], ["롱레인지 어스", "전기"]] },
  { maker: "제네시스", model: "G80", bodyType: "대형", newPrice: 6500, firstYear: 2020, trims: [["2.5T 2WD", "가솔린"], ["2.5T AWD", "가솔린"], ["3.5T AWD", "가솔린"]] },
  { maker: "제네시스", model: "GV70", bodyType: "SUV", newPrice: 6300, firstYear: 2021, trims: [["2.5T AWD", "가솔린"], ["2.2 디젤 AWD", "디젤"], ["3.5T AWD 스포츠", "가솔린"]] },
  { maker: "제네시스", model: "GV80", bodyType: "SUV", newPrice: 7500, firstYear: 2020, trims: [["2.5T AWD", "가솔린"], ["3.0 디젤 AWD", "디젤"]] },
];

const CAR_COLORS = ["흰색", "흰색", "흰색", "검정", "검정", "회색", "회색", "은색", "파랑", "남색", "빨강"];

const ACCIDENT_PRICE_FACTORS = { 무사고: 1, 단순교환: 0.96, 사고: 0.86 };

function createRandom(seed) {
  let value = seed;
  return function random() {
    value = (value + 0x6d2b79f5) | 0;
    let mixed = Math.imul(value ^ (value >>> 15), 1 | value);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

function pickOne(random, items) {
  return items[Math.floor(random() * items.length)];
}

function createListings() {
  const random = createRandom(20261125);
  const listings = [];

  for (let index = 0; index < LISTING_COUNT; index += 1) {
    const carModel = pickOne(random, MODEL_CATALOG);
    const trimIndex = Math.floor(random() * carModel.trims.length);
    const [trim, fuel] = carModel.trims[trimIndex];
    const year = carModel.firstYear + Math.floor(random() * (LATEST_MODEL_YEAR - carModel.firstYear + 1));
    const age = CURRENT_YEAR - year;
    const mileage = Math.max(1200, Math.round((age * (7000 + random() * 13000)) / 100) * 100);

    const accidentRoll = random();
    const accident = accidentRoll < 0.66 ? "무사고" : accidentRoll < 0.88 ? "단순교환" : "사고";

    const estimatedPrice =
      carModel.newPrice *
      (1 + trimIndex * 0.07) *
      0.88 ** age *
      (1 - mileage / 600000) *
      ACCIDENT_PRICE_FACTORS[accident] *
      (0.94 + random() * 0.12);
    const price = Math.round(estimatedPrice / 10) * 10;
    const hasPriceDrop = random() < 0.2;

    listings.push({
      id: `M${String(index + 1).padStart(3, "0")}`,
      source: pickOne(random, SOURCES_BY_MAKER[carModel.maker]),
      maker: carModel.maker,
      model: carModel.model,
      trim,
      year,
      mileage,
      price,
      previousPrice: hasPriceDrop ? price + (3 + Math.floor(random() * 25)) * 10 : null,
      fuel,
      accident,
      bodyType: carModel.bodyType,
      color: pickOne(random, CAR_COLORS),
      daysListed: Math.floor(random() * 30),
    });
  }
  return listings;
}

const LISTINGS = createListings();

// 홈의 "타 본 사람들 이야기"에 쓰는 예시 문구. 실제 게시글이 아니다.
const REVIEWS = [
  { model: "쏘렌토", source: "보배드림", text: "하이브리드로 1년 탔는데 고속도로 연비가 생각보다 잘 나옵니다. 시내에선 엔진이 자주 개입해서 조용한 맛은 덜해요. 2열이 넓어서 카시트 두 개 달아도 여유 있습니다." },
  { model: "카니발", source: "클리앙", text: "아이 둘 데리고 캠핑 다니기엔 이만한 차가 없어요. 3열에 어른이 앉아도 괜찮고 슬라이딩 도어가 정말 편합니다. 다만 좁은 골목 주차는 늘 신경 쓰여요." },
  { model: "아반떼", source: "유튜브 시승기 댓글", text: "첫 차로 샀는데 유지비 부담이 적고 실내도 예전 세대보다 확실히 넓어졌어요. 고속에서 풍절음이 조금 있지만 가격 생각하면 충분히 만족합니다." },
  { model: "그랜저", source: "보배드림", text: "승차감이 부드럽고 조용해서 장거리 출장 다니기 편합니다. 연비는 기대를 낮추는 게 좋고, 중고로 사면 감가가 커서 가격 이점이 있어요." },
  { model: "캐스퍼", source: "클리앙", text: "경차 혜택이 확실하고 시내 주차가 정말 편해요. 실내가 생각보다 넓은데 고속도로에선 소음이 좀 올라옵니다. 출퇴근 위주면 추천해요." },
  { model: "스포티지", source: "모터그래프 시승기", text: "동급 대비 2열 공간과 트렁크가 넉넉한 편이다. 1.6 터보는 일상 주행에서 힘이 부족하지 않고, 하이브리드는 시내 연비가 좋다." },
];

// AI 상담 왼쪽 목록에 보이는 예시 세션. 실제 대화 기록이 아니다.
// parameters는 그 세션에서 오른쪽 매물 목록에 걸린 조건이다.
const SAMPLE_SESSIONS = [
  {
    id: "family-suv",
    title: "아이 둘 가족용 차",
    date: "오늘",
    parameters: { bodyType: "SUV,RV", priceMaximum: 3500 },
    messages: [
      { role: "user", text: "아이 둘이랑 주말에 장거리 다닐 차 찾아" },
      { role: "agent", text: "예산은 어느 정도 생각하세요?" },
      { role: "user", text: "3천 중반까지는 괜찮아" },
      { role: "agent", text: "(예시 답변) 2열이 넓고 장거리에 편한 SUV·RV 중에서 3,500만원 이하 매물을 옆에 모았어요. 마음에 안 드는 점이 있으면 말씀해 주세요." },
    ],
  },
  {
    id: "first-car",
    title: "사회초년생 첫 차",
    date: "어제",
    parameters: { bodyType: "경차,준중형", priceMaximum: 1500 },
    messages: [
      { role: "user", text: "첫 차 사려는데 뭐가 좋을지 모르겠어" },
      { role: "agent", text: "월 실수령과 고정 지출이 어느 정도인지 알려 주시면 감당할 수 있는 예산부터 계산해 볼게요." },
      { role: "user", text: "실수령 250, 고정 지출 150 정도" },
      { role: "agent", text: "(예시 답변) 할부와 유지비를 생각하면 1,500만원 이하가 무리 없어요. 경차와 준중형 위주로 옆에 모았어요." },
    ],
  },
  {
    id: "grandeur",
    title: "그랜저 2021년 이후",
    date: "11월 20일",
    parameters: { model: "그랜저", yearMinimum: 2021 },
    messages: [
      { role: "agent", text: "고르신 조건으로 매물을 옆에 모았어요. 고르기 어렵거나 궁금한 점이 있으면 물어보세요." },
      { role: "user", text: "이 중에 가격 제일 괜찮은 거 뭐야?" },
      { role: "agent", text: "(예시 답변) 같은 연식·주행거리의 그랜저와 비교해서 가격이 낮은 순으로 보시려면 정렬을 낮은 가격순으로 바꿔 보세요." },
    ],
  },
];
