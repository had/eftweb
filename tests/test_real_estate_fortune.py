from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import sqlalchemy as sa
from flask_migrate import downgrade, upgrade
from sqlalchemy.exc import SQLAlchemyError

from app import create_app, db
from app.family.models import DonationStatement, Family, RealEstateProperty, TaxReturn
from app.family.real_estate_fortune import IfiAsset, IfiDebt, IfiDonation, RealEstateFortune
from app.service import tax_service
from config import TestingConfig
from easyfrenchtax.real_estate_fortune import calculate_real_estate_fortune


def declaration(value="1350000", **changes):
    return {
        "reviewed": True,
        "assets": [{"id": "home", "name": "Home", "value": value, "is_principal_home": False}],
        "debts": [],
        "donations": [],
        **changes,
    }


def debt(amount="100000", **changes):
    return {
        "id": "loan",
        "asset_id": "home",
        "description": "Mortgage",
        "category": "acquisition",
        "outstanding_amount": amount,
        "eligible_amount": amount,
        **changes,
    }


def donation(amount="1000", **changes):
    return {
        "id": "gift",
        "recipient": "Eligible foundation",
        "amount": amount,
        "payment_date": "2026-03-01",
        "receipt_reference": "Receipt-1",
        **changes,
    }


@pytest.mark.parametrize("year", range(2021, 2028))
@pytest.mark.parametrize(
    "wealth,expected",
    [
        ("800000", "0.00"),
        ("1300000", "0.00"),
        ("1300001", "1250.00"),
        ("1350000", "2225.00"),
        ("1400000", "3200.00"),
        ("2570000", "11390.00"),
        ("5000000", "35690.00"),
        ("10000000", "98190.00"),
        ("11000000", "113190.00"),
    ],
)
def test_scale_boundaries_and_supported_years(year, wealth, expected):
    result = calculate_real_estate_fortune(year, declaration(wealth))
    assert result["estimated_ifi"] == expected
    assert result["provisional"] is (year == 2027)
    assert result["as_of"] == f"{year}-01-01"


def test_debt_principal_home_and_global_limits():
    data = declaration("2000000", debts=[debt("800000")])
    data["assets"][0]["is_principal_home"] = True
    result = calculate_real_estate_fortune(2026, data)
    assert result["taxable_assets"] == "1400000.00"
    assert result["allowed_debt"] == "800000.00"  # no 30% reduction of the debt
    data["debts"] = [debt("2000000")]
    assert calculate_real_estate_fortune(2026, data)["allowed_debt"] == "1400000.00"
    data = declaration("6000000", debts=[debt("4000000")])
    result = calculate_real_estate_fortune(2026, data)
    assert result["allowed_debt"] == "3800000.00"
    assert result["net_taxable_wealth"] == "2200000.00"
    data["debt_limit_exception_reason"] = "All debts financed our genuine property acquisitions."
    assert calculate_real_estate_fortune(2026, data)["allowed_debt"] == "4000000.00"
    assert (
        calculate_real_estate_fortune(2026, declaration("0", debts=[debt("1")]))["estimated_ifi"]
        == "0.00"
    )


def test_donation_reduction_caps_dates_and_aggregation():
    data = declaration(
        donations=[donation()],
        previous_deadline="2025-06-05",
        current_deadline="2026-06-04",
        donation_window_confirmed=True,
    )
    result = calculate_real_estate_fortune(2026, data)
    assert result["estimated_ifi"] == "1475.00"
    assert result["provisional"] is False
    for payment in ("2025-06-06", "2026-06-04"):
        data["donations"][0]["payment_date"] = payment
        assert calculate_real_estate_fortune(2026, data)["donation_reduction"] == "750.00"
    for payment in ("2025-06-05", "2026-06-05", "2024-12-31"):
        data["donations"][0]["payment_date"] = payment
        with pytest.raises(ValueError, match="window"):
            calculate_real_estate_fortune(2026, data)
    result = calculate_real_estate_fortune(
        2026, declaration("11000000", donations=[donation("100000")])
    )
    assert result["donation_reduction"] == "50000.00"
    assert result["provisional"] is True
    assert (
        calculate_real_estate_fortune(2026, declaration(donations=[donation("10000")]))[
            "estimated_ifi"
        ]
        == "0.00"
    )
    data = declaration(donations=[donation("0.25", id=f"gift-{i}") for i in range(4)])
    assert calculate_real_estate_fortune(2026, data)["eligible_donations"] == "1.00"
    assert calculate_real_estate_fortune(2026, data)["donation_reduction"] == "1.00"
    with pytest.raises(ValueError, match="2099"):
        calculate_real_estate_fortune(2099, declaration())


def test_official_simulator_rounds_scale_and_decote_before_subtraction():
    # Compared with the public 2024 IFI simulator on 2026-12-10:
    # https://simulateur-ir-ifi.impots.gouv.fr/ifi/2024/calcul_ifi/index.htm
    result = calculate_real_estate_fortune(
        2024, declaration("1374026", donations=[donation("1001", payment_date="2024-03-01")])
    )
    assert result["gross_ifi"] == "3018.00"
    assert result["decote"] == "325.00"
    assert result["ifi_before_donations"] == "2693.00"
    assert result["donation_reduction"] == "751.00"
    assert result["estimated_ifi"] == "1942.00"


def filing_values(result):
    return {
        row["code"]: row.get("amount", row.get("checked"))
        for row in result["declaration_fields"]["fields"]
    }


def test_filing_boxes_use_taxable_property_deductible_debt_and_donation_payments():
    data = declaration(
        "2000000",
        debts=[debt("100000", category="works"), debt("200000", id="other")],
        donations=[
            donation("1000", recipient_location="france"),
            donation("2000", id="europe", recipient_location="europe"),
        ],
        previous_deadline="2025-06-05",
        current_deadline="2026-06-04",
        donation_window_confirmed=True,
    )
    data["assets"][0].update(is_principal_home=True, property_kind="built")
    data["assets"] += [
        {
            "id": "flat",
            "name": "Apartment",
            "value": "400000",
            "is_principal_home": False,
            "property_kind": "built",
        },
        {
            "id": "land",
            "name": "Land",
            "value": "200000",
            "is_principal_home": False,
            "property_kind": "unbuilt",
        },
    ]
    result = calculate_real_estate_fortune(2026, data)
    assert result["declaration_fields"]["status"] == "ready"
    assert filing_values(result) == {
        "0IF": True,
        "9AA": "1400000.00",
        "9AB": "400000.00",
        "9BB": "200000.00",
        "9GF": "100000.00",
        "9GH": "200000.00",
        "9NC": "1000.00",
        "9NG": "2000.00",
    }
    assert result["donation_reduction"] == "2250.00"
    assert result["declaration_fields"]["source_url"].endswith("2042-ifi_5478.pdf")


def test_filing_debt_split_reconciles_principal_home_and_global_caps():
    data = declaration(
        "6000000", debts=[debt("3000000", category="works"), debt("1000000", id="other")]
    )
    data["assets"][0]["property_kind"] = "built"
    result = calculate_real_estate_fortune(2026, data)
    assert filing_values(result)["9GF"] == "2850000.00"
    assert filing_values(result)["9GH"] == "950000.00"
    assert result["allowed_debt"] == "3800000.00"
    data = declaration(
        "2000000", debts=[debt("1000000", category="works"), debt("1000000", id="other")]
    )
    data["assets"][0].update(is_principal_home=True, property_kind="built")
    data["assets"].append(
        {
            "id": "other",
            "name": "Other",
            "value": "2000000",
            "is_principal_home": False,
            "property_kind": "built",
        }
    )
    result = calculate_real_estate_fortune(2026, data)
    assert filing_values(result)["9GF"] == filing_values(result)["9GH"] == "700000.00"
    assert result["allowed_debt"] == "1400000.00"


def test_filing_fields_never_guess_unknown_classifications_or_future_form_labels():
    result = calculate_real_estate_fortune(2026, declaration(donations=[donation()]))
    assert filing_values(result) == {"0IF": True}
    assert result["declaration_fields"]["status"] == "incomplete"
    notes = " ".join(result["declaration_fields"]["notes"])
    assert "property type" in notes and "recipient location" in notes and "deadlines" in notes
    result = calculate_real_estate_fortune(2027, declaration())
    assert result["declaration_fields"]["status"] == "unpublished"
    assert filing_values(result) == {}
    result = calculate_real_estate_fortune(2026, declaration("1300000"))
    assert result["declaration_fields"]["status"] == "not_required"
    assert filing_values(result) == {}
    # Filing is still required when donations reduce the payable tax to zero.
    data = declaration(
        donations=[donation("10000", recipient_location="france")],
        previous_deadline="2025-06-05",
        current_deadline="2026-06-04",
        donation_window_confirmed=True,
    )
    data["assets"][0]["property_kind"] = "built"
    result = calculate_real_estate_fortune(2026, data)
    assert result["estimated_ifi"] == "0.00"
    assert filing_values(result)["0IF"] is True
    assert filing_values(result)["9NC"] == "10000.00"


def test_declared_box_rounding_agrees_with_ifi_totals():
    data = declaration(
        "1500000.25", debts=[debt("0.50", category="works"), debt("0.50", id="other")]
    )
    data["assets"][0]["property_kind"] = "built"
    data["assets"].append(
        {
            "id": "land",
            "name": "Land",
            "value": "0.25",
            "is_principal_home": False,
            "property_kind": "unbuilt",
        }
    )
    result = calculate_real_estate_fortune(2026, data)
    boxes = filing_values(result)
    assert result["taxable_assets"] == boxes["9AB"] == "1500000.00"
    assert boxes["9GF"] == boxes["9GH"] == "1.00"
    assert result["allowed_debt"] == "2.00"
    assert result["net_taxable_wealth"] == "1499998.00"


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setattr(TestingConfig, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def create_return(year=2026):
    item = TaxReturn(
        family=Family(), year=year, has_real_estate_fortune=True, box_4ba=Decimal("10000")
    )
    db.session.add(item)
    db.session.commit()
    return item, f"/api/tax-returns/{item.id}/real-estate-fortune"


def test_snapshot_roundtrip_inventory_deletion_and_disable_retention(app):
    client = app.test_client()
    item, url = create_return()
    assert client.get(url).json["reviewed"] is False
    assert RealEstateFortune.query.count() == 0
    source = RealEstateProperty(
        family=item.family,
        name="Live home",
        estimated_value=4000000,
        acquisition_date=date(2000, 1, 1),
    )
    db.session.add(source)
    db.session.commit()
    data = declaration(debts=[debt()], donations=[donation()])
    data["assets"][0]["source_property_id"] = source.id
    response = client.put(url, json=data)
    assert response.status_code == 200, response.json
    saved = response.json
    assert client.put(url, json=saved).json == saved  # stable IDs, no duplication
    source.estimated_value = 10
    db.session.commit()
    assert client.get(url).json == saved
    assert (
        client.delete(f"/api/families/{item.family_id}/properties/{source.id}").status_code == 204
    )
    saved["assets"][0]["source_property_id"] = None
    assert client.get(url).json == saved
    endpoint = f"/api/tax-returns/{item.id}"
    assert (
        client.put(endpoint, json={"has_real_estate_fortune": False}).json["box_4ba"] == "10000.00"
    )
    assert client.put(url, json=saved).status_code == 409
    assert client.get(endpoint + "/estimation").json["real_estate_fortune"]["status"] == "disabled"
    client.put(endpoint, json={"has_real_estate_fortune": True})
    assert client.get(url).json == saved
    assert (
        client.get(endpoint + "/estimation").json["real_estate_fortune"]["estimated_ifi"] == "0.00"
    )
    db.session.delete(item.family)
    db.session.commit()
    assert (
        RealEstateFortune.query.count()
        == IfiAsset.query.count()
        == IfiDebt.query.count()
        == IfiDonation.query.count()
        == 0
    )


@pytest.mark.parametrize(
    "change",
    [
        {"reviewed": False},
        {"reviewed": "true"},
        {"assets": None},
        {"debts": {}},
        {"previous_deadline": "20250605"},
        {"previous_deadline": "2025-06-05"},
        {"previous_deadline": "2024-06-05", "current_deadline": "2026-06-05"},
        {"donation_window_confirmed": True},
        {"unknown": True},
        {"debts": [debt(asset_id="another-return")]},
        {"debts": [debt(eligible_amount="100001")]},
        {"debts": [debt(category="not-eligible")]},
        {"donations": [donation(payment_date="2024-12-31")]},
        {"donations": [donation(amount="NaN")]},
    ],
)
def test_invalid_declaration_is_atomic(app, change):
    item, url = create_return()
    client = app.test_client()
    saved = client.put(url, json=declaration()).json
    assert client.put(url, json=declaration(**change)).status_code == 400
    assert client.get(url).json == saved


@pytest.mark.parametrize(
    "value", [None, "", True, "-1", "1.001", "NaN", "Infinity", "1000000000000"]
)
def test_invalid_money_does_not_create_declaration(app, value):
    _, url = create_return()
    assert app.test_client().put(url, json=declaration(value)).status_code == 400
    assert RealEstateFortune.query.count() == 0


def test_foreign_ids_duplicate_sources_and_receipts_are_rejected(app):
    first, url = create_return()
    other, other_url = create_return()
    client = app.test_client()
    saved = client.put(other_url, json=declaration()).json
    assert client.put(url, json=saved).status_code == 400
    source = RealEstateProperty(family=other.family, name="Other", estimated_value=100)
    db.session.add(source)
    db.session.commit()
    data = declaration()
    data["assets"][0]["source_property_id"] = source.id
    assert client.put(url, json=data).status_code == 400
    source.family = first.family
    db.session.commit()
    data["assets"] += [{**data["assets"][0], "id": "second"}]
    assert client.put(url, json=data).status_code == 400
    assert (
        client.put(url, json=declaration(donations=[donation(), donation(id="second")])).status_code
        == 400
    )
    ir_gift = DonationStatement(
        tax_return=first, name="IR gift", amount=1000, donation_type="public_interest"
    )
    db.session.add(ir_gift)
    db.session.commit()
    assert (
        client.put(
            url, json=declaration(donations=[donation(income_donation_id=ir_gift.id)])
        ).status_code
        == 400
    )
    assert ir_gift.amount == 1000


def test_independent_estimation_and_request_level_errors(app, monkeypatch):
    item, url = create_return()
    client = app.test_client()
    endpoint = f"/api/tax-returns/{item.id}/estimation"
    assert client.get(endpoint).json["real_estate_fortune"]["status"] == "unprepared"
    assert client.put(url, json=declaration(donations=[donation()])).status_code == 200
    result = client.get(endpoint).json
    assert result["income_tax"]["status"] == "ready"
    assert result["real_estate_fortune"]["estimated_ifi"] == "1475.00"
    with monkeypatch.context() as patch:

        def fail(*args):
            raise ValueError("Invalid income")

        patch.setattr(tax_service, "_estimate_income_tax", fail)
        result = client.get(endpoint).json
        assert result["income_tax"] == {"status": "error", "error": "Invalid income"}
        assert "net_taxes" not in result
        assert result["real_estate_fortune"]["estimated_ifi"] == "1475.00"
    with monkeypatch.context() as patch:
        patch.setattr(
            tax_service,
            "calculate_real_estate_fortune",
            lambda *args: (_ for _ in ()).throw(ValueError("Invalid IFI")),
        )
        result = client.get(endpoint).json
        assert result["income_tax"]["status"] == "ready"
        assert result["net_taxes"] is not None
        assert result["real_estate_fortune"] == {"status": "error", "error": "Invalid IFI"}
    item.year = 2099
    db.session.commit()
    result = client.get(endpoint).json
    assert result["income_tax"]["status"] == result["real_estate_fortune"]["status"] == "error"
    for archived in (item, item.family):
        archived.is_archived = True
        db.session.commit()
        assert (
            client.get(endpoint).status_code
            == client.get(url).status_code
            == client.put(url, json=declaration()).status_code
            == 410
        )
        archived.is_archived = False
        db.session.commit()
    assert client.get("/api/tax-returns/999/estimation").status_code == 404


def test_linked_receipt_cannot_later_be_claimed_for_income_tax(app):
    item, url = create_return()
    item.has_donation_statements = True
    receipt = DonationStatement(
        tax_return=item,
        name="Receipt",
        amount=0,
        donation_type="public_interest",
        payment_period="annual",
    )
    db.session.add(receipt)
    db.session.commit()
    client = app.test_client()
    saved = client.put(url, json=declaration(donations=[donation(income_donation_id=receipt.id)]))
    assert saved.status_code == 200
    assert saved.json["donations"][0]["income_donation_id"] == receipt.id
    response = client.put(
        f"/api/donation-statements/{receipt.id}",
        json={"name": "Receipt", "amount": "1000", "donation_type": "public_interest"},
    )
    assert response.status_code == 400
    assert receipt.amount == 0
    # Also detect duplicates introduced outside the validated APIs.
    receipt.amount = 1000
    db.session.commit()
    result = client.get(f"/api/tax-returns/{item.id}/estimation").json
    assert result["income_tax"]["status"] == "ready"
    assert result["real_estate_fortune"]["status"] == "error"
    assert "duplicate" in result["real_estate_fortune"]["error"]
    assert client.delete(f"/api/donation-statements/{receipt.id}").status_code == 200
    result = client.get(url).json
    assert result["donations"][0]["income_donation_id"] is None
    assert result["donations"][0]["amount"] == "1000.00"


def test_combined_household_values_and_principal_home_validation(app):
    _, url = create_return()
    client = app.test_client()
    data = declaration("1000000")  # whole value for 60/40 ownership inside the household
    data["assets"].append(
        {
            "id": "inherited",
            "name": "Inherited half share",
            "value": "500000",
            "is_principal_home": False,
        }
    )
    saved = client.put(url, json=data)
    assert saved.status_code == 200
    assert calculate_real_estate_fortune(2026, saved.json)["taxable_assets"] == "1500000.00"
    assert all("owner" not in key for row in saved.json["assets"] for key in row)
    for row in data["assets"]:
        row["is_principal_home"] = True
    assert client.put(url, json=data).status_code == 400
    assert client.get(url).json == saved.json
    incomplete = {"reviewed": True, "assets": []}
    assert client.put(url, json=incomplete).status_code == 400
    assert client.get(url).json == saved.json


def test_failed_save_retains_previous_declaration(app, monkeypatch):
    _, url = create_return()
    client = app.test_client()
    saved = client.put(url, json=declaration()).json
    with monkeypatch.context() as patch:
        patch.setattr(
            db.session, "commit", lambda: (_ for _ in ()).throw(SQLAlchemyError("offline"))
        )
        assert client.put(url, json=declaration("5000000", debts=[debt()])).status_code == 500
    assert client.get(url).json == saved
    assert client.put(url, json=declaration("0")).json["assets"][0]["value"] == "0.00"


def test_filing_classifications_save_reload_and_appear_in_shared_estimation(app):
    item, url = create_return()
    data = declaration(
        donations=[donation(recipient_location="france")],
        previous_deadline="2025-06-05",
        current_deadline="2026-06-04",
        donation_window_confirmed=True,
        deadline_context="Online zone 3 · official calendar",
    )
    data["assets"][0]["property_kind"] = "built"
    client = app.test_client()
    saved = client.put(url, json=data)
    assert saved.status_code == 200
    assert client.get(url).json == saved.json
    result = client.get(f"/api/tax-returns/{item.id}/estimation").json["real_estate_fortune"]
    assert filing_values(result) == {"0IF": True, "9AB": "1350000.00", "9NC": "1000.00"}
    # Older clients omitting the new optional keys preserve existing classifications.
    del data["assets"][0]["property_kind"]
    del data["donations"][0]["recipient_location"]
    assert client.put(url, json=data).json == saved.json
    for kind in ("invalid", True):
        data["assets"][0]["property_kind"] = kind
        assert client.put(url, json=data).status_code == 400
    data["assets"][0]["property_kind"] = "built"
    data["donations"][0]["recipient_location"] = "unknown-country"
    assert client.put(url, json=data).status_code == 400
    assert client.get(url).json == saved.json


def test_migration_roundtrip_preserves_existing_data(tmp_path, monkeypatch):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'ifi.sqlite'}"
    )
    app = create_app("testing")
    monkeypatch.setattr(app.logger, "disabled", app.logger.disabled)
    migrations = str(Path(__file__).resolve().parents[1] / "migrations")
    with app.app_context():
        upgrade(directory=migrations, revision="a7d92e0c8431")
        with db.engine.begin() as conn:
            conn.execute(sa.text("INSERT INTO families (id) VALUES (1)"))
            conn.execute(
                sa.text(
                    "INSERT INTO tax_returns (id, family_id, year, has_income_statements, has_donation_statements, has_investment_statements, has_stock_statements, is_archived, box_4ba) VALUES (1,1,2026,0,0,0,0,0,123.45)"
                )
            )
            conn.execute(
                sa.text(
                    "INSERT INTO real_estate_properties (id, family_id, name, estimated_value) VALUES (1,1,'Home',1350000)"
                )
            )
        upgrade(directory=migrations, revision="ce82a10f47d6")
        item = db.session.get(TaxReturn, 1)
        assert item.has_real_estate_fortune is False
        assert item.box_4ba == Decimal("123.45")
        item.has_real_estate_fortune = True
        db.session.commit()
        assert (
            app.test_client()
            .put(
                "/api/tax-returns/1/real-estate-fortune",
                json=declaration(debts=[debt()], donations=[donation()]),
            )
            .status_code
            == 200
        )
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        db.session.remove()
        downgrade(directory=migrations, revision="a7d92e0c8431")
        assert "ifi_assets" not in sa.inspect(db.engine).get_table_names()
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT box_4ba FROM tax_returns")).scalar_one() == 123.45
            assert (
                conn.execute(sa.text("SELECT name FROM real_estate_properties")).scalar_one()
                == "Home"
            )
        upgrade(directory=migrations, revision="ce82a10f47d6")
        db.session.remove()
        db.engine.dispose()


def test_filing_category_migration_keeps_saved_values_unknown_until_classified(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        TestingConfig, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{tmp_path / 'ifi-categories.sqlite'}"
    )
    app = create_app("testing")
    monkeypatch.setattr(app.logger, "disabled", app.logger.disabled)
    migrations = str(Path(__file__).resolve().parents[1] / "migrations")
    with app.app_context():
        upgrade(directory=migrations, revision="ba7f3e91c602")
        with db.engine.begin() as conn:
            for sql in (
                "INSERT INTO families (id) VALUES (1)",
                "INSERT INTO tax_returns (id, family_id, year, has_income_statements, has_donation_statements, has_investment_statements, has_stock_statements, has_real_estate_fortune, is_archived) VALUES (1,1,2026,0,0,0,0,1,0)",
                "INSERT INTO real_estate_fortunes (id, tax_return_id, reviewed, donation_window_confirmed, deadline_context, debt_limit_exception_reason) VALUES (1,1,1,0,'','')",
                "INSERT INTO ifi_assets (id, declaration_id, position, name, value, is_principal_home) VALUES ('old-house',1,0,'Home',1350000.25,0)",
                "INSERT INTO ifi_debts (id, declaration_id, position, asset_id, description, category, outstanding_amount, eligible_amount) VALUES ('old-loan',1,0,'old-house','Loan','works',100,100)",
                "INSERT INTO ifi_donations (id, declaration_id, position, recipient, payment_date, receipt_reference, amount) VALUES ('old-gift',1,0,'Foundation','2026-03-01','Receipt',1000.25)",
            ):
                conn.execute(sa.text(sql))
        upgrade(directory=migrations, revision="ce82a10f47d6")
        saved = app.test_client().get("/api/tax-returns/1/real-estate-fortune").json
        assert saved["assets"][0]["value"] == "1350000.25"
        assert saved["assets"][0]["property_kind"] is None
        assert saved["donations"][0]["amount"] == "1000.25"
        assert saved["donations"][0]["recipient_location"] is None
        assert saved["debts"][0]["asset_id"] == "old-house"
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        db.session.remove()
        downgrade(directory=migrations, revision="ba7f3e91c602")
        with db.engine.connect() as conn:
            assert conn.execute(sa.text("SELECT value FROM ifi_assets")).scalar_one() == 1350000.25
            assert conn.execute(sa.text("SELECT amount FROM ifi_donations")).scalar_one() == 1000.25
            assert conn.execute(sa.text("PRAGMA foreign_key_check")).all() == []
        upgrade(directory=migrations, revision="ce82a10f47d6")
        db.session.remove()
        db.engine.dispose()
