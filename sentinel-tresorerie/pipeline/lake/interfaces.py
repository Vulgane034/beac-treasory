"""Interface d'ingestion du datalake (ADR 0002).

Une seule interface pour les sources batch (livrées) et streaming (point
d'extension documenté, non implémenté tant qu'aucune source temps réel n'est
validée avec le métier — cf. ADR 0002 §2).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SourceFile:
    """Un fichier à ingérer, tel que fourni par une source batch."""

    path: Path
    original_name: str


class LakeSource(Protocol):
    """Protocole commun aux sources batch et streaming du datalake."""

    def fetch_batch(self) -> Iterator[SourceFile]:
        """Retourne les fichiers d'un lot batch à ingérer en bronze."""
        ...

    def subscribe_stream(self) -> Iterator[SourceFile]:
        """Point d'extension streaming — non implémenté (ADR 0002 §2).

        N'activer un adaptateur réel (Kafka/Redpanda, webhook, ...) qu'après
        validation explicite d'une source temps réel avec le métier.
        """
        raise NotImplementedError(
            "Ingestion streaming non implémentée : voir ADR 0002 §2 — point "
            "d'extension documenté, à activer uniquement après validation "
            "métier d'une source temps réel."
        )


@dataclass(frozen=True)
class LocalDirectorySource:
    """Implémentation batch : un répertoire local de fichiers déposés."""

    directory: Path

    def fetch_batch(self) -> Iterator[SourceFile]:
        if not self.directory.exists():
            return
        for path in sorted(self.directory.iterdir()):
            if path.is_file():
                yield SourceFile(path=path, original_name=path.name)

    def subscribe_stream(self) -> Iterator[SourceFile]:
        raise NotImplementedError("Ingestion streaming non implémentée : voir ADR 0002 §2.")
