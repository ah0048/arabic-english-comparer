"""Run: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"""
from contextlib import asynccontextmanager
from importlib.metadata import version
from threading import Lock
from time import perf_counter
from typing import Annotated, Literal
from pathlib import Path
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .helpers.name_matching import Matcher

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]


class Options(BaseModel):
    model_config = ConfigDict(extra='forbid')
    threshold: float = Field(default=85, ge=0, le=100)
    scorer: Literal['full', 'native'] = 'full'
    strategy: Literal['arabic', 'english'] = 'arabic'
    max_variants: int = Field(default=100, ge=1, le=100)


class VariantsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: Name
    max_variants: int = Field(default=100, ge=1, le=1000)


class VariantPart(BaseModel):
    arabic: str
    source: Literal['dictionary', 'uroman']
    variants: list[str]


class VariantsResponse(BaseModel):
    input: str
    normalized_arabic: str
    parts: list[VariantPart]
    variants: list[str]
    returned_count: int
    total_combinations: str
    truncated: bool
    fallback_used: bool
    max_variants: int
    warnings: list[str]
    note: str
    processing_ms: float


class MatchRequest(Options):
    application_name: Name
    blacklist_name: Name


class BlacklistEntry(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: Name
    name: Name


class ScreenRequest(Options):
    application_name: Name
    blacklist: list[Name | BlacklistEntry] = Field(min_length=1, max_length=500,
        examples=[['Mohammed Ali', 'محمد علي', 'Omar Khalil']])


class MatchResponse(BaseModel):
    application_name: str
    blacklist_name: str
    application_ar: str | None
    blacklist_ar: str | None
    application_compared: str
    blacklist_compared: str
    strategy: str
    variants_truncated: bool
    fallback_used: bool
    score: float
    candidate_for_review: bool
    engine: str
    scorer: str
    threshold: float
    processing_ms: float


class ScreenResult(BaseModel):
    id: str
    name: str
    status: Literal['scored', 'review_required']
    blacklist_ar: str | None = None
    score: float | None = None
    candidate_for_review: bool | None = None
    error: str | None = None
    application_compared: str | None = None
    blacklist_compared: str | None = None
    variants_truncated: bool = False
    fallback_used: bool = False


class ScreenResponse(BaseModel):
    application_name: str
    application_ar: str | None
    strategy: str
    engine: str
    scorer: str
    threshold: float
    processing_ms: float
    results: list[ScreenResult]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # One reusable instance per worker; no model reload on requests.
    matcher = Matcher()
    matcher.transliterator._model._booster.set_param({'nthread': 1})
    app.state.matcher = matcher
    # Bound CPU work and serialize shared model use for this test server.
    app.state.match_lock = Lock()
    yield


app = FastAPI(title='Arabic / English Name Matching', version='0.2.0',
              description='Compare in Arabic, or use reverse-dictionary English variants with Uroman fallback. '
                          'Scores generate review candidates; they are not identity probabilities.',
              lifespan=lifespan)

STATIC_DIR = Path(__file__).resolve().parent / 'static'
UI_ENABLED = os.environ.get('NAME_MATCHING_UI', '1') == '1'


def interface():
    return FileResponse(STATIC_DIR / 'index.html')


if UI_ENABLED:
    app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')
    app.add_api_route('/', interface, methods=['GET'], include_in_schema=False)


@app.get('/health')
def health():
    return {'status': 'ok', 'arabnamer_version': version('arabnamer'),
            'engine': 'hybrid', 'default_scorer': 'full',
            'transliteration_direction': 'english_to_arabic',
            'english_variants': 'reverse_dictionary+uroman',
            'matching_strategies': ['arabic', 'english']}


@app.post('/transliterate/arabic-to-english', response_model=VariantsResponse)
def arabic_to_english(payload: VariantsRequest, request: Request):
    start = perf_counter()
    with request.app.state.match_lock:
        try:
            result = request.app.state.matcher.english_variants.generate(payload.name, payload.max_variants)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return dict(result, processing_ms=(perf_counter()-start)*1000)


@app.post('/match', response_model=MatchResponse)
def match(payload: MatchRequest, request: Request):
    start = perf_counter()
    with request.app.state.match_lock:
        try:
            result = request.app.state.matcher.compare(
                payload.application_name, payload.blacklist_name,
                threshold=payload.threshold, scorer=payload.scorer,
                strategy=payload.strategy, max_variants=payload.max_variants)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    return dict(result, application_name=payload.application_name,
                blacklist_name=payload.blacklist_name,
                engine='hybrid' if payload.strategy == 'arabic' else 'reverse_dictionary+uroman',
                scorer=payload.scorer, threshold=payload.threshold,
                processing_ms=(perf_counter()-start)*1000)


@app.post('/screen', response_model=ScreenResponse)
def screen(payload: ScreenRequest, request: Request):
    start = perf_counter()
    matcher = request.app.state.matcher
    results = []
    with request.app.state.match_lock:
        try:
            application = matcher.prepare(payload.application_name, payload.strategy, payload.max_variants)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        for index, item in enumerate(payload.blacklist, start=1):
            entry = BlacklistEntry(id=str(index), name=item) if isinstance(item, str) else item
            try:
                comparison = matcher.compare_prepared(
                    application, matcher.prepare(entry.name, payload.strategy, payload.max_variants),
                    threshold=payload.threshold, scorer=payload.scorer, strategy=payload.strategy)
                results.append(ScreenResult(
                    id=entry.id, name=entry.name, status='scored',
                    blacklist_ar=comparison['blacklist_ar'], score=comparison['score'],
                    candidate_for_review=comparison['candidate_for_review'],
                    application_compared=comparison['application_compared'],
                    blacklist_compared=comparison['blacklist_compared'],
                    variants_truncated=comparison['variants_truncated'], fallback_used=comparison['fallback_used']))
            except ValueError as exc:
                results.append(ScreenResult(id=entry.id, name=entry.name,
                                            status='review_required', error=str(exc)))
    return ScreenResponse(application_name=payload.application_name,
                          application_ar=application['arabic'], strategy=payload.strategy,
                          engine='hybrid' if payload.strategy == 'arabic' else 'reverse_dictionary+uroman',
                          scorer=payload.scorer, threshold=payload.threshold,
                          processing_ms=(perf_counter()-start)*1000, results=results)
