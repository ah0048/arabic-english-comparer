"""Reverse dictionary plus Uroman; our extension, not reverse XGBoost inference."""
import json
import math
import re
from collections import defaultdict
from functools import lru_cache
from importlib.resources import files
from itertools import islice, product

from arabnamer import normalize_arabic
from uroman import Uroman

from .text_normalization import clean_name, normalize_english, script


@lru_cache(maxsize=1)
def reverse_dictionary():
    data = json.loads(files('arabnamer').joinpath('data/dict_FINAL.json').read_text(encoding='utf-8'))
    reverse = defaultdict(set)
    for english, arabic in data.items():
        english = normalize_english(english)
        if re.fullmatch(r"'*[a-z][a-z']*(?: '*[a-z][a-z']*)*", english):
            reverse[normalize_arabic(clean_name(arabic))].add(english)
    return {key: tuple(sorted(values)) for key, values in reverse.items()}


class EnglishVariants:
    def __init__(self):
        self.dictionary = reverse_dictionary()
        self.max_phrase_words = max(len(key.split()) for key in self.dictionary)
        self.romanizer = Uroman(cache_size=0)

    def generate(self, name, max_variants=100):
        if not 1 <= max_variants <= 1000:
            raise ValueError('max_variants must be between 1 and 1000')
        original = clean_name(name)
        if script(original) != 'ar':
            raise ValueError('English variant generation requires an Arabic name')
        words = original.replace('-', ' ').split()
        parts, index = [], 0
        while index < len(words):
            for size in range(min(self.max_phrase_words, len(words)-index), 0, -1):
                phrase = ' '.join(words[index:index+size])
                alternatives = self.dictionary.get(normalize_arabic(phrase))
                if alternatives:
                    parts.append({'arabic': phrase, 'source': 'dictionary', 'variants': list(alternatives)})
                    index += size
                    break
            else:
                phrase = words[index]
                romanized = normalize_english(self.romanizer.romanize_string(phrase, lcode='ara'))
                if not re.fullmatch(r"'*[a-z][a-z']*(?: '*[a-z][a-z']*)*", romanized):
                    raise ValueError(f'Could not generate a Latin spelling for Arabic name part: {phrase}')
                parts.append({'arabic': phrase, 'source': 'uroman', 'variants': [romanized]})
                index += 1
        total = math.prod(len(part['variants']) for part in parts)
        combinations = product(*(part['variants'] for part in parts))
        variants = list(dict.fromkeys(' '.join(items) for items in islice(combinations, max_variants)))
        fallback_used = any(part['source'] == 'uroman' for part in parts)
        return {'input': name, 'normalized_arabic': normalize_arabic(original),
                'parts': parts, 'variants': variants, 'returned_count': len(variants),
                'total_combinations': str(total), 'truncated': total > max_variants,
                'fallback_used': fallback_used, 'max_variants': max_variants,
                'warnings': (['Unknown name parts use approximate Uroman output; missing Arabic vowels are not recovered.'] if fallback_used else []) +
                    (['Combination limit reached. Omitted variants may affect matching.'] if total > max_variants else []),
                'note': 'Dictionary spellings plus one fallback spelling per unknown part; not all possible real-world spellings. Longest dictionary phrases are used. Order is not a confidence ranking.'}
