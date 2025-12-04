import bencode
import hashlib
import requests
import logging
import json
import random
import time
import os

# --- Torrent & Stats ---

class Torrent:
    def __init__(self, filepath):
        self.filepath = filepath
        self.info_hash = self._calculate_info_hash()
        self.name = self._get_name()

    def _calculate_info_hash(self):
        with open(self.filepath, 'rb') as f:
            data = bencode.bdecode(f.read())

        info = data[b'info']
        return hashlib.sha1(bencode.bencode(info)).digest()

    def _get_name(self):
        with open(self.filepath, 'rb') as f:
            data = bencode.bdecode(f.read())
        info = data.get(b'info', {})
        return info.get(b'name', b'Unknown').decode('utf-8', 'ignore')

    def get_tracker_url(self):
        with open(self.filepath, 'rb') as f:
            data = bencode.bdecode(f.read())
        # Support single tracker 'announce'
        return data.get(b'announce', b'').decode('utf-8')

class TorrentSeedStats:
    def __init__(self):
        self.uploaded = 0
        self.downloaded = 0
        self.left = 0

    def add_uploaded(self, amount):
        self.uploaded += amount

# --- Announcer ---

class Announcer:
    def __init__(self, client):
        self.client = client
        self.logger = logging.getLogger(__name__)

    def announce(self, tracker_url, info_hash, stats, port, event=None):
        query = self.client.create_query(info_hash, stats, port, event)
        headers = self.client.get_headers()

        # Determine separator
        sep = "&" if "?" in tracker_url else "?"
        full_url = f"{tracker_url}{sep}{query}"

        self.logger.info(f"Announcing to {tracker_url} with event={event}")
        self.logger.debug(f"Full URL: {full_url}")

        try:
            # We don't actually want to verify SSL for some shady trackers
            resp = requests.get(full_url, headers=headers, verify=False, timeout=10)
            self.logger.info(f"Response code: {resp.status_code}")

            if resp.status_code == 200:
                try:
                    response_data = bencode.bdecode(resp.content)
                    return response_data
                except:
                    self.logger.warning("Failed to decode tracker response (not bencoded)")
                    return None
            return None
        except Exception as e:
            self.logger.error(f"Failed to announce: {e}")
            return None

# --- Seed Manager ---

class SeedManager:
    def __init__(self, config, client):
        self.config = config
        self.client = client
        self.announcer = Announcer(client)
        self.torrents = {} # Map info_hash -> {torrent, stats, tracker, next_announce_time, interval}
        self.logger = logging.getLogger(__name__)

    def load_torrents(self, torrents_dir):
        # Limit simultaneous seeds if configured
        simultaneous_seed = self.config.get('simultaneousSeed', 9999)
        loaded_count = 0

        for f in sorted(os.listdir(torrents_dir)):
            if f.endswith('.torrent'):
                if loaded_count >= simultaneous_seed:
                    self.logger.info(f"Reached simultaneous seed limit ({simultaneous_seed}), skipping remaining.")
                    break

                try:
                    path = os.path.join(torrents_dir, f)
                    t = Torrent(path)
                    # Use bytes directly for dict key
                    self.torrents[t.info_hash] = {
                        'torrent': t,
                        'stats': {'uploaded': 0, 'downloaded': 0, 'left': 0},
                        'tracker': t.get_tracker_url(),
                        'next_announce_time': 0,
                        'interval': 1800, # Default 30 mins
                        'last_update_time': time.time()
                    }
                    self.logger.info(f"Loaded torrent: {t.name}")
                    loaded_count += 1
                except Exception as e:
                    self.logger.error(f"Failed to load {f}: {e}")

    def tick(self):
        current_time = time.time()

        # 1. Update Upload Stats
        # Calculate global speed for this TICK (not interval)
        # But doing it per tick (e.g. 1 sec) is fine.
        min_rate = self.config.get('minUploadRate', 10)
        max_rate = self.config.get('maxUploadRate', 100)

        # We need to act as if we are uploading continuously.
        # Let's say we update stats every time we check (tick called every ~1 sec)

        num_torrents = len(self.torrents)
        if num_torrents > 0:
            # Generate a random speed for this moment
            current_speed_kb = random.randint(min_rate, max_rate)
            current_speed_bytes_per_sec = current_speed_kb * 1024

            # Simple equal distribution of bandwidth
            speed_per_torrent = current_speed_bytes_per_sec / num_torrents

            for info_hash, data in self.torrents.items():
                last_update = data.get('last_update_time', current_time)
                delta = current_time - last_update
                if delta > 0:
                    uploaded_inc = int(speed_per_torrent * delta)
                    data['stats']['uploaded'] += uploaded_inc
                    data['last_update_time'] = current_time

        # 2. Check Announce
        for info_hash, data in self.torrents.items():
            if current_time >= data['next_announce_time']:
                # Announce!
                event = 'started' if data['next_announce_time'] == 0 else None

                response = self.announcer.announce(
                    data['tracker'],
                    info_hash,
                    data['stats'],
                    port=random.randint(6881, 6889),
                    event=event
                )

                # Update interval from response
                if response and isinstance(response, dict):
                    interval = response.get(b'interval')
                    if interval:
                        data['interval'] = interval
                        self.logger.info(f"Tracker returned interval: {interval}")

                    # Handle failure reason
                    if b'failure reason' in response:
                        self.logger.warning(f"Tracker failure: {response[b'failure reason']}")
                        # Backoff?
                        data['interval'] = max(data['interval'], 1800)

                # Set next announce time
                # Add a little jitter (+- 5%) to avoid thundering herd if many torrents
                jitter = random.randint(-int(data['interval']*0.05), int(data['interval']*0.05))
                data['next_announce_time'] = current_time + data['interval'] + jitter

                self.logger.info(f"Next announce for {data['torrent'].name} in {data['interval'] + jitter} seconds")

    def stop_all(self):
        for info_hash, data in self.torrents.items():
            self.announcer.announce(
                data['tracker'],
                info_hash,
                data['stats'],
                port=random.randint(6881, 6889),
                event='stopped'
            )
