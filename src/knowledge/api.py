"""The HTTP API. Run with: uv run uvicorn knowledge.api:app --reload

Every request for documents names its user in an X-User header, and the API believes it. That is the one
pretend part: a real system would check a login token there. Everything after it is real.
"""

import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints

from knowledge.answer import Answer, answer
from knowledge.claude import AnswerError
from knowledge.config import ALL_CATALOGS, ANSWER_MODE, CATALOGS, EF_SEARCH, RETRIEVAL_MODE, TOP_K, USERS
from knowledge.corpus import Corpus, corpus
from knowledge.embed import embed_query
from knowledge.projection import current_projection
from knowledge.query_log import log_query
from knowledge.retrieve import retrieve
from knowledge.search import Hit, SearchResult, connect, neighbors, search
from knowledge.usage import calls, report, track


@asynccontextmanager
async def lifespan(app: FastAPI):
    embed_query("warm up")  # load the model now, not during the first search
    yield


app = FastAPI(title="Knowledge system", lifespan=lifespan)


@dataclass
class Asker:
    username: str
    caller: str  # which program is asking: ui, mcp, eval, or api
    groups: list[str]


def identify(x_user: Annotated[str, Header()] = "", x_caller: Annotated[str, Header()] = "api") -> Asker:
    if x_user not in USERS:
        raise HTTPException(401, f"Set the X-User header to one of: {', '.join(USERS)}")
    return Asker(x_user, x_caller, USERS[x_user])


WhoAsks = Annotated[Asker, Depends(identify)]


class SearchRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    k: int = Field(TOP_K, ge=1, le=50)
    # What to search. Unlike the user, the caller may pick freely: the groups still decide what comes back.
    catalogs: list[Literal[*CATALOGS]] = Field(ALL_CATALOGS, min_length=1)
    # Left out: RETRIEVAL_MODE for /search, ANSWER_MODE for /query. rewrite and rerank cost a little.
    mode: Literal["vector", "keyword", "hybrid", "rewrite", "rerank"] | None = None
    # The rest only applies to vector mode.
    metric: Literal["cosine", "l2", "inner_product"] = "cosine"
    method: Literal["exact", "hnsw"] = "exact"
    ef_search: int = Field(EF_SEARCH, ge=1, le=1000)


class Call(BaseModel):
    """One call to Claude or Voyage, as recorded in llm_calls."""

    purpose: str  # embed, rewrite, rerank, or answer
    model: str
    input_tokens: int
    output_tokens: int
    milliseconds: float
    cost: float  # US dollars


class SearchResponse(BaseModel):
    hits: list[Hit]
    used_index: bool  # false if Postgres scanned every row, even when hnsw was asked for
    embed_ms: float
    search_ms: float
    missed: list[Hit]  # true neighbors that HNSW didn't find; always empty for exact search
    rewrites: list[str]  # other wordings that were searched too
    claude_ms: float  # time spent rewriting and reranking
    position: tuple[float, float]  # the question on the 2D map
    calls: list[Call] = []  # what rewriting, reranking, and hosted embedding used; empty for a free search


class QueryResponse(BaseModel):
    answer: Answer
    answer_ms: float
    search: SearchResponse  # citation [1] is search.hits[0]
    calls: list[Call]  # everything the question used: the search's calls and the answer


class MapResponse(BaseModel):
    variance_kept: float
    chunk_ids: list[int]
    labels: list[str]
    points: list[tuple[float, float]]


def run_search(
    conn, request: SearchRequest, mode: str, groups: list[str], with_neighbors: bool
) -> tuple[SearchResult, SearchResponse]:
    started = time.perf_counter()
    vector = embed_query(request.question)
    embed_ms = (time.perf_counter() - started) * 1000
    catalogs, missed = request.catalogs, []
    if mode == "vector":
        exact = request.method == "exact"
        result = search(conn, vector, groups, request.k, request.metric, exact, request.ef_search, catalogs=catalogs)
        if not exact:
            found = {h.chunk_id for h in result.hits}
            truth = search(conn, vector, groups, request.k, request.metric, exact=True, catalogs=catalogs).hits
            missed = [h for h in truth if h.chunk_id not in found]
    else:
        result = retrieve(conn, request.question, vector, mode, groups, request.k, catalogs=catalogs)
    if with_neighbors:
        result.hits += neighbors(conn, vector, groups, result.hits, catalogs=catalogs)
    return result, SearchResponse(
        hits=result.hits,
        used_index=result.used_index,
        embed_ms=embed_ms,
        search_ms=result.milliseconds,
        missed=missed,
        rewrites=result.rewrites,
        claude_ms=result.claude_ms,
        position=tuple(current_projection(conn).project(vector).tolist()),
    )


@app.post("/search")
def post_search(request: SearchRequest, asker: WhoAsks) -> SearchResponse:
    """The best chunks for a question. No LLM call, unless the mode is rewrite or rerank."""
    return handle(request, asker, request.mode or RETRIEVAL_MODE, with_answer=False)


@app.post("/query")
def post_query(request: SearchRequest, asker: WhoAsks) -> QueryResponse:
    """Search, then have Claude answer from the chunks it found. Each call costs money."""
    return handle(request, asker, request.mode or ANSWER_MODE, with_answer=True)


def handle(request: SearchRequest, asker: Asker, mode: str, with_answer: bool) -> SearchResponse | QueryResponse:
    """Both endpoints go through here, so neither can skip the filter or the log."""
    entry = dict(
        username=asker.username, caller=asker.caller, question=request.question, mode=mode, catalogs=request.catalogs
    )
    with connect() as conn, track(asker.caller) as trace:
        entry["trace"] = trace
        try:
            started = time.perf_counter()
            found, response = run_search(conn, request, mode, asker.groups, with_neighbors=with_answer)
            searched = time.perf_counter()
            entry |= dict(found=found, search_ms=(searched - started) * 1000)
            response.calls = [Call(**call) for call in calls(conn, trace)]
            if with_answer:
                result = answer(request.question, found.hits, catalogs=request.catalogs)
                answer_ms = (time.perf_counter() - searched) * 1000
                entry |= dict(answer=result, answer_ms=answer_ms)
                response = QueryResponse(
                    answer=result, answer_ms=answer_ms, search=response, calls=calls(conn, trace)
                )
        except AnswerError as error:
            log_query(conn, **entry, error=str(error))
            raise HTTPException(502, str(error)) from error
        log_query(conn, **entry)
    return response


@app.get("/map")
def get_map(asker: WhoAsks) -> MapResponse:
    """Every chunk the user may see, as a 2D point. The labels are section titles, which can leak too."""
    with connect() as conn:
        p = current_projection(conn)
        # Read fresh, not from the cached projection: access can change while the chunks stay the same.
        rows = conn.execute("SELECT id FROM chunks WHERE access_groups && %s", (asker.groups,))
        allowed = {chunk_id for (chunk_id,) in rows}
    keep = [i for i, chunk_id in enumerate(p.chunk_ids) if chunk_id in allowed]
    return MapResponse(
        variance_kept=p.variance_kept,
        chunk_ids=[p.chunk_ids[i] for i in keep],
        labels=[p.labels[i] for i in keep],
        points=p.points[keep].round(4).tolist(),
    )


class CatalogInfo(BaseModel):
    name: str
    title: str
    description: str


@app.get("/catalogs")
def get_catalogs() -> list[CatalogInfo]:
    """Every catalog there is to search. It needs no user: choosing a catalog never grants access."""
    return [CatalogInfo(name=c.name, title=c.title or c.name, description=c.description) for c in CATALOGS.values()]


class ConceptLink(BaseModel):
    path: str
    title: str
    description: str


class ConceptResponse(BaseModel):
    catalog: str
    path: str
    title: str
    concept: dict  # type, description, status, sources, and superseded_by when replaced
    text: str  # the whole concept, as parsed
    links: list[ConceptLink]  # only concepts this user may see; broken links are left out too


# Visible means the user shares a group with it, the same rule as search: reading a concept is one more way in.
CONCEPT_SQL = """
    SELECT title, parsed_text, metadata->'concept' FROM documents
    WHERE catalog = %(catalog)s AND source_uri = %(path)s AND access_groups && %(groups)s
"""
LINKS_SQL = """
    SELECT source_uri, title, coalesce(metadata->'concept'->>'description', '') FROM documents
    WHERE catalog = %(catalog)s AND source_uri = ANY(%(paths)s) AND access_groups && %(groups)s
"""


@app.get("/concept")
def get_concept(catalog: str, path: str, asker: WhoAsks) -> ConceptResponse:
    """One OKF concept by its address, and the concepts it links to. A lookup, not a search: no ranking, no Claude."""
    started = time.perf_counter()
    with connect() as conn:
        row = conn.execute(CONCEPT_SQL, {"catalog": catalog, "path": path, "groups": asker.groups}).fetchone()
        # A concept the user may not see gets the same reply as one that doesn't exist, so it can't be probed.
        if not row or row[2] is None:
            log_read(conn, asker, catalog, path, started, error="not found")
            raise HTTPException(404, f"No concept {path} in {catalog}.")
        title, text, concept = row
        order = concept.pop("links", [])
        found = {p: ConceptLink(path=p, title=t, description=d) for p, t, d in conn.execute(
            LINKS_SQL, {"catalog": catalog, "paths": order, "groups": asker.groups})}
        log_read(conn, asker, catalog, path, started)
    return ConceptResponse(catalog=catalog, path=path, title=title, concept=concept, text=text,
                           links=[found[p] for p in order if p in found])


def log_read(conn, asker: Asker, catalog: str, path: str, started: float, error: str | None = None) -> None:
    """Reads go in the query log too, so an agent's whole path to an answer can be traced."""
    log_query(conn, uuid4(), asker.username, asker.caller, f"{catalog}/{path}", "read", [catalog],
              search_ms=(time.perf_counter() - started) * 1000, error=error)


@app.get("/corpus")
def get_corpus(asker: WhoAsks) -> Corpus:
    """What was ingested: documents and chunks by catalog, section, and type, for what the user may see."""
    with connect() as conn:
        return corpus(conn, asker.groups)


@app.get("/usage")
def get_usage(month: Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] = None) -> dict:
    """Tokens and cost for a month. It needs no user, because it holds only counts: no questions and no answers."""
    with connect() as conn:
        return report(conn, month)
