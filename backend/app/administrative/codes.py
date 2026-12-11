import unicodedata

# Unicode White_Space property, deliberately narrower than Python's str.strip().
UNICODE_WHITE_SPACE = (
    "\u0009\u000a\u000b\u000c\u000d\u0020\u0085\u00a0\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000"
)


def normalize_code(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip(UNICODE_WHITE_SPACE))


def code_comparison_key(value: str) -> str:
    return unicodedata.normalize("NFC", normalize_code(value).casefold())


def compare_natural_codes(left: str, right: str) -> int:
    """Compare Unicode code points with ASCII digit runs as natural numbers."""
    left_index = 0
    right_index = 0
    while left_index < len(left) and right_index < len(right):
        left_character = left[left_index]
        right_character = right[right_index]
        if "0" <= left_character <= "9" and "0" <= right_character <= "9":
            left_end = left_index
            right_end = right_index
            while left_end < len(left) and "0" <= left[left_end] <= "9":
                left_end += 1
            while right_end < len(right) and "0" <= right[right_end] <= "9":
                right_end += 1
            left_digits = left[left_index:left_end]
            right_digits = right[right_index:right_end]
            left_number = int(left_digits)
            right_number = int(right_digits)
            if left_number != right_number:
                return -1 if left_number < right_number else 1
            if len(left_digits) != len(right_digits):
                # For equal numeric values, more leading zeros sort first.
                return -1 if len(left_digits) > len(right_digits) else 1
            left_index = left_end
            right_index = right_end
            continue
        if left_character != right_character:
            return -1 if left_character < right_character else 1
        left_index += 1
        right_index += 1

    if left_index != len(left) or right_index != len(right):
        return -1 if left_index == len(left) else 1
    return (left > right) - (left < right)
