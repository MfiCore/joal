import abc
from .algorithms import PeerIdAlgorithm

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
            # Fallback or truncate/pad if regex was slightly off, but strict implementation should raise error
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
