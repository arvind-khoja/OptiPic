import json
import os

CONFIG_FILE = "settings.json"

DEFAULT_CONFIG = {
    "presets": {
        "jpg": 80,
        "png": 80,
        "heic": 35
    },
    "suffix": "_compressed",
    "output_dir": os.path.join(os.path.expanduser("~"), "Downloads", "UIC"),
    "same_folder": True,
    "keep_metadata": True
}

def load_config():
    """Loads configuration from json file. If it doesn't exist, returns default."""
    if not os.path.exists(CONFIG_FILE):
        return DEFAULT_CONFIG.copy()
        
    try:
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
            
        # Ensure all required keys exist (in case of old config files)
        for key in DEFAULT_CONFIG:
            if key not in config:
                config[key] = DEFAULT_CONFIG[key]
        for preset_key in DEFAULT_CONFIG["presets"]:
            if preset_key not in config["presets"]:
                 config["presets"][preset_key] = DEFAULT_CONFIG["presets"][preset_key]
                 
        return config
    except Exception as e:
        print(f"Error loading config: {e}. Using defaults.")
        return DEFAULT_CONFIG.copy()

def save_config(config):
    """Saves the given configuration dictionary to the json file."""
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=4)
        return True
    except Exception as e:
        print(f"Error saving config: {e}")
        return False
