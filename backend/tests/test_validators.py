import pytest

from validators import is_institutional_email


@pytest.fixture(autouse=True)
def default_domain(monkeypatch):
    monkeypatch.delenv("ALLOWED_EMAIL_DOMAIN", raising=False)


@pytest.mark.parametrize("email", [
    "alumno@ulasalle.edu.pe",
    "  Alumno@ULASALLE.EDU.PE ",
])
def test_acepta_correo_institucional(email):
    assert is_institutional_email(email)


@pytest.mark.parametrize("email", [
    None,
    "",
    "ulasalle.edu.pe",
    "alguien@gmail.com",
    "x@evil-ulasalle.edu.pe",
    "x@ulasalle.edu.pe.evil.com",
    "x@sub.ulasalle.edu.pe",
])
def test_rechaza_lo_demas(email):
    assert not is_institutional_email(email)


def test_dominio_configurable(monkeypatch):
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAIN", "Ejemplo.edu")
    assert is_institutional_email("a@ejemplo.edu")
    assert not is_institutional_email("a@ulasalle.edu.pe")
