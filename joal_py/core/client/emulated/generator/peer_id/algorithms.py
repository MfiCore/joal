import abc
import random
import rstr

class PeerIdAlgorithm(abc.ABC):
    @abc.abstractmethod
    def generate(self) -> str:
        pass

class RegexPatternPeerIdAlgorithm(PeerIdAlgorithm):
    def __init__(self, pattern: str):
        self.pattern = pattern

    def generate(self) -> str:
        return rstr.xeger(self.pattern)
