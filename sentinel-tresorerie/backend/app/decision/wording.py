"""Mise en forme des montants dans les textes destinés au lecteur."""

from decimal import ROUND_HALF_UP, Decimal

_MILLION = Decimal(1_000_000)
_BILLION = Decimal(1_000_000_000)


def fcfa(amount: Decimal) -> str:
    """`1,5 Md FCFA` ou `899 M FCFA`. Arrondi d'affichage : la valeur exacte reste à part."""
    if abs(amount) >= _BILLION:
        billions = (amount / _BILLION).quantize(Decimal("0.1"), ROUND_HALF_UP)
        return f"{billions} Md FCFA".replace(".", ",")
    return f"{int((amount / _MILLION).to_integral_value(ROUND_HALF_UP))} M FCFA"
