from datetime import date
from decimal import Decimal

import pytest

from app import db
from app.family.models import DonationCarryforward, Family, FamilyMember, IncomeStatement, TaxReturn
from app.service.tax_service import estimate_tax
from tests import test_stock_import as import_fixtures

app = import_fixtures.app


@pytest.fixture()
def donation_return(app):
    tax_return = TaxReturn(
        family=Family(
            members=[
                FamilyMember(
                    role="taxpayer1",
                    position=1,
                    first_name="Ada",
                    last_name="Example",
                    date_of_birth=date(1980, 1, 1),
                )
            ]
        ),
        year=2026,
        has_donation_statements=True,
        has_income_statements=True,
        income_statements=[
            IncomeStatement(
                taxpayer_role="taxpayer1",
                employer_name="Example",
                known_employment_income=Decimal(60000),
            )
        ],
    )
    db.session.add(tax_return)
    db.session.commit()
    return tax_return


def statement(client, return_id, category="people_in_need", amount="1500", **extra):
    return client.post(
        f"/api/tax-returns/{return_id}/donation-statements",
        json={
            "name": "Example",
            "amount": amount,
            "donation_type": category,
            **extra,
        },
    )


@pytest.mark.parametrize("year", range(2021, 2028))
def test_contextual_metadata_and_unpublished_boxes(app, year):
    client = app.test_client()
    response = client.get(f"/api/donation-types?filing_year={year}")
    assert response.status_code == 200
    assert len(response.json) == 7
    for category in response.json:
        assert category["income_year"] == year - 1
        assert category["guidance"]
        assert category["periods"]
        if year == 2027:
            assert all(period["tax_return_box"] is None for period in category["periods"])
    if year == 2026:
        aid = next(row for row in response.json if row["code"] == "people_in_need")
        assert [p["tax_return_box"] for p in aid["periods"]] == ["7UD", "7UQ"]
        assert [p["ceiling"] for p in aid["periods"]] == [1000, 2000]


def test_metadata_requires_explicit_supported_year(app):
    client = app.test_client()
    assert client.get("/api/donation-types").status_code == 400
    assert client.get("/api/donation-types?filing_year=bad").status_code == 400
    assert client.get("/api/donation-types?filing_year=2098").status_code == 422


def test_full_amount_period_default_and_period_update(app, donation_return):
    client = app.test_client()
    created = statement(client, donation_return.id)
    assert created.status_code == 201
    assert created.json["amount"] == "1500.00"
    assert created.json["payment_period"] == "before_change"
    early = estimate_tax(donation_return.id)
    assert early["donation_buckets"][0]["eligible"] == 1000
    url = f"/api/donation-statements/{created.json['id']}"
    body = {
        "name": "Later",
        "amount": "1500",
        "donation_type": "people_in_need",
        "payment_period": "from_change",
    }
    assert client.put(url, json=body).status_code == 200
    late = estimate_tax(donation_return.id)
    assert late["donation_buckets"][0]["eligible"] == 1500
    del body["payment_period"]
    assert client.put(url, json=body).json["payment_period"] == "from_change"
    assert (
        statement(
            client, donation_return.id, "public_interest", payment_period="from_change"
        ).status_code
        == 400
    )
    assert statement(client, donation_return.id, payment_period="annual").status_code == 400


@pytest.mark.parametrize(
    ("category", "field"),
    [
        ("people_in_need", "charity_donation_7UD"),
        ("european_people_in_need", "charity_donation_7VA"),
        ("public_interest", "charity_donation_7UF"),
        ("european_public_interest", "charity_donation_7VC"),
        ("religious_heritage", "charity_donation_7UJ"),
        ("political_party", "charity_donation_7UH"),
        ("election_campaign", "charity_donation_7UF"),
    ],
)
def test_every_category_is_wired_into_estimates(app, donation_return, category, field):
    baseline = estimate_tax(donation_return.id)
    response = statement(app.test_client(), donation_return.id, category, "500")
    assert response.status_code == 201
    estimate = estimate_tax(donation_return.id)
    assert estimate["tax_result"][field] == 500
    assert estimate["net_taxes"] < baseline["net_taxes"]
    assert estimate["fiscal_advantages"]["used"] == 0


def test_box_aggregation_precedes_rounding(app, donation_return):
    client = app.test_client()
    for _ in range(2):
        assert statement(client, donation_return.id, "public_interest", "0.25").status_code == 201
    general = estimate_tax(donation_return.id)["donation_buckets"][-1]
    assert general["eligible"] == 1


def test_manual_balances_are_atomic_read_only_and_independent(app, donation_return):
    client = app.test_client()
    url = f"/api/tax-returns/{donation_return.id}/donation-carryforwards"
    assert client.get(url).json == []
    data = [
        {"origin_income_year": 2020, "amount": "500.00"},
        {"origin_income_year": 2024, "amount": "1000.00"},
    ]
    assert client.put(url, json=data).json == data
    first = estimate_tax(donation_return.id)
    assert estimate_tax(donation_return.id) == first
    assert client.get(url).json == data
    assert first["donation_carryforwards"][0]["consumed"] == 500
    assert first["donation_carryforwards"][1]["consumed"] == 1000
    for invalid in (
        [{"origin_income_year": 2019, "amount": 1}],
        [{"origin_income_year": 2025, "amount": 1}],
        [{"origin_income_year": True, "amount": 1}],
        [{"origin_income_year": 2024, "amount": "NaN"}],
        [{"origin_income_year": 2024, "amount": -1}],
        [{"origin_income_year": 2024, "amount": "1.001"}],
        [data[0], data[0]],
        {},
    ):
        assert client.put(url, json=invalid).status_code == 400
        assert client.get(url).json == data
    # An unrelated saved return must never supply balances automatically.
    prior = TaxReturn(
        family=donation_return.family,
        year=2025,
        has_donation_statements=True,
        donation_carryforwards=[DonationCarryforward(origin_income_year=2023, amount=999)],
    )
    db.session.add(prior)
    db.session.commit()
    assert estimate_tax(donation_return.id) == first
    # Replace existing origins without unique-constraint failures; remove omitted years.
    assert client.put(url, json=[{"origin_income_year": 2024, "amount": "200"}]).status_code == 200
    assert client.get(url).json == [{"origin_income_year": 2024, "amount": "200.00"}]
    assert client.put(url, json=[]).json == []


def test_disabled_group_and_archive_preserve_balances(app, donation_return):
    client = app.test_client()
    url = f"/api/tax-returns/{donation_return.id}/donation-carryforwards"
    data = [{"origin_income_year": 2024, "amount": "500.00"}]
    assert client.put(url, json=data).status_code == 200
    assert statement(client, donation_return.id, "public_interest", "1000").status_code == 201
    donation_return.has_donation_statements = False
    db.session.commit()
    assert client.get(url).json == data
    assert client.put(url, json=[]).status_code == 409
    disabled = estimate_tax(donation_return.id)
    assert disabled["donation_summary"]["potential_reduction"] == 0
    assert all(balance["opening"] == 0 for balance in disabled["donation_carryforwards"])
    donation_return.has_donation_statements = True
    donation_return.family.is_archived = True
    db.session.commit()
    assert client.get(url).status_code == client.put(url, json=[]).status_code == 410


def test_carryforwards_cascade_on_delete(app, donation_return):
    donation_return.donation_carryforwards.append(
        DonationCarryforward(origin_income_year=2024, amount=1)
    )
    db.session.commit()
    db.session.delete(donation_return)
    db.session.commit()
    assert DonationCarryforward.query.count() == 0
