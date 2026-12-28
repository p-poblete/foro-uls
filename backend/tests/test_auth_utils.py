"""Validación del access token y reglas de acceso, sin red ni bases de datos."""
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from flask import Flask, g

import auth_utils

AUDIENCE = "https://api.test"
ISSUER = "https://tenant.test/"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def auth0(monkeypatch):
    # Sustituye la descarga de JWKS por la llave pública generada aquí.
    jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key=KEY.public_key()))
    monkeypatch.setattr(auth_utils, "_jwk_client", jwks)
    monkeypatch.setattr(auth_utils, "AUTH0_AUDIENCE", AUDIENCE)
    monkeypatch.setattr(auth_utils, "_ISSUER", ISSUER)
    monkeypatch.delenv("AUTH0_ROLES_CLAIM", raising=False)


def token(key=KEY, **overrides):
    claims = {"sub": "u1", "aud": AUDIENCE, "iss": ISSUER, "exp": time.time() + 60}
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="RS256")


def request_with(access_token=None):
    headers = {"Authorization": f"Bearer {access_token}"} if access_token else {}
    return Flask(__name__).test_request_context(headers=headers)


def test_token_valido():
    assert auth_utils.verify_access_token(token())["sub"] == "u1"


@pytest.mark.parametrize("bad", [
    token(exp=time.time() - 60),
    token(aud="https://otra-api.test"),
    token(iss="https://otro-tenant.test/"),
    token(key=OTHER_KEY),
    jwt.encode({"sub": "u1", "aud": AUDIENCE, "iss": ISSUER}, "x" * 32, algorithm="HS256"),
    "no-es-un-jwt",
    "",
    None,
], ids=["expirado", "audiencia", "emisor", "firma", "hs256", "basura", "vacio", "none"])
def test_token_invalido(bad):
    assert auth_utils.verify_access_token(bad) is None


@pytest.mark.parametrize("roles, expected", [
    (["moderator"], True),
    (["student"], False),
    ([], False),
])
def test_rol_moderador(roles, expected):
    with request_with(token(**{"https://readuls/roles": roles})):
        assert auth_utils.is_moderator() is expected


def test_require_auth_sin_token_responde_401():
    with request_with():
        _, status = auth_utils.require_auth(lambda: "ok")()
    assert status == 401


@pytest.mark.parametrize("owner_id, roles, allowed", [
    (1, [], True),
    (2, [], False),
    (2, ["moderator"], True),
])
def test_dueno_o_moderador(owner_id, roles, allowed):
    with request_with(token(**{"https://readuls/roles": roles})):
        g.current_user = SimpleNamespace(id=1)
        response = auth_utils.forbid_unless_owner_or_moderator(owner_id)
    assert (response is None) is allowed


@pytest.mark.parametrize("visibility, user, allowed", [
    ("public", None, True),
    ("restricted", None, True),
    ("private", None, False),
    ("private", SimpleNamespace(id=7), True),  # dueño
])
def test_privacidad_de_comunidad(monkeypatch, visibility, user, allowed):
    monkeypatch.setattr(auth_utils, "current_user", lambda: user)
    community = SimpleNamespace(id=1, owner_id=7, visibility=visibility)
    with request_with():
        assert auth_utils.can_view_community(community) is allowed
