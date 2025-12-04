import json
import re
from .generator.key.algorithms import HashKeyAlgorithm, HashNoLeadingZeroKeyAlgorithm, RegexPatternKeyAlgorithm
from .generator.key.generator import NeverRefreshKeyGenerator, AlwaysRefreshKeyGenerator, TorrentPersistentRefreshKeyGenerator
from .generator.peer_id.algorithms import RegexPatternPeerIdAlgorithm
from .generator.peer_id.generator import NeverRefreshPeerIdGenerator, AlwaysRefreshPeerIdGenerator, TorrentPersistentRefreshPeerIdGenerator
from .generator.url_encoder import UrlEncoder

class BitTorrentClient:
    def __init__(self, peer_id_generator, key_generator, url_encoder, query, headers, numwant, numwant_on_stop):
        self.peer_id_generator = peer_id_generator
        self.key_generator = key_generator
        self.url_encoder = url_encoder
        self.query = query
        self.headers = headers
        self.numwant = numwant
        self.numwant_on_stop = numwant_on_stop

    @classmethod
    def from_json_file(cls, filepath):
        with open(filepath, 'r') as f:
            config = json.load(f)

        # 1. Parse Key Generator
        key_gen_conf = config['keyGenerator']
        algo_conf = key_gen_conf['algorithm']
        key_case = key_gen_conf.get('keyCase', 'lower')

        if algo_conf['type'] == 'HASH':
            key_algo = HashKeyAlgorithm(algo_conf['length'])
        elif algo_conf['type'] == 'HASH_NO_LEADING_ZERO':
            key_algo = HashNoLeadingZeroKeyAlgorithm(algo_conf['length'])
        elif algo_conf['type'] == 'REGEX':
            key_algo = RegexPatternKeyAlgorithm(algo_conf['pattern'])
        else:
            raise ValueError(f"Unknown key algorithm: {algo_conf['type']}")

        refresh = key_gen_conf['refreshOn']
        if refresh == 'NEVER':
            key_gen = NeverRefreshKeyGenerator(key_algo, key_case)
        elif refresh == 'ALWAYS':
            key_gen = AlwaysRefreshKeyGenerator(key_algo, key_case)
        elif refresh == 'TORRENT_PERSISTENT':
            key_gen = TorrentPersistentRefreshKeyGenerator(key_algo, key_case)
        else:
            # Default fallback for complex time-based ones not implemented
            key_gen = TorrentPersistentRefreshKeyGenerator(key_algo, key_case)

        # 2. Parse PeerId Generator
        pid_conf = config['peerIdGenerator']
        pid_algo_conf = pid_conf['algorithm']
        should_encode = pid_conf['shouldUrlEncode']

        if pid_algo_conf['type'] == 'REGEX':
            pid_algo = RegexPatternPeerIdAlgorithm(pid_algo_conf['pattern'])
        else:
             # Basic fallback
             pid_algo = RegexPatternPeerIdAlgorithm(pid_algo_conf.get('pattern', '.*'))

        pid_refresh = pid_conf['refreshOn']
        if pid_refresh == 'NEVER':
            pid_gen = NeverRefreshPeerIdGenerator(pid_algo, should_encode)
        elif pid_refresh == 'ALWAYS':
            pid_gen = AlwaysRefreshPeerIdGenerator(pid_algo, should_encode)
        elif pid_refresh == 'TORRENT_PERSISTENT':
            pid_gen = TorrentPersistentRefreshPeerIdGenerator(pid_algo, should_encode)
        else:
            pid_gen = NeverRefreshPeerIdGenerator(pid_algo, should_encode)

        # 3. Url Encoder
        enc_conf = config['urlEncoder']
        url_encoder = UrlEncoder(enc_conf['encodingExclusionPattern'], enc_conf['encodedHexCase'])

        # 4. Others
        query = config['query']
        headers = config['requestHeaders'] # List of dicts {name, value}
        numwant = config['numwant']
        numwant_on_stop = config.get('numwantOnStop', 0)

        return cls(pid_gen, key_gen, url_encoder, query, headers, numwant, numwant_on_stop)

    def create_query(self, info_hash: bytes, stats, port, event):
        # info_hash is bytes, need to encode it
        # The infohash in query string is usually URL encoded.
        # But wait, self.query contains {infohash}.
        # In Java: INFOHASH_PTRN.matcher(this.getQuery()).replaceAll(urlEncoder.encode(torrentInfoHash.value()));
        # torrentInfoHash.value() returns the raw string (or bytes turned to string?).
        # Usually infohash is 20 bytes.

        # info_hash_str needs to be the raw bytes string for encoding
        # In Python, we have bytes.
        # UrlEncoder expects string.
        # We need to be careful here. The UrlEncoder in Java iterates chars.
        # So we decode bytes to latin-1 string (1-1 mapping) to pass to encoder
        info_hash_str = info_hash.decode('latin-1')
        encoded_info_hash = self.url_encoder.encode(info_hash_str)

        q = self.query.replace('{infohash}', encoded_info_hash)
        q = q.replace('{uploaded}', str(stats['uploaded']))
        q = q.replace('{downloaded}', str(stats['downloaded']))
        q = q.replace('{left}', str(stats['left']))
        q = q.replace('{port}', str(port))

        nw = self.numwant_on_stop if event == 'stopped' else self.numwant
        q = q.replace('{numwant}', str(nw))

        # Peer ID
        # Note: Java passes InfoHash object to generators. We pass info_hash (str or bytes)
        # Using the raw info_hash bytes as key for generators
        pid = self.peer_id_generator.get_peer_id(info_hash, event)
        if self.peer_id_generator.should_url_encode:
            encoded_pid = self.url_encoder.encode(pid)
        else:
            encoded_pid = pid
        q = q.replace('{peerid}', encoded_pid)

        # Event
        if event is None or event == "":
            # Remove event param if empty
            # Regex to remove "&event={event}" or "event={event}"
            # Simple approach: replace {event} with empty, then clean up double &&
            pass # TODO: clean implementation
            # For now assume event is passed or we replace with empty string
            q = q.replace('{event}', event if event else "")
        else:
             q = q.replace('{event}', event)

        # Key
        if '{key}' in q:
            key = self.key_generator.get_key(info_hash, event)
            encoded_key = self.url_encoder.encode(key)
            q = q.replace('{key}', encoded_key)

        # Cleanup
        # Remove empty params like event= if event was empty
        # This is a naive cleanup
        q = q.replace('event=&', '')
        q = q.replace('&&', '&')
        if q.endswith('&'): q = q[:-1]

        return q

    def get_headers(self):
        # Process headers placeholders (java, os, locale) if needed
        # For now return as dict
        headers_dict = {}
        for h in self.headers:
            headers_dict[h['name']] = h['value']
        return headers_dict
