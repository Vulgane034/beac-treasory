"""Modèle RBAC minimal (refus par défaut) préparé pour le socle J33-J38."""

from collections.abc import Callable
from enum import StrEnum

from fastapi import Depends, Header, HTTPException, status


class Role(StrEnum):
    """Rôles définis au cahier d'analyse fonctionnelle (§4.1).

    DATA_ENGINEER est un rôle technique interne (ADR 0002, docs/data-governance.md)
    réservé à l'accès aux couches bronze/silver du datalake. Il ne doit jamais être
    accepté sur un endpoint /api/v1/* destiné aux utilisateurs métier.
    """

    ADMIN = "admin"
    ANALYST = "analyst"
    VALIDATOR = "validator"
    AUDITOR = "auditor"
    ASSISTANT_RO = "assistant_ro"
    DATA_ENGINEER = "data_engineer"


def get_current_role(x_sentinel_role: str | None = Header(default=None)) -> Role:
    """Résout le rôle courant à partir d'un en-tête explicite en phase socle.

    En l'absence d'authentification complète (prévue au lot J33-J38), l'accès est
    refusé par défaut si aucun rôle valide n'est fourni.
    """
    if x_sentinel_role is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise (accès refusé par défaut).",
        )
    try:
        return Role(x_sentinel_role)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Rôle non autorisé : {x_sentinel_role}",
        ) from exc


def require_roles(*allowed_roles: Role) -> Callable[..., Role]:
    """Construit une dépendance FastAPI vérifiant l'appartenance aux rôles autorisés."""

    def _dependency(role: Role = Depends(get_current_role)) -> Role:
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Action non autorisée pour ce rôle.",
            )
        return role

    return _dependency
