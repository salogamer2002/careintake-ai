"""Deterministic field validation + normalisation — the single source of truth.

Used by BOTH the REST API (via Pydantic) and the voice agent tools, so a value
the agent accepts is exactly a value the API would accept. Error messages are
written to be read aloud by the agent ("say it back to the caller") as well as
returned by the API.

Every validator: (raw value) -> normalised value, or raises FieldError.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Callable

from email_validator import EmailNotValidError, validate_email


class FieldError(ValueError):
    pass


REQUIRED_FIELDS = (
    "first_name", "last_name", "date_of_birth", "sex", "phone_number",
    "address_line_1", "city", "state", "zip_code",
)
OPTIONAL_FIELDS = (
    "email", "address_line_2", "insurance_provider", "insurance_member_id",
    "preferred_language", "emergency_contact_name", "emergency_contact_phone",
)
ALL_FIELDS = REQUIRED_FIELDS + OPTIONAL_FIELDS

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
    "PR": "Puerto Rico", "GU": "Guam", "VI": "U.S. Virgin Islands", "AS": "American Samoa",
    "MP": "Northern Mariana Islands",
}
_STATE_BY_NAME = {v.lower(): k for k, v in US_STATES.items()} | {
    "washington dc": "DC", "washington d.c.": "DC", "d.c.": "DC", "virgin islands": "VI",
}

# Letters (incl. accented), with single hyphens / apostrophes / spaces between parts.
_NAME_RE = re.compile(r"^[A-Za-zÀ-ÖØ-öø-ÿ]+(?:[ '\-’][A-Za-zÀ-ÖØ-öø-ÿ]+)*$")
_ZIP_RE = re.compile(r"^\d{5}(?:-\d{4})?$")
_MEMBER_ID_RE = re.compile(r"^[A-Z0-9]{3,30}$")

_SEX_SYNONYMS = {
    "male": "Male", "m": "Male", "man": "Male", "masculino": "Male", "hombre": "Male",
    "female": "Female", "f": "Female", "woman": "Female", "femenino": "Female", "mujer": "Female",
    "other": "Other", "non-binary": "Other", "nonbinary": "Other", "non binary": "Other", "otro": "Other",
    "decline to answer": "Decline to Answer", "decline": "Decline to Answer",
    "prefer not to say": "Decline to Answer", "prefer not to answer": "Decline to Answer",
    "rather not say": "Decline to Answer", "no answer": "Decline to Answer",
    "prefiero no decir": "Decline to Answer",
}


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def _smart_case(value: str) -> str:
    """Respect deliberate casing (McDonald, DeShawn) but fix ALL CAPS / all lower."""
    value = value.replace("’", "'")
    if value.isupper() or value.islower():
        return re.sub(r"(^|[ \-'.])([a-zà-öø-ÿ])", lambda m: m.group(1) + m.group(2).upper(), value.lower())
    return value


# Records are stored in English (Latin) letters. Multilingual speech-to-text can write a spoken
# place name in another script (e.g. Urdu/Hindi speech -> Devanagari); reject that so the agent
# asks the caller to spell it instead of saving text the clinic can't read or mail to.
_NON_LATIN = re.compile(r"[^\x00-\x7FÀ-ÖØ-öø-ÿ’‘“”–—]")


def _latin_only(v: str, label: str) -> str:
    if _NON_LATIN.search(v):
        raise FieldError(f"Part of the {label} came through in a non-English script. "
                         f"Please ask the caller to spell that part letter by letter in English.")
    return v


def person_name(value: Any, label: str = "name") -> str:
    v = _latin_only(_clean(value), label)
    # Callers often spell: "D-A-V-I-S" or "D A V I S" -> "Davis"
    if re.fullmatch(r"(?:[A-Za-z][ \-.]){2,}[A-Za-z]", v):
        v = re.sub(r"[ \-.]", "", v)
    if not 1 <= len(v) <= 50:
        raise FieldError(f"The {label} must be between 1 and 50 characters.")
    if not _NAME_RE.match(v):
        raise FieldError(f"The {label} can only contain letters, hyphens, and apostrophes.")
    return _smart_case(v)


def date_of_birth(value: Any) -> date:
    if isinstance(value, datetime):
        parsed = value.date()
    elif isinstance(value, date):
        parsed = value
    else:
        v = _clean(value)
        parsed = None
        for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y", "%m.%d.%Y", "%B %d, %Y", "%B %d %Y", "%b %d, %Y", "%b %d %Y"):
            try:
                parsed = datetime.strptime(v, fmt).date()
                break
            except ValueError:
                continue
        if parsed is None:
            raise FieldError("That doesn't look like a real date. Please give the month, day, and four-digit year.")
    today = date.today()
    if parsed > today:
        raise FieldError("The date of birth can't be in the future.")
    if parsed.year < today.year - 125:
        raise FieldError("That birth year seems too far in the past. Could you confirm the year?")
    return parsed


def sex(value: Any) -> str:
    v = _clean(value).lower()
    if v in _SEX_SYNONYMS:
        return _SEX_SYNONYMS[v]
    raise FieldError("Sex must be male, female, other, or decline to answer.")


def us_phone(value: Any, label: str = "phone number") -> str:
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise FieldError(f"The {label} needs to be a 10-digit U.S. number, including area code. I heard {len(digits)} digits.")
    if digits[0] in "01" or digits[3] in "01":
        raise FieldError(f"That {label} isn't a valid U.S. number. Area codes and exchanges can't start with 0 or 1.")
    return digits


def email(value: Any) -> str:
    v = _clean(value).lower()
    # Spoken emails: "jane dot doe at gmail dot com"
    v = re.sub(r"\s+at\s+", "@", v)
    v = re.sub(r"\s+dot\s+", ".", v)
    v = v.replace(" ", "")
    try:
        # ASCII-only: international (SMTPUTF8) addresses would let non-English script through.
        return validate_email(v, check_deliverability=False, allow_smtputf8=False).normalized
    except EmailNotValidError:
        raise FieldError("That email address doesn't look valid. Could you spell it out?") from None


def address_line(value: Any, label: str = "street address", required: bool = True) -> str:
    v = _latin_only(_clean(value), label)
    if not v:
        raise FieldError(f"The {label} can't be empty.")
    if len(v) > 200:
        raise FieldError(f"The {label} is too long.")
    if required and not re.search(r"[A-Za-z]", v):
        raise FieldError(f"The {label} should include a street name.")
    return v


def city(value: Any) -> str:
    v = _latin_only(_clean(value), "city")
    if not 1 <= len(v) <= 100:
        raise FieldError("The city must be between 1 and 100 characters.")
    if not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ .'\-]+", v):
        raise FieldError("The city name can only contain letters, spaces, periods, hyphens, and apostrophes.")
    return _smart_case(v)


def state(value: Any) -> str:
    v = _clean(value)
    up = v.upper().replace(".", "")
    if up in US_STATES:
        return up
    if v.lower() in _STATE_BY_NAME:
        return _STATE_BY_NAME[v.lower()]
    raise FieldError("That isn't a valid U.S. state. Please say the state name or its two-letter abbreviation.")


def zip_code(value: Any) -> str:
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 9:
        return f"{digits[:5]}-{digits[5:]}"
    v = _clean(value)
    if len(digits) == 5 and _ZIP_RE.match(digits):
        return digits
    if _ZIP_RE.match(v):
        return v
    raise FieldError("The ZIP code needs to be five digits, or five plus four.")


def free_text(max_len: int, label: str) -> Callable[[Any], str]:
    def _v(value: Any) -> str:
        v = _latin_only(_clean(value), label)
        if not v:
            raise FieldError(f"The {label} can't be empty.")
        if len(v) > max_len:
            raise FieldError(f"The {label} must be {max_len} characters or fewer.")
        if re.search(r"[<>{}]", v):
            raise FieldError(f"The {label} contains characters that aren't allowed.")
        return v
    return _v


def member_id(value: Any) -> str:
    v = re.sub(r"[\s\-]", "", str(value)).upper()
    if not _MEMBER_ID_RE.match(v):
        raise FieldError("The insurance member ID should be 3 to 30 letters and numbers.")
    return v


def language(value: Any) -> str:
    v = _clean(value)
    if not v:
        return "English"
    if not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ ()\-]{2,50}", v):
        raise FieldError("Please tell me the preferred language by name, for example English or Spanish.")
    aliases = {"espanol": "Spanish", "español": "Spanish", "ingles": "English", "inglés": "English"}
    return aliases.get(v.lower(), _smart_case(v))


def contact_name(value: Any) -> str:
    v = _clean(value)
    if not 1 <= len(v) <= 100 or not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ .'\-’]+", v):
        raise FieldError("The emergency contact's name can only contain letters, spaces, hyphens, and apostrophes.")
    return _smart_case(v)


VALIDATORS: dict[str, Callable[[Any], Any]] = {
    "first_name": lambda v: person_name(v, "first name"),
    "last_name": lambda v: person_name(v, "last name"),
    "date_of_birth": date_of_birth,
    "sex": sex,
    "phone_number": us_phone,
    "email": email,
    "address_line_1": address_line,
    "address_line_2": lambda v: address_line(v, "apartment or unit", required=False),
    "city": city,
    "state": state,
    "zip_code": zip_code,
    "insurance_provider": free_text(100, "insurance provider"),
    "insurance_member_id": member_id,
    "preferred_language": language,
    "emergency_contact_name": contact_name,
    "emergency_contact_phone": lambda v: us_phone(v, "emergency contact's phone number"),
}


def validate_fields(raw: dict[str, Any], *, partial: bool) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate a dict of fields. Returns (clean_values, errors_by_field).

    `None`/"" for an optional field clears it. Unknown keys are ignored by the
    caller (Pydantic forbids them on the API side).
    """
    clean: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for field, value in raw.items():
        if field not in VALIDATORS:
            continue
        if value is None or (isinstance(value, str) and not value.strip()):
            if field in REQUIRED_FIELDS:
                errors[field] = f"{field.replace('_', ' ').capitalize()} is required."
            else:
                clean[field] = "English" if field == "preferred_language" else None
            continue
        try:
            clean[field] = VALIDATORS[field](value)
        except FieldError as exc:
            errors[field] = str(exc)
    if not partial:
        for field in REQUIRED_FIELDS:
            if field not in raw and field not in errors:
                errors[field] = f"{field.replace('_', ' ').capitalize()} is required."
    return clean, errors
