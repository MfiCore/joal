import json
import random
import logging
import time
from .torrent import Torrent, TorrentSeedStats
from .announcer import Announcer

class SeedManager:
    def __init__(self, config, client):
        self.config = config
        self.client = client
        self.announcer = Announcer(client)
        self.torrents = {} # Map info_hash -> {torrent, stats, tracker, last_announce_time}
        self.logger = logging.getLogger(__name__)

    def load_torrents(self, torrents_dir):
        import os
        for f in os.listdir(torrents_dir):
            if f.endswith('.torrent'):
                try:
                    path = os.path.join(torrents_dir, f)
                    t = Torrent(path)
                    # Use bytes directly for dict key
                    self.torrents[t.info_hash] = {
                        'torrent': t,
                        'stats': {'uploaded': 0, 'downloaded': 0, 'left': 0},
                        'tracker': t.get_tracker_url(),
                        'last_announce_time': 0
                    }
                    self.logger.info(f"Loaded torrent: {t.name}")
                except Exception as e:
                    self.logger.error(f"Failed to load {f}: {e}")

    def announce_all(self, event=None):
        current_time = time.time()

        # Calculate global speed for this interval (random between min and max)
        # Rates are in kB/s
        min_rate = self.config.get('minUploadRate', 10)
        max_rate = self.config.get('maxUploadRate', 100)
        current_speed_kb = random.randint(min_rate, max_rate)
        current_speed_bytes = current_speed_kb * 1024

        self.logger.info(f"Global upload speed for this session: {current_speed_kb} kB/s")

        num_torrents = len(self.torrents)
        if num_torrents == 0:
            return

        # Simple equal distribution
        speed_per_torrent = current_speed_bytes / num_torrents

        for info_hash, data in self.torrents.items():
            last_time = data['last_announce_time']
            if last_time == 0:
                # First announce, no upload yet (or start with 0)
                uploaded_inc = 0
            else:
                # Calculate time delta
                delta = current_time - last_time
                uploaded_inc = int(speed_per_torrent * delta)

            data['stats']['uploaded'] += uploaded_inc

            # Announce
            self.announcer.announce(
                data['tracker'],
                info_hash,
                data['stats'],
                port=random.randint(6881, 6889),
                event=event
            )

            # Update last announce time
            data['last_announce_time'] = current_time
