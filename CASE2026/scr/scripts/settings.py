import tomllib
from pathlib import Path

def load_settings(path):
    with open(path,"rb") as file: #rb = readbinary
        return tomllib.load(file) # toml -> dict

if __name__ == "__main__":
    settings_path = Path(__file__).parent / "experiment.toml"
    settings = load_settings(settings_path)
    print(settings["rebalancing"]["time_limit_final"])   # 300