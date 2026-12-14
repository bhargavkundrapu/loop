"""Backend API, model registry, translation fallback, and privacy tests."""

from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient

from app.main import app, engine, store, translator
from app.recognition.engine import RecognitionEngine

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["app"] == "LOOP"


def test_invalid_model_path_reports_not_loaded(tmp_path: Path):
    eng = RecognitionEngine()
    ok = eng.load_model(tmp_path / "missing.pth", tmp_path / "missing.json")
    assert ok is False
    assert eng.loaded is False
    assert eng.load_error is not None
    assert eng.health_check()["loaded"] is False


def test_dictionary_and_vocabulary():
    resp = client.get("/api/dictionary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 50
    assert "items" in data


def test_gloss_to_english_local_fallback():
    resp = client.post(
        "/api/translate/gloss-to-english",
        json={"glosses": ["hello", "goodmorning"], "request_id": 7, "use_cloud_ai": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["source"] == "local"
    assert data["request_id"] == 7
    assert "hello" in data["englishSentence"].lower()


def test_gemini_failure_falls_back_gracefully(monkeypatch):
    monkeypatch.setattr(translator, "is_configured", lambda: True)

    def _fail_client():
        raise RuntimeError("Simulated quota exhausted")

    monkeypatch.setattr(translator, "_get_client", _fail_client)
    translator._cooldown_until = 0.0
    res = translator.gloss_to_english(["thankyou"], request_id=3, use_cloud_ai=True)
    assert res.source == "local"
    assert "thank you" in res.englishSentence.lower()


def test_english_to_isl_constrained_vocabulary():
    resp = client.post(
        "/api/translate/english-to-isl",
        json={"text": "Hello, thank you astronaut", "use_cloud_ai": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "hello" in data["glosses"]
    assert "thankyou" in data["glosses"]
    assert "astronaut" in data["unsupportedWords"]
    assert data["needsReview"] is True


def test_history_privacy_consent_and_crud():
    store.clear_history()
    # Without consent -> 403
    r_deny = client.post(
        "/api/history",
        json={"glosses": ["hello"], "englishSentence": "Hello.", "consentGiven": False},
    )
    assert r_deny.status_code == 403

    # With consent -> 200
    r_ok = client.post(
        "/api/history",
        json={"glosses": ["hello"], "englishSentence": "Hello.", "consentGiven": True},
    )
    assert r_ok.status_code == 200
    entry_id = r_ok.json()["id"]

    r_list = client.get("/api/history")
    assert len(r_list.json()["items"]) == 1

    r_del = client.delete(f"/api/history/{entry_id}")
    assert r_del.status_code == 200
    assert len(client.get("/api/history").json()["items"]) == 0


def test_practice_evaluate_real_motion_features():
    seq = np.random.rand(20, 134).astype(np.float32).tolist()
    resp = client.post("/api/practice/evaluate", json={"signId": "isl_hello", "sequence": seq})
    assert resp.status_code == 200
    data = resp.json()
    assert data["gloss"] == "hello"
    assert len(data["feedback"]) >= 1
