import bencode
import hashlib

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
