# JOAL - Python Version

This is a Python port of the original Java-based JOAL project. It allows you to simulate BitTorrent seeding to increase your upload ratio on private trackers.

## Disclaimer
JOAL is not designed to help or encourage downloading illegal materials. You must respect the law applicable in your country.

## Requirements
- Python 3.x
- `pip` (Python package installer)

## Installation

1. Clone or download this repository.
2. Install the required Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

The configuration works exactly like the original JOAL. You need a folder (e.g., `joal-conf`) containing:
- `config.json`: General settings.
- `clients/`: Folder with `.client` files (e.g., `qbittorrent-4.0.4.client`).
- `torrents/`: Folder where you put your `.torrent` files to seed.

You can find sample configurations in the `resources/` folder of this repository.

## Usage

To start the application, run the `baslat.py` script and point it to your configuration directory:

```bash
python baslat.py --joal-conf="PATH_TO_YOUR_CONF_FOLDER"
```

Example:
```bash
python baslat.py --joal-conf="./resources"
```

The script will:
1. Load the configuration.
2. Emulate the specified BitTorrent client.
3. Announce all `.torrent` files in the `torrents` folder to their respective trackers.
4. Periodically update stats (upload amount) based on your `minUploadRate` and `maxUploadRate` settings.

## Directory Structure
- `baslat.py`: The main entry point script.
- `core/`: Contains the core logic (Client emulation, Torrent parsing, Networking).
- `resources/`: Contains default client files and configuration templates.

## Credits
Based on the original [JOAL](https://github.com/anthonyraymond/joal) by Anthony Raymond.
