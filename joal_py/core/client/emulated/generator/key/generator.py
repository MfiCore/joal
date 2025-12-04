import abc
from .algorithms import KeyAlgorithm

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

# Simplified version: In a real app we might need TimedRefresh, but for now persistent/never/always covers most.
