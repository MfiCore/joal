import re
import urllib.parse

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
        # Java's %02x format for char
        # Python's ord(char) gives the int value
        val = ord(char)
        if val == 0:
            hex_str = "%00"
        else:
            hex_str = "%{0:02x}".format(val)

        if self.encoded_hex_case == "upper":
            return hex_str.upper()
        else:
            return hex_str.lower()
