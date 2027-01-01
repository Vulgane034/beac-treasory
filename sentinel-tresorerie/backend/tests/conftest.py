"""Réutilise la session de test du datalake : data_hub lit les tables que gold publie."""

from pipeline.tests.conftest import lake_root, lake_session

__all__ = ["lake_root", "lake_session"]
