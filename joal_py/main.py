import argparse
import json
import logging
import os
import time
import sys
from joal_py.core.client.emulated.bittorrent_client import BitTorrentClient
from joal_py.core.seed_manager import SeedManager

def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

def main():
    setup_logging()
    logger = logging.getLogger("main")

    parser = argparse.ArgumentParser(description='JOAL Python Port')
    parser.add_argument('--joal-conf', required=True, help='Path to configuration folder')
    args = parser.parse_args()

    conf_path = args.joal_conf
    config_file = os.path.join(conf_path, 'config.json')

    if not os.path.exists(config_file):
        logger.error(f"Config file not found: {config_file}")
        sys.exit(1)

    with open(config_file, 'r') as f:
        config = json.load(f)

    client_filename = config['client']
    client_file_path = os.path.join(conf_path, 'clients', client_filename)

    if not os.path.exists(client_file_path):
        # Fallback: maybe the config has just the name without extension or path
        # Try finding it in clients dir
        logger.error(f"Client file not found: {client_file_path}")
        sys.exit(1)

    logger.info(f"Loading client definition from {client_file_path}")
    try:
        client = BitTorrentClient.from_json_file(client_file_path)
    except Exception as e:
        logger.error(f"Failed to load client: {e}")
        # Print traceback
        import traceback
        traceback.print_exc()
        sys.exit(1)

    manager = SeedManager(config, client)
    torrents_path = os.path.join(conf_path, 'torrents')
    if not os.path.exists(torrents_path):
        os.makedirs(torrents_path)

    manager.load_torrents(torrents_path)

    logger.info("Starting seeding loop...")
    try:
        # Initial announce
        manager.announce_all(event='started')

        while True:
            time.sleep(1800) # Announce every 30 mins (simplified)
            manager.announce_all(event=None)

    except KeyboardInterrupt:
        logger.info("Stopping...")
        manager.announce_all(event='stopped')

if __name__ == '__main__':
    main()
