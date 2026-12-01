from eptify import config


def test_save_and_load_settings(tmp_path, monkeypatch):
    fake_dir = tmp_path / ".eptify"
    fake_file = fake_dir / "settings.json"
    monkeypatch.setattr(config, "APP_DIR", fake_dir)
    monkeypatch.setattr(config, "SETTINGS_FILE", fake_file)

    initial = config.load_settings()
    assert initial["theme"] == "Light"

    updated = {
        "theme": "Dark",
        "api_key": "kunci-rahasia-uji",
        "base_url": "https://api.example.com/v1",
        "model_name": "model-uji",
        "daily_limit": 15,
    }
    config.save_settings(updated)

    reloaded = config.load_settings()
    assert reloaded["theme"] == "Dark"
    assert reloaded["api_key"] == "kunci-rahasia-uji"
    assert reloaded["daily_limit"] == 15