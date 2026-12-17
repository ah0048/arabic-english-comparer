"""Compare in Arabic or against bounded dictionary/fallback English variants."""
import os
import re

os.environ['ARABNAMER_OFFLINE'] = '1'
from arabnamer import Transliterator, normalize_arabic, similarity
from rapidfuzz import fuzz
from .text_normalization import clean_name, script, normalize_english
from .english_variants import EnglishVariants


class Matcher:
    def __init__(self, engine='hybrid', threshold=85, scorer='full'):
        self.transliterator = Transliterator(engine=engine, threshold=threshold)
        self.threshold = threshold
        if scorer not in ('full', 'native'):
            raise ValueError('Unknown scorer')
        self.scorer = scorer
        self.english_variants = EnglishVariants()

    def canonical(self, name):
        name = clean_name(name)
        if script(name) == 'ar':
            return normalize_arabic(name)
        result = self.transliterator.translit(name)
        # Model returns Latin unchanged for tokens over 13 characters.
        if not result.arabic or re.search('[a-zA-Z]', result.arabic):
            raise ValueError('Incomplete transliteration requires review')
        return normalize_arabic(result.arabic)

    def compare_canonical(self, a, b, *, threshold=None, scorer=None):
        threshold = self.threshold if threshold is None else threshold
        scorer = self.scorer if scorer is None else scorer
        if not 0 <= threshold <= 100:
            raise ValueError('Threshold must be between 0 and 100')
        if scorer not in ('full', 'native'):
            raise ValueError('Unknown scorer')
        if scorer == 'native':
            candidate, score = similarity(a, b, threshold=threshold)
        else:
            score = fuzz.ratio(a, b)
            candidate = score >= threshold
        return {'application_ar': a, 'blacklist_ar': b,
                'score': float(score), 'candidate_for_review': candidate}

    def prepare(self, name, strategy='arabic', max_variants=100):
        name = clean_name(name)
        if strategy == 'arabic':
            arabic = self.canonical(name)
            return {'variants': [arabic], 'arabic': arabic, 'truncated': False, 'fallback_used': False}
        if strategy != 'english':
            raise ValueError('Unknown comparison strategy')
        if script(name) == 'en':
            return {'variants': [normalize_english(name)], 'arabic': None, 'truncated': False, 'fallback_used': False}
        generated = self.english_variants.generate(name, max_variants=max_variants)
        return dict(generated, arabic=generated['normalized_arabic'])

    def compare_prepared(self, application, blacklist, *, threshold=None, scorer=None, strategy='arabic'):
        best = None
        for a in application['variants']:
            for b in blacklist['variants']:
                result = self.compare_canonical(a, b, threshold=threshold, scorer=scorer)
                if best is None or result['score'] > best['score']:
                    best = result
                if best['score'] == 100:
                    break
            if best['score'] == 100:
                break
        return dict(best, application_ar=application['arabic'], blacklist_ar=blacklist['arabic'],
                    application_compared=best['application_ar'], blacklist_compared=best['blacklist_ar'],
                    strategy=strategy, variants_truncated=application['truncated'] or blacklist['truncated'],
                    fallback_used=application['fallback_used'] or blacklist['fallback_used'])

    def compare(self, application, blacklist, *, threshold=None, scorer=None, strategy='arabic', max_variants=100):
        return self.compare_prepared(self.prepare(application, strategy, max_variants),
                                     self.prepare(blacklist, strategy, max_variants),
                                     threshold=threshold, scorer=scorer, strategy=strategy)
