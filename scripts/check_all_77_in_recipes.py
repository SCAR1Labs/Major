import re
import csv
from collections import Counter

CSV_PATH = r"C:\Users\lenovo\Downloads\Recipies\Final_recipe\cuisine_updated.csv"
rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8", errors="replace")))
print(f"Total recipes in cuisine_updated.csv: {len(rows)}")

eng_rows = [r for r in rows if not re.search(r"[\u0900-\u097F]", r.get("ingredients", ""))]
hin_rows = [r for r in rows if re.search(r"[\u0900-\u097F]", r.get("ingredients", ""))]
print(f"  English: {len(eng_rows)} | Hindi (Devanagari): {len(hin_rows)}")

# Search across name + ingredients + description? No, user said "ingredients columns" -> strictly ingredients column!
def count_both(pat_en, pat_hi=None):
    re_en = re.compile(pat_en, re.I) if pat_en else None
    re_hi = re.compile(pat_hi) if pat_hi else None
    ec = 0
    hc = 0
    for r in eng_rows:
        ing = r.get("ingredients", "")
        if re_en and re_en.search(ing):
            ec += 1
    for r in hin_rows:
        ing = r.get("ingredients", "")
        if (re_en and re_en.search(ing)) or (re_hi and re_hi.search(ing)):
            hc += 1
    return ec, hc, ec + hc

# 49 EXISTING CLASSES (standardized names without underscores)
existing_49 = [
    ("apple", r"\bapples?\b(?!\s*cider|\s*juice|\s*vinegar)", r"सेब"),
    ("avocado", r"\bavocados?\b", r"एवोकाडो|एवोकैडो|मक्खन\s*फल"),
    ("banana", r"\bbananas?\b(?!\s*flower|\s*blossom|\s*stem|\s*leaf|\s*leaves)", r"केला|केले"),
    ("beetroot", r"\bbeetroots?\b|\bbeets?\b", r"चुकंदर|चुकन्दर"),
    ("blackberry", r"\bblackberr(?:y|ies)\b", r"ब्लैकबेरी"),
    ("blueberry", r"\bblueberr(?:y|ies)\b", r"ब्लूबेरी"),
    ("brinjal", r"\bbrinjals?\b|\beggplants?\b|\bbaingan\b|\baubergine\b", r"बैंगन|बैगन"),
    ("broccoli", r"\bbroccoli\b", r"ब्रोकोली|ब्रोकली"),
    ("cabbage", r"\bcabbage\b", r"पत्ता\s*गोभी|पत्तागोभी|बंद\s*गोभी"),
    ("capsicum", r"\bcapsicum\b|\bbell\s*peppers?\b|\bshimla\s*mirch\b", r"शिमला\s*मिर्च"),
    ("carrot", r"\bcarrots?\b|\bgajar\b", r"गाजर"),
    ("cauliflower", r"\bcauliflower\b|\bgobi\b(?!\s*manchurian)", r"फूल\s*गोभी|फूलगोभी|गोभी(?!.*पत्ता)"),
    ("red chilli (prev chilli pepper)", r"\b(?:dry|dried|whole|kashmiri|byadagi)?\s*red\s+chill?i(?:es)?\b(?!\s+powder)", r"लाल\s*मिर्च(?!\s*पाउडर)"),
    ("corn", r"\bcorn\b(?!\s*flour|\s*starch|\s*oil|\s*syrup|\s*flakes)", r"मक्का|मक्के|भुट्टा|कॉर्न|स्वीट\s*कॉर्न"),
    ("cucumber", r"\bcucumbers?\b|\bkheera\b|\bkakdi\b", r"खीरा|ककड़ी|ककड़ी"),
    ("dates", r"\bdates?\b|\bkhajoor\b|\bkhajur\b", r"खजूर"),
    ("dragonfruit", r"\bdragon\s*fruits?\b|\bpitaya\b", r"ड्रैगन\s*फ्रूट"),
    ("fig", r"\bfigs?\b|\banjeer\b", r"अंजीर"),
    ("garlic", r"\bgarlic\b(?!\s*powder)", r"लहसुन|लहसून"),
    ("ginger", r"\bginger\b(?!\s*powder)", r"अदरक"),
    ("grapes", r"\bgrapes?\b(?!\s*seed|\s*juice)", r"अंगूर"),
    ("guava", r"\bguavas?\b|\bamrood\b", r"अमरूद"),
    ("jalapeno", r"\bjalap?enos?\b", r"जलापिनो|हालापीनो"),
    ("kiwi", r"\bkiwis?\b", r"कीवी"),
    ("lemon", r"\blemons?\b|\blimes?\b|\bnimbu\b", r"नींबू|नीबू"),
    ("lettuce", r"\blettuce\b", r"लेट्यूस|सलाद\s*पत्ता"),
    ("mango", r"\bmangos?\b|\bmangoes\b|\baam\b(?!\s*chur|\s*papad)", r"आम(?!चूर|चुर)"),
    ("mushroom", r"\bmushrooms?\b", r"मशरूम|मशरुम"),
    ("okra", r"\bokra\b|\bbhindi\b|\blady\s*fingers?\b|\bladies\s*finger\b", r"भिंडी|भिन्डी"),
    ("olive", r"\bolives?\b(?!\s*oil)", r"जैतून(?!.*तेल)"),
    ("onion", r"\bonions?\b(?!\s*seeds|\s*powder)", r"प्याज|प्याज़"),
    ("orange", r"\boranges?\b(?!\s*peel|\s*zest|\s*juice)", r"संतरा|संतरे"),
    ("paprika", r"\bpaprika\b", r"पैप्रिका"),
    ("peanuts", r"\bpeanuts?\b|\bgroundnuts?\b|\bmoongphali\b", r"मूंगफली|मूंगफली|मूँगफली"),
    ("pear", r"\bpears?\b|\bnashpati\b", r"नाशपाती"),
    ("peas", r"\bpeas?\b|\bmatar\b(?!\s*paneer)", r"मटर"),
    ("pineapple", r"\bpineapples?\b|\bananas\b", r"अनानास"),
    ("pomegranate", r"\bpomegranates?\b|\banar\b(?!\s*dana)", r"अनार(?!दाना)"),
    ("potato", r"\bpotato(?:es)?\b|\baloo\b", r"आलू"),
    ("pumpkin", r"\bpumpkins?\b|\bkaddu\b", r"कद्दू"),
    ("radish", r"\bradd?ish(?:es)?\b|\bmooli\b|\bmullangi\b", r"मूली"),
    ("rambutan", r"\brambutan\b", r"रामबुतान"),
    ("soy beans", r"\bsoy\s*beans?\b|\bsoya\s*beans?\b|\bsoya\s*chunks?\b", r"सोयाबीन|सोया\s*बीन"),
    ("spinach", r"\bspinach\b|\bpalak\b", r"पालक"),
    ("strawberry", r"\bstrawberr(?:y|ies)\b", r"स्ट्रॉबेरी|स्ट्राबेरी"),
    ("sweet potato", r"\bsweet\s*potato(?:es)?\b|\bshakarkandi\b", r"शकरकंद|शकरकंदी"),
    ("tomato", r"\btomato(?:es)?\b(?!\s*puree|\s*sauce|\s*ketchup|\s*paste)", r"टमाटर(?!\s*प्यूरी|\s*सॉस)"),
    ("turnip", r"\bturnips?\b|\bshalgam\b", r"शलजम|शलगम"),
    ("watermelon", r"\bwatermelons?\b|\btarbuj\b", r"तरबूज"),
]

# 28 APIFY CLASSES
apify_28 = [
    ("amaranth leaves", r"\bamaranth\b|\bthotakura\b|\bchaulai\b", r"चौलाई|लाल\s*साग"),
    ("amla", r"\bamla\b|\bindian\s*gooseberr(?:y|ies)\b", r"आंवला|आँवला|आवला"),
    ("ash gourd", r"\bash\s*gourd\b|\bpetha\b|\bwinter\s*melon\b", r"सफेद\s*कद्दू|पेठा"),
    ("banana flower", r"\bbanana\s*(?:flower|blossom)\b", r"केले\s*के\s*फूल|केले\s*का\s*फूल"),
    ("cluster beans", r"\bcluster\s*beans?\b|\bgavar\b|\bguar\s*phali\b", r"ग्वार|गवार"),
    ("colocasia", r"\bcolocasia\b|\barbi\b|\btaro\s*root\b", r"अरबी|अरवी"),
    ("coriander leaves", r"\bcoriander\s*(?:\([^)]*\))?\s*leaves?\b|\bcilantro\b|\bhara\s*dhania\b", r"हरा\s*धनिया|हरी\s*धनिया|धनिया\s*पत्ता"),
    ("curry leaves", r"\bcurry\s*leaves?\b|\bkadi\s*patta\b", r"करी\s*पत्ता|कड़ी\s*पत्ता|कड़ी\s*पत्ता|मीठी\s*नीम"),
    ("custard apple", r"\bcustard\s*apple\b|\bsitaphal\b", r"सीताफल|शरीफा"),
    ("drumstick", r"\bdrumsticks?\b(?!\s*leaves)|\bmoringa\s*pods?\b", r"सहजन|सहिजन|मोरिंगा"),
    ("egg", r"\beggs?\b(?!\s*plant)", r"अंडा|अंडे|अण्डा"),
    ("fenugreek leaves", r"\bfenugreek\s*leaves?\b|\bmethi\s*leaves?\b|\bkasuri\s*methi\b", r"मेथी(?!\s*दाना)|कसूरी\s*मेथी"),
    ("jamun", r"\bjamun\b|\bjava\s*plum\b", r"जामुन"),
    ("litchi", r"\blitchi\b|\blychee\b", r"लीची"),
    ("mint leaves", r"\bmint\s*(?:\([^)]*\))?\s*leaves?\b|\bpudina\b", r"पुदीना|पुदिना"),
    ("paneer", r"\bpaneer\b|\bcottage\s*cheese\b", r"पनीर"),
    ("raw banana", r"\braw\s*bananas?\b|\bplantains?\b|\bgreen\s*bananas?\b", r"कच्चा\s*केला|कच्चे\s*केले"),
    ("raw jackfruit", r"\bjackfruit\b|\bkathal\b", r"कटहल"),
    ("raw mango", r"\braw\s*mangos?\b|\braw\s*mangoes\b|\bkairi\b|\bmango\s*\(raw\)|\bgreen\s*mango\b", r"कच्चा\s*आम|कच्चे\s*आम|कैरी"),
    ("red chilli", r"\b(?:dry|dried|whole|kashmiri|byadagi)?\s*red\s+chill?i(?:es)?\b(?!\s+powder)", r"लाल\s*मिर्च(?!\s*पाउडर)"),
    ("ridge gourd", r"\bridge\s*gourd\b|\bturai\b|\btori\b", r"तोरई|तुराई|तुरई|नेनुआ"),
    ("sapota", r"\bsapota\b|\bchikoo\b|\bchiku\b", r"चीकू"),
    ("snake gourd", r"\bsnake\s*gourd\b|\bchichinda\b|\bpadwal\b", r"चिचिंडा|पडवल"),
    ("spring onion", r"\bspring\s*onions?\b|\bgreen\s*onions?\b", r"हरा\s*प्याज|हरी\s*प्याज"),
    ("tamarind", r"\btamarind\b|\bimli\b", r"इमली"),
    ("tindora", r"\btindora\b|\bivy\s*gourd\b|\bkovakkai\b|\bkundru\b", r"कुंदरू|टिंडोरा"),
    ("turmeric root", r"\bturmeric\s*root\b|\bfresh\s*turmeric\b|\braw\s*turmeric\b|\bturmeric\s*rhizome\b", r"कच्ची\s*हल्दी|ताजी\s*हल्दी"),
    ("yam", r"\byam\b|\bsuran\b|\belephant\s*foot\s*yam\b|\belephant\s*yam\b", r"जिमीकंद|सूरन"),
]

print("\n=== 49 EXISTING CLASSES: RECIPE PRESENCE (4,466 total) ===")
zero_ex = []
for name, pen, phi in existing_49:
    ec, hc, tc = count_both(pen, phi)
    if tc == 0:
        zero_ex.append(name)
    print(f"  {name:32s} | EN={ec:4d} HI={hc:4d} TOT={tc:4d}")

print(f"\nExisting classes with ZERO recipes: {zero_ex}")

print("\n=== 28 APIFY CLASSES: RECIPE PRESENCE (4,466 total) ===")
zero_ap = []
for name, pen, phi in apify_28:
    ec, hc, tc = count_both(pen, phi)
    if tc == 0:
        zero_ap.append(name)
    print(f"  {name:32s} | EN={ec:4d} HI={hc:4d} TOT={tc:4d}")

print(f"\nApify classes with ZERO recipes: {zero_ap}")

# Also check top Hindi ingredients to see if ANY unique regional ingredient wasn't in English top 50
hi_tokens = Counter()
for r in hin_rows:
    for ln in r.get("ingredients", "").splitlines():
        s = re.sub(r"\s+", " ", ln.replace("\t", " ")).strip()
        if not s or not re.search(r"[\u0900-\u097F]", s):
            continue
        s = re.split(r"[,;]", s)[0].strip()
        s = re.sub(r"^[\d\s/.-]+", "", s).strip()
        s = re.sub(r"^(?:कप|बड़े|बड़ा|बड़े|छोटा|छोटे|चमच्च|चम्मच|इंच|ग्राम|चुटकी|स्वाद\s*अनुसार|स्वादानुसार|आवश्यकतानुसार)\s+", "", s).strip()
        s = re.sub(r"^(?:चमच्च|चम्मच)\s+", "", s).strip()
        if len(s) >= 2:
            hi_tokens[s] += 1

print("\n=== TOP 45 HINDI INGREDIENT TOKENS (sanity check) ===")
for k, v in hi_tokens.most_common(45):
    print(f"  {v:4d}  {k}")
