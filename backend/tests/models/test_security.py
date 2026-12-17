from app.models.security import Token, TokenPayload


def test_token_model() -> None:
    token = Token(access_token="test_token")
    assert token.access_token == "test_token"
    assert token.token_type == "bearer"


def test_token_payload_defaults() -> None:
    payload = TokenPayload()
    assert payload.sub is None


def test_token_payload_with_values() -> None:
    payload = TokenPayload(sub="user123")
    assert payload.sub == "user123"
