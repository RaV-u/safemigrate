"""Tests for image preprocessing, emergency pre-router, and contact finder."""

from io import BytesIO

from PIL import Image

from carrer_agent.repositories import InMemorySafeMigrateRepository
from carrer_agent.tools.preprocessing import preprocess_image
from carrer_agent.tools.safety import detect_emergency_signal, find_contact


def test_preprocess_image_resizes_and_strips_exif() -> None:
    """Large images are resized and converted to clean in-memory JPEGs."""
    img = Image.new("RGBA", (3200, 2400), color=(255, 0, 0, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")

    processed = preprocess_image(buf.getvalue(), max_dimension=1600)
    with Image.open(BytesIO(processed)) as out:
        assert out.format == "JPEG"
        assert max(out.size) <= 1600
        assert not out.getexif()


def test_detect_emergency_signal_catches_held_passport() -> None:
    """Held passport or distress messages trigger immediate Help Mode."""
    res = detect_emergency_signal("My sponsor took my passport and is not paying me.")
    assert res.is_emergency is True
    assert res.situation_type == "passport_held_abroad"
    assert len(res.matched_signals) >= 1


def test_detect_emergency_signal_ignores_normal_check() -> None:
    """Normal agency check messages do not trigger emergency mode."""
    res = detect_emergency_signal("Please check Lanka Horizon agency in Colombo.")
    assert res.is_emergency is False
    assert res.situation_type is None


def test_find_contact_returns_embassy_and_slbfe() -> None:
    """Country-specific distress returns both the local embassy and SLBFE 1989."""
    repo = InMemorySafeMigrateRepository()
    contacts = find_contact(repo, situation="passport_held_abroad", location="UAE")
    phones = {c.phone for c in contacts}
    assert "1989" in phones
    assert any("UAE" in c.body for c in contacts)
