"""Non-Latin script from multilingual speech-to-text must never be saved."""
import pytest

from app.services.validation import FieldError, address_line, city, person_name


@pytest.mark.parametrize("fn,val", [
    (address_line, "Block 2, गुलशनिक बाल"),
    (city, "کراچی"),
    (person_name, "दानियाल"),
])
def test_non_latin_rejected_with_spell_prompt(fn, val):
    with pytest.raises(FieldError, match="spell"):
        fn(val)


def test_accented_latin_still_allowed():
    assert person_name("José") == "José"
    assert address_line("12 Calle Peña") == "12 Calle Peña"


def test_email_must_be_ascii():
    from app.services.validation import email
    with pytest.raises(FieldError):
        email("salman.कामरान@gmail.com")
    assert email("Jane.Doe@Example.com").lower() == "jane.doe@example.com"
