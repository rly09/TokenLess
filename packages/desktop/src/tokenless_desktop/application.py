"""Joins the services. The web layer, the window and the tests all start here."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from tokenless_core.parsers import Parser
from tokenless_core.retrieval.embeddings import EmbeddingProvider
from tokenless_desktop.rendering import PageRenderer
from tokenless_desktop.services.answers import AnswerProvider
from tokenless_desktop.services.corpus import CorpusRanker
from tokenless_desktop.services.library import Library
from tokenless_desktop.services.reader import Reader
from tokenless_desktop.services.search import SearchService
from tokenless_desktop.services.workspace import Workspace
from tokenless_desktop.settings import AppSettings


@dataclass(frozen=True, slots=True)
class Application:
    settings: AppSettings
    library: Library
    ranker: CorpusRanker
    search: SearchService
    reader: Reader
    workspace: Workspace
    renderer: PageRenderer

    def delete_document(self, document_id: str) -> None:
        self.library.delete(document_id)
        self.ranker.forget()

    def delete_everything(self) -> int:
        count = self.library.delete_everything()
        self.ranker.forget()
        return count

    def close(self) -> None:
        self.library.close()
        self.renderer.close()


def build(
    settings: AppSettings,
    *,
    parser: Parser | None = None,
    load_embedder: Callable[[], EmbeddingProvider] | None = None,
    answer_provider: AnswerProvider | None = None,
) -> Application:
    renderer = PageRenderer(settings.engine.limits)
    library = Library(
        settings, parser=parser, load_embedder=load_embedder, release_file=renderer.forget
    )
    ranker = CorpusRanker(library)
    application = Application(
        settings=settings,
        library=library,
        ranker=ranker,
        search=SearchService(ranker, settings.engine.selection.min_relevance),
        reader=Reader(library, renderer),
        workspace=Workspace(library, ranker, answer_provider),
        renderer=renderer,
    )
    library.resume()
    return application
