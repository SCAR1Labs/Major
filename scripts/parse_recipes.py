import re
import csv
from collections import Counter

CSV_PATH = r"C:\Users\lenovo\Downloads\Recipies\Final_recipe\cuisine_updated.csv"

UNITS = (
    r"tablespoons?|tbsp|teaspoons?|tsp|cups?|grams?|gms?|g|kg|kilograms?|ml|litres?|liters?|l|"
    r"inch(?:es)?|cloves?|pods?|sprigs?|bunches?|bunch|pinch(?:es)?|handfuls?|pieces?|pcs?|slices?|"
    r"stalks?|stems?|leaves?|leaf|strands?|drops?|dash(?:es)?|fistfuls?|cans?|packets?|tb|ts|"
    r"small|medium|large|big|whole|fresh|ripe|raw|dried|dry|thin|thick|medium-sized|small-sized|large-sized"
)

HEADER_PAT = re.compile(
    r"^(for\s+(the\s+)?|to\s+(serve|garnish|grind|make|roast|temper|marinate|stuff|assemble|coat|dust|drizzle|prepare|cook|blend|dry\s+roast|saute|fry|boil|steam|brush|grease|top|finish|mix|dip|soak)|"
    r"other\s+ingredients|ingredients\s+for|garnish|serving|optional|marinade|seasoning|tempering|tadka|masala\s+paste|spice\s+powder|wet\s+ingredients|dry\s+ingredients|base|filling|stuffing|gravy|sauce|paste|dressing|chutney|topping|batter|dough|crust|frosting|glaze|syrup|stock|broth|salads?)\b",
    re.I,
)

# Careful line normalization that preserves primary ingredient name AND keeps parens for accurate matching
def clean_line(raw):
    s = raw.replace("\t", " ").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return None
    # Skip obvious section headers ending with ':' or starting with 'for '
    if s.endswith(":"):
        return None
    low = s.lower()
    if HEADER_PAT.match(low) and not re.match(r"^\d", low):
        return None
    # Cut prep descriptions after comma or semicolon
    s = re.split(r"[,;]", s)[0].strip()
    if not s:
        return None
    # Strip trailing parentheticals like "(100 grams)" or "(adjust to taste)" but keep alias parens
    s = re.sub(r"\([^)]*(?:\d|taste|optional|required|needed|used|prefer|choice|adjust|brand|approx)[^)]*\)", "", s, flags=re.I).strip()
    # Strip leading quantities like "1-1/2", "1/2", "2 to 3", "1 1/2", "2.5", "few", "a"
    s = re.sub(r"^(?:about|approx\.?|around|roughly)?\s*(?:\d+\s*[-/to]+\s*\d+(?:/\d+)?|\d+(?:\s+\d+/\d+)?|\d+(?:\.\d+)?|¼|½|¾|⅓|⅔|a\s+few|few|a\s+pinch\s+of|pinch\s+of|a|an|some|handful\s+of|couple\s+of)\s+", "", s, flags=re.I).strip()
    # Repeatedly strip leading unit/size words (but stop if it leaves empty string!)
    for _ in range(4):
        m = re.match(rf"^(?:{UNITS})\b\s*(?:of\s+)?", s, flags=re.I)
        if m and len(s[m.end():].strip()) >= 2:
            s = s[m.end():].strip()
        else:
            break
    # Strip leading "of " or "- " or "or "
    s = re.sub(r"^(?:of\s+|-\s*)", "", s, flags=re.I).strip()
    # Normalize internal spacing
    s = re.sub(r"\s+", " ", s).strip(" -.")
    if len(s) < 2:
        return None
    # Filter remaining headers like "To serve" or "For the tadka"
    if re.match(r"^(for\s+|to\s+)", s, flags=re.I) and len(s.split()) <= 5:
        return None
    return s.lower()

# Extract canonical key (keeping main text before parentheses, or inspecting synonyms)
def base_key(name):
    # strip parens content
    b = re.sub(r"\s*\([^)]*\)", "", name).strip()
    # strip trailing " - ..." or " / ..."
    b = re.split(r"\s+-\s+", b)[0].strip()
    return b

recipe_counts_full = Counter()
recipe_counts_base = Counter()
examples_for_base = {}
total_recipes = 0

with open(CSV_PATH, "r", encoding="utf-8", errors="replace") as f:
    reader = csv.DictReader(f)
    for row in reader:
        ing = row.get("ingredients") or ""
        total_recipes += 1
        seen_full = set()
        seen_base = set()
        for line in ing.splitlines():
            c = clean_line(line)
            if not c:
                continue
            seen_full.add(c)
            b = base_key(c)
            if b:
                seen_base.add(b)
                if b not in examples_for_base:
                    examples_for_base[b] = Counter()
                examples_for_base[b][c] += 1
        for x in seen_full:
            recipe_counts_full[x] += 1
        for x in seen_base:
            recipe_counts_base[x] += 1

print(f"Total recipes parsed: {total_recipes}")
print(f"Unique cleaned ingredient names (full): {len(recipe_counts_full)}")
print(f"Unique base ingredient names: {len(recipe_counts_base)}")

print("\n=== TOP 180 BASE INGREDIENTS (by # of recipes containing them) ===")
for i, (b, cnt) in enumerate(recipe_counts_base.most_common(180), start=1):
    top_var = examples_for_base[b].most_common(1)[0][0]
    pct = cnt / total_recipes * 100
    print(f"{i:3d}. {b:40s} | {cnt:4d} ({pct:4.1f}%) | ex: {top_var}")
