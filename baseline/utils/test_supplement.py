import os
from typing import Dict


def _load_defaults_toml(path: str) -> Dict[str, str]:
    if not path or not os.path.exists(path):
        return {}
    try:
        import tomllib  # Python 3.11+
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except Exception:
        try:
            import toml  # type: ignore
            with open(path, "r", encoding="utf-8") as f:
                data = toml.load(f)
        except Exception:
            return {}
    section = data.get("test_supplement", {}) if isinstance(data, dict) else {}
    if not isinstance(section, dict):
        return {}
    return {
        "location": str(section.get("location", "") or "").strip(),
        "source": str(section.get("source", "") or "").strip(),
        "destination": str(section.get("destination", "") or "").strip(),
        "time": str(section.get("time", "") or "").strip(),
    }


def load_test_supplements(defaults_path: str = "defaults.toml") -> Dict[str, str]:
    """读取测试脚本补充值（可通过环境变量或defaults.toml配置）"""
    env_location = os.getenv("CHATBI_SUPPLEMENT_LOCATION", "").strip()
    env_source = os.getenv("CHATBI_SUPPLEMENT_SOURCE", "").strip()
    env_destination = os.getenv("CHATBI_SUPPLEMENT_DESTINATION", "").strip()
    env_time = os.getenv("CHATBI_SUPPLEMENT_TIME", "").strip()

    if env_location:
        if not env_source:
            env_source = env_location
        if not env_destination:
            env_destination = env_location

    if env_source or env_destination or env_time:
        return {"本端": env_source, "对端": env_destination, "时间": env_time}

    defaults = _load_defaults_toml(defaults_path)
    location = defaults.get("location", "")
    source = defaults.get("source", "") or location
    destination = defaults.get("destination", "") or location
    time = defaults.get("time", "")
    return {"本端": source, "对端": destination, "时间": time}
