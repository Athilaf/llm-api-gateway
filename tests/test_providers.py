import pytest

from app.providers import MockProvider, ProviderError, ProviderRouter


def test_provider_completes_supported_model():
    provider = MockProvider("p1", {"fast-small"})
    result = provider.complete("fast-small", [{"role": "user", "content": "hello there"}])
    assert result.provider == "p1"
    assert result.input_tokens == 2
    assert result.output_tokens == 1


def test_provider_rejects_unsupported_model():
    provider = MockProvider("p1", {"fast-small"})
    with pytest.raises(ProviderError):
        provider.complete("quality-large", [{"role": "user", "content": "hi"}])


def test_provider_rejects_when_unhealthy():
    provider = MockProvider("p1", {"fast-small"}, healthy=False)
    with pytest.raises(ProviderError):
        provider.complete("fast-small", [{"role": "user", "content": "hi"}])


def test_router_falls_back_to_second_provider():
    primary = MockProvider("primary", {"fast-large"}, healthy=False)
    backup = MockProvider("backup", {"fast-large"}, healthy=True)
    router = ProviderRouter([primary, backup])
    result = router.route("fast-large", [{"role": "user", "content": "hi"}])
    assert result.provider == "backup"


def test_router_raises_when_no_provider_supports_model():
    router = ProviderRouter([MockProvider("p1", {"fast-small"})])
    with pytest.raises(ProviderError):
        router.route("quality-large", [{"role": "user", "content": "hi"}])


def test_router_raises_when_all_supporting_providers_fail():
    router = ProviderRouter(
        [
            MockProvider("p1", {"fast-small"}, healthy=False),
            MockProvider("p2", {"fast-small"}, healthy=False),
        ]
    )
    with pytest.raises(ProviderError):
        router.route("fast-small", [{"role": "user", "content": "hi"}])
