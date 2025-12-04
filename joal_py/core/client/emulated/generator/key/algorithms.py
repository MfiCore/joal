import abc
import random
import rstr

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
