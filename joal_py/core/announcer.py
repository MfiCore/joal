import requests
import logging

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
            self.logger.info(f"Response: {resp.status_code}")
            return resp.content
        except Exception as e:
            self.logger.error(f"Failed to announce: {e}")
            return None
