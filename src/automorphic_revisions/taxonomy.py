"""Canonical US-GAAP / IFRS XBRL metric taxonomy and split-ratio guards."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MetricSpec:
    canonical: str
    statement_kind: str  # "duration" (income/cashflow) | "instant" (balance sheet)
    expected_unit_prefix: str  # "USD" | "USD/shares"
    is_per_share: bool
    tags: tuple[str, ...]  # ordered by priority; taxonomy namespace checked across us-gaap & ifrs-full


CORE_METRICS: tuple[MetricSpec, ...] = (
    MetricSpec(
        canonical="revenue",
        statement_kind="duration",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
            "SalesRevenueGoodsNet",
            "Revenue",
        ),
    ),
    MetricSpec(
        canonical="net_income",
        statement_kind="duration",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "NetIncomeLoss",
            "ProfitLoss",
            "NetIncomeLossAvailableToCommonStockholdersBasic",
        ),
    ),
    MetricSpec(
        canonical="operating_income",
        statement_kind="duration",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "OperatingIncomeLoss",
            "ProfitLossFromOperatingActivities",
        ),
    ),
    MetricSpec(
        canonical="gross_profit",
        statement_kind="duration",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=("GrossProfit",),
    ),
    MetricSpec(
        canonical="operating_cash_flow",
        statement_kind="duration",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
            "CashFlowsFromUsedInOperatingActivities",
        ),
    ),
    MetricSpec(
        canonical="eps_diluted",
        statement_kind="duration",
        expected_unit_prefix="USD/shares",
        is_per_share=True,
        tags=(
            "EarningsPerShareDiluted",
            "DilutedEarningsLossPerShare",
        ),
    ),
    MetricSpec(
        canonical="total_assets",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=("Assets",),
    ),
    MetricSpec(
        canonical="total_liabilities",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=("Liabilities",),
    ),
    MetricSpec(
        canonical="stockholders_equity",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "StockholdersEquity",
            "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
            "Equity",
        ),
    ),
    MetricSpec(
        canonical="cash_and_equivalents",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "CashAndCashEquivalentsAtCarryingValue",
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
            "CashAndCashEquivalents",
        ),
    ),
    MetricSpec(
        canonical="accounts_receivable",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "AccountsReceivableNetCurrent",
            "ReceivablesNetCurrent",
        ),
    ),
    MetricSpec(
        canonical="inventory",
        statement_kind="instant",
        expected_unit_prefix="USD",
        is_per_share=False,
        tags=(
            "InventoryNet",
            "Inventories",
        ),
    ),
)

TAG_TO_SPEC: dict[str, MetricSpec] = {
    tag: spec for spec in CORE_METRICS for tag in spec.tags
}

# Standard forward and reverse stock split multipliers to avoid misclassifying
# split-adjusted comparative EPS values as accounting manipulation.
COMMON_SPLIT_RATIOS: tuple[float, ...] = (
    2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 15.0, 20.0, 25.0, 50.0, 100.0,
    1.5, 1.25, 1.2, 1.1,
    1 / 2.0, 1 / 3.0, 1 / 4.0, 1 / 5.0, 1 / 6.0, 1 / 7.0, 1 / 8.0,
    1 / 10.0, 1 / 15.0, 1 / 20.0, 1 / 25.0, 1 / 50.0, 1 / 100.0,
    2 / 3.0, 4 / 5.0, 3 / 2.0,
)

# Periodic report forms eligible for XBRL financial revision tracking
PERIODIC_FORMS: frozenset[str] = frozenset(
    {"10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "20-F/A", "40-F", "40-F/A"}
)

AMENDED_FORMS: frozenset[str] = frozenset({"10-K/A", "10-Q/A", "20-F/A", "40-F/A"})

# High-severity SEC red-flag events extracted from submissions metadata
RED_FLAG_8K_ITEMS: dict[str, str] = {
    "4.02": "non_reliance_restatement_8k_402",
    "4.01": "auditor_change_8k_401",
    "3.01": "delisting_notice_8k_301",
    "1.03": "bankruptcy_or_receivership_8k_103",
    "2.04": "debt_acceleration_default_8k_204",
}

RED_FLAG_FORMS: dict[str, str] = {
    "NT 10-K": "late_filing_nt_10k",
    "NT 10-Q": "late_filing_nt_10q",
    "NT 20-F": "late_filing_nt_20f",
    "25-NSE": "exchange_delisting_25nse",
    "25": "issuer_delisting_25",
}
