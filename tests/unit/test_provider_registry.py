import pytest

from narrateddeck.infrastructure.tts.registry import TtsRegistry

pytestmark = pytest.mark.unit


def test_all_providers_expose_capabilities():
    reg = TtsRegistry()
    for _name, status in reg.statuses().items():
        caps = status.capabilities
        assert caps.provider_name and caps.license and caps.quality_tier in ("draft", "standard", "premium")
        assert isinstance(caps.model_download_mb, int)


def test_fallback_chain_orders():
    reg = TtsRegistry()
    assert reg.fallback_chain("chatterbox", cloning=True)[0] == "chatterbox"
    assert "openvoice" in reg.fallback_chain("chatterbox", cloning=True)
    chain = reg.fallback_chain("kokoro", cloning=False)
    assert chain[-1] == "espeak-ng"          # always a last resort


def test_resolve_for_voice():
    reg = TtsRegistry()
    assert reg.resolve_for_voice("chatterbox:cloned:abc") == "chatterbox"


def test_health_never_raises():
    reg = TtsRegistry()
    for _name, st in reg.statuses().items():
        assert st.health.state.value    # enum, no exception
