"""Shared input cleanup without inventing missing name characters."""
import re
import unicodedata

ARABIC_MARKS = re.compile(r'[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]')


def clean_name(name):
    text = unicodedata.normalize('NFKC', name).replace('\u0640', '')
    text = ''.join(c for c in text if unicodedata.category(c) != 'Cf')
    if any(c.isascii() and c.isalpha() for c in text):
        text = ARABIC_MARKS.sub('', text)
    return ' '.join(text.split())


def script(name):
    letters = [c for c in name if c.isalpha()]
    if not letters:
        raise ValueError('Name must contain letters')
    if all('\u0621' <= c <= '\u064a' or c == '\u0671' for c in letters):
        return 'ar'
    if all(c.isascii() for c in letters):
        return 'en'
    raise ValueError('Mixed or unsupported script requires review')


def normalize_english(name):
    return ' '.join(clean_name(name).lower().replace('-', ' ').split())
