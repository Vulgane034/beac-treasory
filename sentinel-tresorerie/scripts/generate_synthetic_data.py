"""Génère le jeu synthétique du démonstrateur dans data/synthetic/ (HYPOTHESE_DEMO).

Usage : python -m scripts.generate_synthetic_data [--as-of 2027-01-04] [--seed 20270104]

Tout est fictif : le groupe, ses banques, les montants, les taux et les frais. Les profils
de liquidité sont CONSTRUITS. La Banque A porte le cas du cadrage (§5) : 10 Md FCFA au
départ, 3,5 Md à J+30, point bas de 2,9 Md à J+25. Les trois autres donnent un groupe où
un total confortable cache une filiale en déficit (C) et une autre proche du seuil (D).
"""

from __future__ import annotations

import argparse
import csv
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data" / "synthetic"
DEFAULT_AS_OF = date(2027, 1, 4)
DEFAULT_SEED = 20270104

MILLION = 1_000_000
HORIZON_DAYS = 30


@dataclass(frozen=True)
class Profile:
    """Profil d'une banque fictive. Montants en millions de FCFA."""

    code: str
    country: str
    available: int
    mobilizable: int
    low_point_day: int
    net_to_low_point: int
    net_to_horizon: int
    daily_inflow: tuple[int, int]
    daily_noise: int
    contractual: tuple[tuple[int, str, int, str], ...]
    """(jour ouvré, sens, montant, catégorie)."""


PROFILES: tuple[Profile, ...] = (
    Profile(
        code="A",
        country="Cameroun",
        available=10_000,
        mobilizable=8_000,
        low_point_day=25,
        net_to_low_point=-7_100,
        net_to_horizon=-6_500,
        daily_inflow=(300, 550),
        daily_noise=40,
        contractual=(
            (2, "outflow", 1_500, "remboursement_interbancaire"),
            (7, "inflow", 1_200, "echeance_titres_publics"),
            (11, "outflow", 900, "impots_et_taxes"),
            (15, "outflow", 1_600, "decaissement_credits"),
            (18, "inflow", 800, "remboursement_credits"),
            (22, "outflow", 1_800, "remboursement_interbancaire"),
            (25, "outflow", 1_700, "virements_salaires"),
            (28, "inflow", 900, "echeance_titres_publics"),
        ),
    ),
    Profile(
        code="B",
        country="Gabon",
        available=28_000,
        mobilizable=22_000,
        low_point_day=18,
        net_to_low_point=-6_500,
        net_to_horizon=-3_000,
        daily_inflow=(900, 1_400),
        daily_noise=20,
        contractual=(
            (3, "outflow", 2_200, "remboursement_interbancaire"),
            (8, "inflow", 3_500, "echeance_titres_publics"),
            (11, "outflow", 1_400, "impots_et_taxes"),
            (16, "outflow", 3_000, "decaissement_credits"),
            (18, "outflow", 2_600, "virements_salaires"),
            (24, "inflow", 4_200, "echeance_titres_publics"),
            (28, "outflow", 900, "remboursement_interbancaire"),
        ),
    ),
    Profile(
        code="C",
        country="Congo",
        available=6_500,
        mobilizable=5_000,
        low_point_day=17,
        net_to_low_point=-7_300,
        net_to_horizon=-5_200,
        daily_inflow=(180, 320),
        daily_noise=15,
        contractual=(
            (4, "outflow", 1_800, "remboursement_interbancaire"),
            (9, "inflow", 600, "remboursement_credits"),
            (11, "outflow", 700, "impots_et_taxes"),
            (15, "outflow", 1_900, "decaissement_credits"),
            (17, "outflow", 2_100, "remboursement_interbancaire"),
            (23, "inflow", 2_400, "echeance_titres_publics"),
            (25, "outflow", 600, "virements_salaires"),
        ),
    ),
    Profile(
        code="D",
        country="Tchad",
        available=4_000,
        mobilizable=3_000,
        low_point_day=22,
        net_to_low_point=-3_450,
        net_to_horizon=-2_200,
        daily_inflow=(120, 220),
        daily_noise=10,
        contractual=(
            (3, "outflow", 600, "remboursement_interbancaire"),
            (10, "inflow", 500, "remboursement_credits"),
            (11, "outflow", 350, "impots_et_taxes"),
            (16, "outflow", 900, "decaissement_credits"),
            (22, "outflow", 1_000, "virements_salaires"),
            (29, "inflow", 1_100, "echeance_titres_publics"),
        ),
    ),
)

Row = dict[str, object]

COUNTERPARTIES: tuple[tuple[str, str, str, str], ...] = (
    # (identifiant, nom, type, pays). Tout est inventé.
    ("CP-ETAT-CM", "État du Cameroun", "sovereign", "Cameroun"),
    ("CP-ETAT-GA", "État du Gabon", "sovereign", "Gabon"),
    ("CP-ETAT-CG", "État du Congo", "sovereign", "Congo"),
    ("CP-ETAT-TD", "État du Tchad", "sovereign", "Tchad"),
    ("CP-BQ-1", "Banque confrère 1", "bank", "Cameroun"),
    ("CP-BQ-2", "Banque confrère 2", "bank", "Gabon"),
    ("CP-ENT-1", "Entreprise 1, énergie", "corporate", "Cameroun"),
    ("CP-ENT-2", "Entreprise 2, BTP", "corporate", "Congo"),
    ("CP-ENT-3", "Entreprise 3, négoce", "corporate", "Cameroun"),
    ("CP-ENT-4", "Entreprise 4, télécoms", "corporate", "Gabon"),
    ("CP-ENT-5", "Entreprise 5, agro-industrie", "corporate", "Tchad"),
    ("CP-CLIENTS", "Particuliers et petites entreprises", "retail", "CEMAC"),
)

EXPOSURES: tuple[tuple[str, str, str, int, int, int, str], ...] = (
    # (banque, contrepartie, produit, montant, jours de retard, provision, garantie), millions.
    ("A", "CP-ETAT-CM", "government_security", 32_000, 0, 0, "none"),
    ("A", "CP-ETAT-GA", "government_security", 4_000, 0, 0, "none"),
    ("A", "CP-BQ-1", "interbank_loan", 1_500, 0, 0, "none"),
    ("A", "CP-ENT-1", "customer_loan", 2_200, 0, 0, "none"),
    ("A", "CP-ENT-3", "customer_loan", 1_300, 45, 130, "none"),
    ("A", "CP-CLIENTS", "customer_loan", 32_800, 0, 0, "none"),
    ("A", "CP-CLIENTS", "customer_loan", 1_300, 15, 0, "none"),
    ("A", "CP-CLIENTS", "customer_loan", 700, 60, 70, "none"),
    ("A", "CP-CLIENTS", "customer_loan", 900, 150, 520, "none"),
    ("B", "CP-ETAT-GA", "government_security", 58_000, 0, 0, "none"),
    ("B", "CP-ETAT-CG", "government_security", 9_000, 0, 0, "none"),
    ("B", "CP-ETAT-CM", "government_security", 6_000, 0, 0, "none"),
    ("B", "CP-BQ-1", "interbank_loan", 3_000, 0, 0, "none"),
    ("B", "CP-BQ-2", "interbank_loan", 2_500, 0, 0, "none"),
    ("B", "CP-ENT-1", "customer_loan", 3_000, 0, 0, "none"),
    ("B", "CP-ENT-4", "customer_loan", 2_500, 0, 0, "none"),
    ("B", "CP-CLIENTS", "customer_loan", 52_000, 0, 0, "none"),
    ("B", "CP-CLIENTS", "customer_loan", 1_800, 15, 0, "none"),
    ("B", "CP-CLIENTS", "customer_loan", 900, 60, 90, "none"),
    ("B", "CP-CLIENTS", "customer_loan", 1_600, 150, 1_050, "none"),
    ("C", "CP-ETAT-CG", "government_security", 26_000, 0, 0, "none"),
    ("C", "CP-BQ-2", "interbank_loan", 700, 0, 0, "none"),
    ("C", "CP-ENT-2", "customer_loan", 1_400, 120, 350, "types_3_5"),
    ("C", "CP-CLIENTS", "customer_loan", 12_000, 0, 0, "none"),
    ("C", "CP-CLIENTS", "customer_loan", 900, 15, 0, "none"),
    ("C", "CP-CLIENTS", "customer_loan", 650, 60, 65, "none"),
    ("C", "CP-CLIENTS", "customer_loan", 1_500, 150, 600, "none"),
    ("D", "CP-ETAT-TD", "government_security", 14_000, 0, 0, "none"),
    ("D", "CP-BQ-2", "interbank_loan", 400, 0, 0, "none"),
    ("D", "CP-ENT-5", "customer_loan", 700, 15, 0, "none"),
    ("D", "CP-CLIENTS", "customer_loan", 9_200, 0, 0, "none"),
    ("D", "CP-CLIENTS", "customer_loan", 500, 15, 0, "none"),
    ("D", "CP-CLIENTS", "customer_loan", 300, 60, 30, "none"),
    ("D", "CP-CLIENTS", "customer_loan", 600, 150, 330, "none"),
)

BALANCE_ITEMS = (
    "net_own_funds",
    "risk_weighted_assets",
    "sight_deposits",
    "savings_deposits",
    "term_deposits",
    "term_deposits_under_1m",
    "central_bank_drawing_rights",
    "customer_loans_due_under_1m",
    "customer_debit_accounts",
    "off_balance_commitments",
    "long_term_resources",
    "long_term_uses",
    "reserve_average_balance",
)
BALANCES: dict[str, tuple[int, ...]] = {
    # Dans l'ordre de BALANCE_ITEMS, en millions. La Banque C est construite pour enfreindre
    # le rapport de liquidité et les réserves ; les autres respectent les normes.
    "A": (
        10_000,
        72_000,
        42_000,
        14_000,
        16_000,
        3_000,
        5_000,
        2_000,
        6_000,
        5_000,
        6_000,
        9_000,
        4_400,
    ),
    "B": (
        18_000,
        128_000,
        78_000,
        26_000,
        34_000,
        6_000,
        8_000,
        4_000,
        9_000,
        12_000,
        14_000,
        18_000,
        8_500,
    ),
    "C": (
        4_600,
        42_000,
        26_000,
        8_000,
        8_000,
        3_000,
        500,
        800,
        3_000,
        3_000,
        2_600,
        4_500,
        2_300,
    ),
    "D": (
        3_200,
        25_000,
        15_500,
        5_000,
        4_500,
        1_000,
        800,
        600,
        1_500,
        1_500,
        1_900,
        2_600,
        1_520,
    ),
}


def _signed(direction: str, amount: int) -> int:
    return amount if direction == "inflow" else -amount


def _customer_flows(
    rng: random.Random, as_of: date, days: range, target_net: int, profile: Profile
) -> list[tuple[int, str, int, str]]:
    """Encaissements et retraits quotidiens (jours ouvrés) dont le net vaut `target_net`."""
    business_days = [d for d in days if (as_of + timedelta(days=d)).weekday() < 5]
    drift = -target_net // len(business_days)
    flows: list[tuple[int, str, int, str]] = []
    remaining = target_net
    for position, day in enumerate(business_days, start=1):
        inflow = rng.randint(*profile.daily_inflow)
        outflow = inflow + drift + rng.randint(-profile.daily_noise, profile.daily_noise)
        if position == len(business_days):
            outflow = inflow - remaining
        remaining -= inflow - outflow
        flows.append((day, "inflow", inflow, "encaissements_clientele"))
        flows.append((day, "outflow", outflow, "retraits_clientele"))
    return flows


def _build_bank(profile: Profile, as_of: date, seed: int) -> tuple[Row, list[Row]]:
    """Position et flux d'une banque. La Banque A garde ses identifiants d'origine."""
    first = profile is PROFILES[0]
    rng = random.Random(seed if first else f"{seed}-{profile.code}")
    stamp = f"{as_of:%Y%m%d}" + ("" if first else f"-{profile.code}")
    source = f"synthetic_treasury_v1_{stamp}"
    low_day = profile.low_point_day

    to_low = sum(_signed(d, a) for day, d, a, _ in profile.contractual if day <= low_day)
    after_low = sum(_signed(d, a) for day, d, a, _ in profile.contractual if day > low_day)
    flows = [(*flow, "contractual") for flow in profile.contractual]
    for days, target in (
        (range(1, low_day + 1), profile.net_to_low_point - to_low),
        (
            range(low_day + 1, HORIZON_DAYS + 1),
            profile.net_to_horizon - profile.net_to_low_point - after_low,
        ),
    ):
        customer = _customer_flows(rng, as_of, days, target, profile)
        flows += [(*flow, "behavioral") for flow in customer]
    flows.sort()

    position: Row = {
        "position_id": f"POS-{stamp}",
        "entity_id": f"BQ-{profile.code}",
        "as_of_date": as_of,
        "currency": "XAF",
        "available_liquidity": profile.available * MILLION,
        "mobilizable_liquidity": profile.mobilizable * MILLION,
        "source_dataset": source,
        "is_synthetic": "true",
    }
    cash_flows: list[Row] = [
        {
            "flow_id": f"FLX-{stamp}-{number:03d}",
            "flow_date": as_of + timedelta(days=day),
            "direction": direction,
            "amount": amount * MILLION,
            "currency": "XAF",
            "category": category,
            "certainty": certainty,
            "source_dataset": source,
            "is_synthetic": "true",
        }
        for number, (day, direction, amount, category, certainty) in enumerate(flows, start=1)
    ]
    return position, cash_flows


def build_datasets(as_of: date, seed: int) -> dict[str, list[Row]]:
    """Retourne les lignes de chaque jeu fictif du catalogue, sans rien écrire."""
    if as_of.weekday() != DEFAULT_AS_OF.weekday():
        raise ValueError("as_of doit être un lundi : le calendrier des flux est calé dessus")
    entities: list[Row] = []
    positions: list[Row] = []
    cash_flows: list[Row] = []
    for profile in PROFILES:
        entities.append(
            {
                "entity_id": f"BQ-{profile.code}",
                "entity_name": f"Banque {profile.code}",
                "country": profile.country,
                "is_synthetic": "true",
            }
        )
        position, flows = _build_bank(profile, as_of, seed)
        positions.append(position)
        cash_flows += flows

    # Émetteur « DEMO » : aucun taux ne doit pouvoir être lu comme celui d'un État réel.
    instruments: list[Row] = [
        {
            "instrument_id": instrument_id,
            "instrument_type": kind,
            "issuer_country": "DEMO",
            "nominal_unit": nominal,
            "tenor_days": (maturity - as_of).days,
            "rate_pct": rate,
            "price_pct": price,
            "issue_date": as_of,
            "maturity_date": maturity,
            "day_count_convention": "ACT/360" if kind == "BTA" else "ACT/ACT",
            "fee_bps": fee,
            "is_synthetic": "true",
        }
        for instrument_id, kind, nominal, maturity, rate, price, fee in (
            ("BTA-DEMO-13S", "BTA", 1_000_000, as_of + timedelta(weeks=13), "5.50", "", "5"),
            ("BTA-DEMO-52S", "BTA", 1_000_000, as_of + timedelta(weeks=52), "6.50", "", "5"),
            ("OTA-DEMO-2A", "OTA", 10_000, as_of.replace(year=as_of.year + 2), "7.50", "100", "10"),
        )
    ]
    counterparties: list[Row] = [
        {
            "counterparty_id": counterparty_id,
            "counterparty_name": name,
            "counterparty_type": kind,
            "country": country,
            "is_synthetic": "true",
        }
        for counterparty_id, name, kind, country in COUNTERPARTIES
    ]
    exposures: list[Row] = [
        {
            "exposure_id": f"ENG-{as_of:%Y%m%d}-{index:03d}",
            "entity_id": f"BQ-{code}",
            "counterparty_id": counterparty_id,
            "as_of_date": as_of,
            "product": product,
            "amount": amount * MILLION,
            "days_past_due": days_past_due,
            "provision_amount": provision * MILLION,
            "guarantee": guarantee,
            "is_synthetic": "true",
        }
        for index, (
            code,
            counterparty_id,
            product,
            amount,
            days_past_due,
            provision,
            guarantee,
        ) in enumerate(EXPOSURES, start=1)
    ]
    balances: list[Row] = [
        {
            "balance_id": f"BIL-{as_of:%Y%m%d}-{code}",
            "entity_id": f"BQ-{code}",
            "as_of_date": as_of,
            **{name: amount * MILLION for name, amount in zip(BALANCE_ITEMS, amounts, strict=True)},
            "is_synthetic": "true",
        }
        for code, amounts in BALANCES.items()
    ]
    return {
        "treasury_entity": entities,
        "treasury_cash_position": positions,
        "treasury_cash_flow": cash_flows,
        "treasury_instrument_catalog": instruments,
        "treasury_counterparty": counterparties,
        "treasury_exposure": exposures,
        "treasury_regulatory_balance": balances,
    }


def write_datasets(datasets: dict[str, list[Row]], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for dataset, rows in datasets.items():
        path = output_dir / f"{dataset}.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        paths.append(path)
    return paths


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Génère le jeu synthétique du démonstrateur")
    parser.add_argument("--as-of", type=date.fromisoformat, default=DEFAULT_AS_OF)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args(argv)
    for path in write_datasets(build_datasets(args.as_of, args.seed), args.output):
        print(path)


if __name__ == "__main__":
    main()
