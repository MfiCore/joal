import re
import urllib.parse
import abc
import random
import rstr
import json

# --- URL Encoder ---

class UrlEncoder:
    def __init__(self, encoding_exclusion_pattern: str, encoded_hex_case: str):
        self.encoding_exclusion_pattern = re.compile(encoding_exclusion_pattern)
        self.encoded_hex_case = encoded_hex_case.lower()

    def encode(self, to_be_encoded: str) -> str:
        res = []
        for char in to_be_encoded:
            res.append(self.url_encode_char(char))
        return "".join(res)

    def url_encode_char(self, char: str) -> str:
        # If the char matches the exclusion pattern, return as is
        if self.encoding_exclusion_pattern.match(char):
            return char

        # Otherwise encode it
        val = ord(char)
        if val == 0:
            hex_str = "%00"
        else:
            hex_str = "%{0:02x}".format(val)

        if self.encoded_hex_case == "upper":
            return hex_str.upper()
        else:
            return hex_str.lower()


# --- Algorithms ---

class KeyAlgorithm(abc.ABC):
    @abc.abstractmethod
    def generate(self) -> str:
        pass

class HashKeyAlgorithm(KeyAlgorithm):
    def __init__(self, length: int):
        self.length = length

    def generate(self) -> str:
        choices = '0123456789ABCDEF'
        return ''.join(random.choice(choices) for _ in range(self.length))

class HashNoLeadingZeroKeyAlgorithm(KeyAlgorithm):
    def __init__(self, length: int):
        self.length = length

    def generate(self) -> str:
        choices = '0123456789ABCDEF'
        generated = ''.join(random.choice(choices) for _ in range(self.length))
        return generated.lstrip('0')

class RegexPatternKeyAlgorithm(KeyAlgorithm):
    def __init__(self, pattern: str):
        self.pattern = pattern

    def generate(self) -> str:
        return rstr.xeger(self.pattern)

class PeerIdAlgorithm(abc.ABC):
    @abc.abstractmethod
    def generate(self) -> str:
        pass

class RegexPatternPeerIdAlgorithm(PeerIdAlgorithm):
    def __init__(self, pattern: str):
        self.pattern = pattern

    def generate(self) -> str:
        return rstr.xeger(self.pattern)


# --- Generators ---

class KeyGenerator(abc.ABC):
    def __init__(self, algorithm: KeyAlgorithm, key_case: str):
        self.algorithm = algorithm
        self.key_case = key_case

    @abc.abstractmethod
    def get_key(self, info_hash: str, event: str) -> str:
        pass

    def generate_key(self) -> str:
        key = self.algorithm.generate()
        if self.key_case == "lower":
            return key.lower()
        elif self.key_case == "upper":
            return key.upper()
        return key

class NeverRefreshKeyGenerator(KeyGenerator):
    def __init__(self, algorithm, key_case):
        super().__init__(algorithm, key_case)
        self.key = self.generate_key()

    def get_key(self, info_hash: str, event: str) -> str:
        return self.key

class AlwaysRefreshKeyGenerator(KeyGenerator):
    def get_key(self, info_hash: str, event: str) -> str:
        return self.generate_key()

class TorrentPersistentRefreshKeyGenerator(KeyGenerator):
    def __init__(self, algorithm, key_case):
        super().__init__(algorithm, key_case)
        self.keys = {}

    def get_key(self, info_hash: str, event: str) -> str:
        if info_hash not in self.keys:
            self.keys[info_hash] = self.generate_key()
        return self.keys[info_hash]

class PeerIdGenerator(abc.ABC):
    PEER_ID_LENGTH = 20

    def __init__(self, algorithm: PeerIdAlgorithm, should_url_encode: bool):
        self.algorithm = algorithm
        self.should_url_encode = should_url_encode

    @abc.abstractmethod
    def get_peer_id(self, info_hash: str, event: str) -> str:
        pass

    def generate_peer_id(self) -> str:
        peer_id = self.algorithm.generate()
        if len(peer_id) != self.PEER_ID_LENGTH:
            # Fallback or truncate/pad
            if len(peer_id) > self.PEER_ID_LENGTH:
                peer_id = peer_id[:self.PEER_ID_LENGTH]
            else:
                 raise ValueError(f"Generated Peer ID length {len(peer_id)} is not 20")
        return peer_id

class NeverRefreshPeerIdGenerator(PeerIdGenerator):
    def __init__(self, algorithm, should_url_encode):
        super().__init__(algorithm, should_url_encode)
        self.peer_id = self.generate_peer_id()

    def get_peer_id(self, info_hash: str, event: str) -> str:
        return self.peer_id

class TorrentPersistentRefreshPeerIdGenerator(PeerIdGenerator):
    def __init__(self, algorithm, should_url_encode):
        super().__init__(algorithm, should_url_encode)
        self.peer_ids = {}

    def get_peer_id(self, info_hash: str, event: str) -> str:
        if info_hash not in self.peer_ids:
            self.peer_ids[info_hash] = self.generate_peer_id()
        return self.peer_ids[info_hash]

class AlwaysRefreshPeerIdGenerator(PeerIdGenerator):
    def get_peer_id(self, info_hash: str, event: str) -> str:
        return self.generate_peer_id()


# --- Client ---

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
            # Default fallback
            key_gen = TorrentPersistentRefreshKeyGenerator(key_algo, key_case)

        # 2. Parse PeerId Generator
        pid_conf = config['peerIdGenerator']
        pid_algo_conf = pid_conf['algorithm']
        should_encode = pid_conf['shouldUrlEncode']

        if pid_algo_conf['type'] == 'REGEX':
            pid_algo = RegexPatternPeerIdAlgorithm(pid_algo_conf['pattern'])
        else:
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
        pid = self.peer_id_generator.get_peer_id(info_hash, event)
        if self.peer_id_generator.should_url_encode:
            encoded_pid = self.url_encoder.encode(pid)
        else:
            encoded_pid = pid
        q = q.replace('{peerid}', encoded_pid)

        # Event
        if event is None or event == "":
            q = q.replace('{event}', event if event else "")
        else:
             q = q.replace('{event}', event)

        # Key
        if '{key}' in q:
            key = self.key_generator.get_key(info_hash, event)
            encoded_key = self.url_encoder.encode(key)
            q = q.replace('{key}', encoded_key)

        # Cleanup
        q = q.replace('event=&', '')
        q = q.replace('&&', '&')
        if q.endswith('&'): q = q[:-1]

        return q

    def get_headers(self):
        headers_dict = {}
        for h in self.headers:
            headers_dict[h['name']] = h['value']
        return headers_dict
