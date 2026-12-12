"""모델 사전: 국산·수입 구분, 비어 있는 차종 채우기, 같은 모델 이름 합치기, 리뷰 글에서 모델을 찾을 별칭.

build.py가 매물 표에 apply()를 적용하고, catalog()로 models 표를 만든다. review_index.py가 patterns()로 리뷰 문단에 모델 태그를 붙인다.
"""

import re

DOMESTIC = {"현대", "기아", "제네시스", "KG모빌리티(쌍용)", "르노코리아(삼성)", "쉐보레(GM대우)"}

# 같은 모델이 판매처마다 다른 이름으로 들어온 것
MERGE = {"BMW 6시리즈 GT (G32)": "6시리즈 GT (G32)", "벤츠 EQE SUV X294": "EQE SUV X294"}

# 케이카 차종이 없어 비어 있던 모델. 화물·상용차(봉고, 다마스, 라보)는 승용 추천 대상이 아니라 비워 둔다
BODY = {
    "아이오닉 5": "SUV", "아이오닉 6": "중형차", "EV5": "SUV", "아우디 Q4 e-tron": "SUV", "6시리즈 GT (G32)": "대형차",
    "BMW i4": "중형차", "SM5 노바": "중형차", "EQA H243": "SUV", "벤츠 EQE V295": "대형차", "미니 컨버터블 4세대": "소형차",
    "BMW X6 (F16)": "SUV", "BYD SEALION 7": "SUV", "벤츠 AMG GT": "스포츠카", "EQE SUV X294": "SUV", "마티즈 크리에이티브": "경차",
    "지프 글래디에이터": "SUV", "포드 뉴 레인저": "SUV", "푸조 3008 2세대": "SUV", "BMW X6 (G06)": "SUV", "BMW iX": "SUV",
    "BYD SEAL": "중형차", "닛산 맥시마 (A36)": "대형차", "랜드로버 디스커버리 5": "SUV", "SM5": "중형차", "뉴 SM5(신형)": "중형차",
    "벤츠 EQS V297": "대형차", "볼보 V40": "준중형차", "캡티바": "SUV", "인피니티 Q30": "준중형차", "테슬라 모델 X": "SUV",
    "포드 쿠가 2세대": "SUV", "포르쉐 카이엔 (PO536)": "SUV", "포르쉐 타이칸": "스포츠카", "폭스바겐 티록": "SUV",
    "푸조 e-208 2세대": "소형차", "피아트 500": "소형차", "BMW 8시리즈 (G15)": "대형차", "BYD 아토3": "SUV", "쏘울 부스터": "SUV",
    "올 뉴 쏘울": "SUV", "닛산 370Z": "스포츠카", "토요타 GR86": "스포츠카", "토요타 RAV4": "SUV", "토요타 시에나": "RV",
    "랜드로버 디스커버리 스포츠": "SUV", "랜드로버 레인지로버 벨라": "SUV", "랜드로버 레인지로버 이보크": "SUV", "렉서스 RZ450e": "SUV",
    "조에": "소형차", "링컨 MKX 2세대": "SUV", "마세라티 기블리": "대형차", "더 뉴 미니 일렉트릭": "소형차", "미니 일렉트릭": "소형차",
    "미니 쿠페 1세대": "소형차", "벤츠 B클래스 (W246)": "준중형차", "벤츠 EQB X243": "SUV", "벤츠 SL클래스 (R231)": "스포츠카",
    "더 뉴 카마로": "스포츠카", "알페온": "대형차", "임팔라": "대형차", "타호": "SUV", "시트로엥·DS DS7 크로스백": "SUV",
    "인피니티 Q70": "대형차", "인피니티 QX60": "SUV", "캐딜락 ATS": "중형차", "캐딜락 CT5": "중형차", "테슬라 모델 S": "대형차",
    "포드 몬데오 4세대": "중형차", "피아트 프리몬트": "SUV",
}

# 커뮤니티에서 쓰는 다른 표기. 모델 이름 자체와 띄어쓰기·하이픈을 뺀 표기는 코드가 자동으로 만든다
ALIASES = {
    "그랜저": ["그랜져"], "팰리세이드": ["펠리세이드", "팰리", "펠리"], "싼타페": ["산타페"], "쏘렌토": ["소렌토"],
    "쏘나타": ["소나타"], "아반떼": ["아반테"], "투싼": ["투산"], "카니발": ["카니"], "K5": ["케이5"], "K8": ["케이8"], "K3": ["케이3"], "K7": ["케이7"], "K9": ["케이9"],
    "E-클래스": ["E클래스", "이클래스", "E클", "이클"], "S-클래스": ["S클래스", "에스클래스"], "C-클래스": ["C클래스", "씨클"],
    "GLC-클래스": ["GLC"], "GLE-클래스": ["GLE"], "GLB-클래스": ["GLB"], "GLA-클래스": ["GLA"], "A-클래스": ["A클래스"],
    "CLS-클래스": ["CLS"], "모델 Y": ["모델Y"], "모델 3": ["모델3"], "아이오닉 5": ["아이오닉5"], "아이오닉 6": ["아이오닉6"],
    "트랙스": ["트랙스 크로스오버"],
}

# 이 표기 바로 뒤에 오면 다른 낱말이다 ("레이스", "레이저"는 레이가 아님)
NOT_AFTER = {"레이": "스|저|더|싱|크|아웃|어|블|밴|턴", "모닝": "콜|커피"}

# 브랜드 이름과 같아서 브랜드 이야기와 구분되지 않는 모델
AMBIGUOUS = {"제네시스"}


def origin(brand):
    return "국산" if brand in DOMESTIC else "수입"


def apply(cars):
    """매물 표(DataFrame)에 사전을 적용한다: 모델 이름 합치기, 국산·수입, 비어 있는 차종."""
    cars["model_group"] = cars["model_group"].replace(MERGE)
    cars["origin"] = cars["brand"].map(origin)
    missing = cars["body"].isna()
    cars.loc[missing, "body"] = cars.loc[missing, "model_group"].map(BODY)
    return cars


def _plain(name, brand):
    """모델 이름에서 브랜드 접두어와 괄호 속 차대 코드를 뺀 표기."""
    words = name.split()
    for prefix in {brand, brand.split("(")[0], "BMW", "벤츠", "아우디", "테슬라", "포드", "푸조", "포르쉐", "폭스바겐", "볼보",
                   "랜드로버", "렉서스", "토요타", "닛산", "인피니티", "캐딜락", "링컨", "지프", "미니", "피아트", "BYD", "마세라티", "시트로엥·DS"}:
        if words and words[0] == prefix and len(words) > 1:
            words = words[1:]
    return re.sub(r"\s*\([^)]*\)", "", " ".join(words)).strip()


def aliases(name, brand):
    names = {name, _plain(name, brand)} | set(ALIASES.get(name, []))
    if re.fullmatch(r"[\d\s]+", name):  # "508"처럼 숫자뿐인 모델은 "푸조 508"로만 찾는다
        names = {f"{brand} {name}"}
    names |= {n.replace(" ", "") for n in names} | {n.replace("-", "") for n in names}
    # 숫자뿐인 표기("피아트 500"의 "500")는 가격·거리 숫자와 구분되지 않는다
    return sorted(n for n in names if len(n) >= 2 and not re.fullmatch(r"[\d\s.,-]+", n))


def catalog(cars):
    """models 표의 행: 모델마다 제조사, 국산·수입, 차종, 매물 수, 별칭."""
    groups = cars.groupby("model_group").agg(brand=("brand", "first"), origin=("origin", "first"), body=("body", "first"),
                                             n=("id", "count")).reset_index()
    groups["aliases"] = [aliases(m, b) for m, b in zip(groups["model_group"], groups["brand"])]
    return groups


def patterns(models):
    """{모델 이름: 정규식}. 앞이 한글·영문·숫자면 다른 낱말의 일부로 보고 매치하지 않는다."""
    result = {}
    for name, names in models.items():
        if name in AMBIGUOUS or not names:
            continue
        parts = []
        for alias in sorted(names, key=len, reverse=True):
            body = r"\s*".join(re.escape(ch) for ch in alias.replace(" ", ""))
            after = f"(?!{NOT_AFTER[alias]})" if alias in NOT_AFTER else ""
            tail = r"(?![0-9A-Za-z])" if alias[-1].isascii() and alias[-1].isalnum() else ""
            parts.append(body + after + tail)
        result[name] = re.compile(r"(?<![가-힣A-Za-z0-9])(?:" + "|".join(parts) + ")", re.I)
    return result
