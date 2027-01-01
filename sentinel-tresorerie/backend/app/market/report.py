"""Vue de marché : publications réelles, seulement mises en ordre et rapprochées.

Rien n'est estimé : ce qui n'est pas publié reste absent (None), jamais remplacé par zéro.
"""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.market.repository import MarketAuction, MarketObservation, Series

_SHORT_TENOR, _LONG_TENOR = 365, 3652


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class YieldCurve(_Frozen):
    country: str
    period_end: date
    points: list[MarketObservation]
    slope_pct: Decimal | None
    """Taux à 10 ans moins taux à 1 an, en points ; None si l'un des deux n'est pas publié."""


class AuctionResult(_Frozen):
    auction: MarketAuction
    bid_pct: Decimal | None
    """Montant proposé par les banques, en % du montant recherché."""
    awarded_pct: Decimal | None
    """Montant retenu par le Trésor, en % du montant recherché."""


class SecondaryVolume(_Frozen):
    item: str
    latest: MarketObservation
    """Cumul depuis le 1er janvier."""
    previous: MarketObservation | None
    since_previous: Decimal | None
    """Volume entre les deux dates : différence des cumuls, si elles sont de la même année."""


class MarketView(_Frozen):
    curves: list[YieldCurve]
    money_rates: list[MarketObservation]
    auctions: list[AuctionResult]
    primary_rates: list[MarketObservation]
    primary_coverage: list[MarketObservation]
    outstanding: list[MarketObservation]
    holder_shares: list[MarketObservation]
    secondary_volumes: list[SecondaryVolume]


def _pct(part: Decimal | None, whole: Decimal) -> Decimal | None:
    return None if part is None else (part * 100 / whole).quantize(Decimal("0.1"))


def _curve(points: list[MarketObservation]) -> YieldCurve:
    by_tenor = {point.tenor_days: point.value for point in points}
    short, long = by_tenor.get(_SHORT_TENOR), by_tenor.get(_LONG_TENOR)
    return YieldCurve(
        country=points[0].country,
        period_end=points[0].period_end,
        points=points,
        slope_pct=None if short is None or long is None else long - short,
    )


def _secondary(item: str, cumulated: list[MarketObservation]) -> SecondaryVolume:
    latest = cumulated[-1]
    previous = cumulated[-2] if len(cumulated) > 1 else None
    if previous is not None and previous.period_end.year != latest.period_end.year:
        previous = None  # le cumul repart de zéro au 1er janvier
    return SecondaryVolume(
        item=item,
        latest=latest,
        previous=previous,
        since_previous=None if previous is None else latest.value - previous.value,
    )


def build_market_view(
    observations: Sequence[MarketObservation], auctions: Sequence[MarketAuction]
) -> MarketView:
    """Garde la dernière publication de chaque mesure ; le secondaire compare les deux dernières."""

    def latest(series: Series) -> list[MarketObservation]:
        newest: dict[tuple[str, str], MarketObservation] = {}
        for row in sorted(observations, key=lambda row: row.period_end):
            if row.series == series:
                newest[row.country, row.item] = row
        return sorted(newest.values(), key=lambda row: (row.rank, row.country))

    curve_points = [row for row in observations if row.series == "yield_curve"]
    curves = []
    for country in sorted({row.country for row in curve_points}):
        last = max(row.period_end for row in curve_points if row.country == country)
        # Une courbe est lue d'un bloc : deux mois ne sont jamais mélangés.
        points = [r for r in curve_points if r.country == country and r.period_end == last]
        curves.append(_curve(sorted(points, key=lambda row: row.rank)))

    secondary: dict[str, list[MarketObservation]] = {}
    for row in sorted(observations, key=lambda row: (row.rank, row.period_end)):
        if row.series == "secondary_volume":
            secondary.setdefault(row.item, []).append(row)
    return MarketView(
        curves=curves,
        money_rates=latest("money_rate"),
        auctions=[
            AuctionResult(
                auction=auction,
                bid_pct=_pct(auction.amount_bid, auction.amount_sought),
                awarded_pct=_pct(auction.amount_awarded, auction.amount_sought),
            )
            for auction in auctions
        ],
        primary_rates=latest("primary_rate"),
        primary_coverage=latest("primary_coverage"),
        outstanding=latest("outstanding"),
        holder_shares=latest("holder_share"),
        secondary_volumes=[_secondary(item, rows) for item, rows in secondary.items()],
    )
