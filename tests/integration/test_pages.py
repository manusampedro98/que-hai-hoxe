from datetime import datetime, timezone

import pytest

from app import pages
from app.importers.axenda import map_event
from app.schemas.event import Candidate
from scripts.audit_publication import audit_site


CHECKED = datetime(2026, 10, 28, 12, tzinfo=timezone.utc)
BASE = "/que-hai-hoxe/"
SPACE = {"tid": 123, "nome": "Teatro de proba", "localizacion": {"latitude": 43.36, "lonxitude": -8.41}}


def official_event(**updates):
    row = {
        "id": 12,
        "titulo": "Música & cultura",
        "data": {"dataInicio": "2026-10-28 18:00:00"},
        "dataActualizacion": "2026-10-27 14:00:00",
        "corpo": "Texto editorial da fonte",
        "url": "https://www.cultura.gal/gl/evento/12/8/20",
        "lugarCelebracion": {"nome": SPACE["nome"], "espazoId": "123", "concello": {"nome": "A Coruña"},
                            "localizacion": SPACE["localizacion"]},
    }
    return Candidate.model_validate(map_event(dict(row, **updates)))


def test_public_pages_reuse_templates_and_minimise_data(tmp_path):
    candidate = official_event()
    venues = pages.venue_directory({"listaTermos": [SPACE], "totalResultados": 1})
    catalogue = pages.public_catalogue([candidate], venues, CHECKED)
    event = catalogue["events"][0]
    assert event["category"] == "music"
    assert event["venue"]["coordinates_verified"]
    assert event["source_updated_at"] == "2026-10-27 14:00:00"
    assert {"tickets_url", "provenance", "external_id"}.isdisjoint(event)
    assert event["summary"] == event["description"] == "Texto editorial da fonte"
    assert pages.public_catalogue([candidate], venues, CHECKED)["events"][0]["id"] == event["id"]
    pages.write_site(tmp_path, BASE, catalogue)
    assert audit_site(tmp_path, BASE) == 23
    assert f'as="image" href="{BASE}static/art/costa-atlantica.png"' in (tmp_path / "index.html").read_text(encoding="utf-8")
    detail = (tmp_path / "events" / event["id"] / "index.html").read_text(encoding="utf-8")
    assert "Música &amp; cultura" in detail and "Texto editorial da fonte" in detail
    assert "Requiere inscripción previa" not in detail
    assert '<article class="detail" data-category="music">' in detail
    assert f'href="{BASE}"' in detail
    (tmp_path / "internal.txt").write_text("Solo de uso local", encoding="utf-8")
    with pytest.raises(ValueError, match="lista"):
        audit_site(tmp_path, BASE)


def test_public_registration_and_price_are_independent(tmp_path):
    candidate = official_event(entrada="En colaboración coa biblioteca", corpo=(
        "<p>Sesión de música con xogos para familias.</p><p>Inscricións desde o venres ás 9:00 "
        "no teléfono 988 123 456/457 ou presencialmente.</p><p>Máximo de dúas prazas por chamada.</p>"),
        tipoPublico=[{"nome": "Público infantil"}], tipoEntrada=[
            {"tid": 71, "nome": "Entrada de balde"}, {"tid": 120, "nome": "Inscrición previa"}])
    catalogue = pages.public_catalogue([candidate], {}, CHECKED)
    event = catalogue["events"][0]
    assert event["price"]["type"] == "free" and event["registration_required"]
    assert event["summary"] == "Sesión de música con xogos para familias."
    assert event["audience"] == ["Público infantil"]
    assert "venres ás 9:00" in event["registration_note"] and "prazas por chamada" in event["registration_note"]
    assert "988" not in str(event) and "457" not in event["registration_note"]
    pages.write_site(tmp_path, BASE, catalogue)
    audit_site(tmp_path, BASE)
    html = (tmp_path / "events" / event["id"] / "index.html").read_text(encoding="utf-8")
    assert "Requiere inscripción previa" in html and "Consultar las condiciones en la ficha oficial" in html


@pytest.mark.parametrize("body,tag,required", [
    (None, True, True), (None, False, False),
    ("Non é necesaria a inscrición previa.", False, False),
    ("Inscrición previa opcional.", False, False),
    ("Es obligatoria la inscripción previa.", False, True),
])
def test_registration_requires_positive_evidence(body, tag, required):
    types = [{"tid": 120, "nome": "Inscrición previa"}] if tag else []
    candidate = official_event(corpo=body, tipoEntrada=types)
    event = pages.public_catalogue([candidate], {}, CHECKED)["events"][0]
    assert event["registration_required"] is required
    assert event["price"]["type"] == "unknown"
    if not body:
        assert event["summary"] is None and event["registration_note"] is None


def test_public_source_rejects_contact_and_limits_position():
    candidate = official_event()
    alternate = official_event(id=13, titulo="Contacto: proba@example.org")
    invalid_link = official_event(id=14, url="https://example.org/gl/evento/14")
    changed_venue = dict(SPACE, localizacion={"latitude": 43.2, "lonxitude": -8.41})
    catalogue = pages.public_catalogue([candidate, alternate, invalid_link], {123: changed_venue}, CHECKED)
    assert len(catalogue["events"]) == 1
    venue = catalogue["events"][0]["venue"]
    assert venue == {"municipality": "A Coruña", "name": None, "latitude": None, "longitude": None, "coordinates_verified": False}


def test_summary_skips_schedule_and_booking_keeps_method_and_start():
    candidate = official_event(entrada="Dúas sesións: 17:30 e 18:15 h.", corpo=(
        "<p>Pequenas historias e cancións para descubrir as estacións.</p>"
        "<p>Inscrición obrigatoria por correo a biblioteca@example.org desde o luns.</p>"))
    event = pages.public_catalogue([candidate], {}, CHECKED)["events"][0]
    assert event["summary"] == "Pequenas historias e cancións para descubrir as estacións."
    assert event["registration_required"] and "por correo" in event["registration_note"]
    assert "desde o luns" in event["registration_note"] and "example.org" not in str(event)


def test_public_venues_with_address_as_name_are_kept_in_list_only():
    address = "Rúa das Probas, 1"
    location = {"nome": address, "espazoId": "123", "concello": {"nome": "A Coruña"},
                "localizacion": SPACE["localizacion"]}
    candidate = official_event(lugarCelebracion=location)
    catalogue = pages.public_catalogue([candidate], {123: dict(SPACE, nome=address)}, CHECKED)
    venue = catalogue["events"][0]["venue"]
    assert venue["municipality"] == "A Coruña"
    assert venue["name"] is None and venue["latitude"] is None


def test_failed_refresh_writes_nothing_and_keeps_previous_files(tmp_path, monkeypatch):
    def unavailable(**options):
        raise pages.SourceError("Fuente no disponible")

    monkeypatch.setattr(pages, "fetch_axenda", unavailable)
    previous = tmp_path / "published.html"
    previous.write_bytes(b"last build")
    output = tmp_path / "next"
    with pytest.raises(SystemExit) as error:
        pages.main(["--output", str(output)])
    assert error.value.code == 1
    assert not output.exists()
    assert previous.read_bytes() == b"last build"
