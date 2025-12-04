import argparse
import json
import logging
import os
import time
import sys
from core.client import BitTorrentClient
from core.engine import SeedManager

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
        logger.error(f"Client file not found: {client_file_path}")
        sys.exit(1)

    logger.info(f"Loading client definition from {client_file_path}")
    try:
        client = BitTorrentClient.from_json_file(client_file_path)
    except Exception as e:
        logger.error(f"Failed to load client: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    manager = SeedManager(config, client)
    torrents_path = os.path.join(conf_path, 'torrents')
    if not os.path.exists(torrents_path):
        os.makedirs(torrents_path)

    manager.load_torrents(torrents_path)

    if not manager.torrents:
        logger.warning("No torrents loaded. Please add .torrent files to the 'torrents' directory.")

    logger.info("Starting seeding loop...")
    try:
        while True:
            manager.tick()
            time.sleep(1)

    except KeyboardInterrupt:
        logger.info("Stopping...")
        manager.stop_all()

if __name__ == '__main__':
    main()
