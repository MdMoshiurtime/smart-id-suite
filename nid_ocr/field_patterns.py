\
# Canonical labels we look for (Bangla + English), grouped per field.
FIELD_LABELS = {
    "name": ["name", "নাম"],
    "father": ["father", "father's name", "পিতা", "পিতার", "পিতার নাম", "বাবা"],
    "mother": ["mother", "মাতা", "মাতার", "মাতার নাম", "মা"],
    "dob": ["date of birth", "dob", "জন্ম তারিখ", "জন্মতারিখ", "জন্ম", "জন্ম সন"],
    "nid": ["nid", "nid no", "id no", "national id", "জাতীয় পরিচয়পত্র", "জাতীয় পরিচয়পত্র",
            "জাতীয় পরিচয়পত্র নং", "জাতীয় পরিচয়পত্র নম্বর", "পরিচয়পত্র নং"]
}

# Regex for values
REGEX = {
    # 10–17 digits, allow spaces/hyphens inside groups
    "nid": r"(?<!\d)(?:\d[ \-]?){10,17}\b",
    # Matches: 08 Jul 1982, 08/07/1982, 8-7-1982, etc. (hyphen placed first in class so it’s literal)
    "dob": r"\b(\d{1,2}[-/ ](?:\d{1,2}|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[-/ ]\d{2,4})\b"
}

MONTHS = {
    "jan": "01","feb": "02","mar": "03","apr": "04","may": "05","jun": "06",
    "jul": "07","aug": "08","sep": "09","oct": "10","nov": "11","dec": "12"
}
