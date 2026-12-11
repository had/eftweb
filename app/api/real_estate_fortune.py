"""Atomic, return-scoped IFI declaration reads and writes."""

import re
from datetime import date

from flask import current_app, jsonify, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.family.models import DonationStatement, RealEstateProperty, TaxReturn
from app.family.real_estate_fortune import IfiAsset, IfiDebt, IfiDonation, RealEstateFortune
from easyfrenchtax.real_estate_fortune import calculate_real_estate_fortune, money

from . import api

DEBT_CATEGORIES = ("acquisition", "works", "property_tax", "other_eligible")
HEADER_FIELDS = {
    "reviewed",
    "previous_deadline",
    "current_deadline",
    "donation_window_confirmed",
    "deadline_context",
    "debt_limit_exception_reason",
}


def empty_declaration():
    return {
        "reviewed": False,
        "previous_deadline": None,
        "current_deadline": None,
        "donation_window_confirmed": False,
        "deadline_context": "",
        "debt_limit_exception_reason": "",
        "assets": [],
        "debts": [],
        "donations": [],
    }


def string(value, label, maximum=256, required=True):
    if (
        not isinstance(value, str)
        or len(value.strip()) > maximum
        or (required and not value.strip())
    ):
        raise ValueError(
            f"{label} must be {'nonempty text' if required else 'text'} of at most {maximum} characters"
        )
    return value.strip()


def iso_date(value, label):
    try:
        parsed = date.fromisoformat(value) if isinstance(value, str) else None
        if parsed is None or parsed.isoformat() != value:
            raise ValueError()
        return parsed
    except ValueError as error:
        raise ValueError(f"{label} must be a date in YYYY-MM-DD format") from error


def validate_declaration(data, tax_return):
    if not isinstance(data, dict) or set(data) - HEADER_FIELDS - {"assets", "debts", "donations"}:
        raise ValueError("Provide a complete IFI declaration object with supported fields")
    values = empty_declaration()
    values.update(data)
    for field in ("reviewed", "donation_window_confirmed"):
        if type(values[field]) is not bool:
            raise ValueError(f"{field} must be a boolean")
    for field, maximum in (("deadline_context", 256), ("debt_limit_exception_reason", 1000)):
        values[field] = string(values[field], field, maximum, required=False)
    for field in ("previous_deadline", "current_deadline"):
        if values[field] not in (None, ""):
            values[field] = iso_date(values[field], field).isoformat()
        else:
            values[field] = None
    if values["donation_window_confirmed"] and not (
        values["previous_deadline"] and values["current_deadline"] and values["deadline_context"]
    ):
        raise ValueError(
            "Confirm the applicable deadlines and provide their filing method/zone context"
        )
    # Full replacement must always contain all three collections, including empty ones.
    for group, model, fields in (
        (
            "assets",
            IfiAsset,
            {"id", "source_property_id", "name", "value", "is_principal_home", "property_kind"},
        ),
        (
            "debts",
            IfiDebt,
            {"id", "asset_id", "description", "category", "outstanding_amount", "eligible_amount"},
        ),
        (
            "donations",
            IfiDonation,
            {
                "id",
                "recipient",
                "payment_date",
                "receipt_reference",
                "amount",
                "income_donation_id",
                "recipient_location",
            },
        ),
    ):
        rows = data.get(group)
        if not isinstance(rows, list) or len(rows) > 500:
            raise ValueError(f"{group} must be an array of at most 500 rows")
        identifiers = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) - fields:
                raise ValueError(f"Invalid {group} row")
            key = row.get("id")
            if (
                not isinstance(key, str)
                or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key)
                or key in identifiers
            ):
                raise ValueError(
                    f"{group} identifiers must be unique strings of at most 64 letters, digits, hyphens or underscores"
                )
            identifiers.add(key)
            existing = db.session.get(model, key)
            if existing and existing.declaration_id != getattr(
                tax_return.real_estate_fortune, "id", None
            ):
                raise ValueError("IFI row does not belong to this return")
            category_field = (
                "property_kind"
                if group == "assets"
                else "recipient_location" if group == "donations" else None
            )
            if category_field and category_field not in row:
                row[category_field] = getattr(existing, category_field, None)
        values[group] = [dict(row) for row in rows]
    sources = set()
    for row in values["assets"]:
        row["name"] = string(row.get("name"), "Property name")
        row["value"] = format(money(row.get("value")), ".2f")
        if type(row.get("is_principal_home")) is not bool:
            raise ValueError("is_principal_home must be a boolean")
        if row.get("property_kind") not in (None, "built", "unbuilt"):
            raise ValueError("Select built or other unbuilt property for the IFI filing category")
        if row["is_principal_home"] and row.get("property_kind") == "unbuilt":
            raise ValueError("A principal home must be built property")
        source_id = row.setdefault("source_property_id", None)
        if source_id is not None:
            if type(source_id) is not int or source_id <= 0 or source_id in sources:
                raise ValueError(
                    "Inventory properties may be transferred only once per declaration"
                )
            source = db.session.get(RealEstateProperty, source_id)
            if source is None or source.family_id != tax_return.family_id:
                raise ValueError("Inventory property does not belong to this family")
            sources.add(source_id)
    for row in values["debts"]:
        row["description"] = string(row.get("description"), "Debt description")
        if row.get("category") not in DEBT_CATEGORIES:
            raise ValueError("Select a supported debt category")
        for field in ("outstanding_amount", "eligible_amount"):
            row[field] = format(money(row.get(field)), ".2f")
        if not isinstance(row.get("asset_id"), str):
            raise ValueError("Select a declared property for each debt")
    receipts = set()
    for row in values["donations"]:
        row["recipient"] = string(row.get("recipient"), "Donation recipient")
        if row.get("recipient_location") not in (None, "france", "europe"):
            raise ValueError(
                "Select France or another eligible European state for the donation recipient"
            )
        row["receipt_reference"] = string(
            row.get("receipt_reference", ""), "Receipt reference", required=False
        )
        if row["receipt_reference"]:
            receipt = (row["recipient"].casefold(), row["receipt_reference"].casefold())
            if receipt in receipts:
                raise ValueError("This IFI receipt is already allocated in the declaration")
            receipts.add(receipt)
        row["payment_date"] = iso_date(row.get("payment_date"), "Donation payment date").isoformat()
        row["amount"] = format(money(row.get("amount")), ".2f")
        linked_id = row.setdefault("income_donation_id", None)
        if linked_id is not None:
            linked = (
                db.session.get(DonationStatement, linked_id) if type(linked_id) is int else None
            )
            if not linked or linked.tax_return_id != tax_return.id:
                raise ValueError("Linked income-tax donation does not belong to this return")
            if linked.amount and money(row["amount"]):
                raise ValueError(
                    "The linked donation is already allocated to income tax; enter only a separate, unclaimed portion"
                )
    calculate_real_estate_fortune(tax_return.year, values)
    return values


@api.route("/api/tax-returns/<int:tax_return_id>/real-estate-fortune", methods=["GET", "PUT"])
def real_estate_fortune(tax_return_id):
    try:
        if request.method == "PUT":
            if db.engine.dialect.name == "sqlite":
                db.session.execute(text("BEGIN IMMEDIATE"))
            else:
                db.session.query(TaxReturn).filter_by(id=tax_return_id).with_for_update().first()
        tax_return = db.session.get(TaxReturn, tax_return_id)
        if tax_return is None:
            return jsonify(error="Tax return not found"), 404
        if tax_return.is_archived or tax_return.family.is_archived:
            return jsonify(error="Tax return or family is archived"), 410
        declaration = tax_return.real_estate_fortune
        if request.method == "PUT":
            if not tax_return.has_real_estate_fortune:
                return jsonify(error="Enable Real estate fortune (IFI) before editing"), 409
            values = validate_declaration(request.get_json(silent=True), tax_return)
            if declaration is None:
                declaration = RealEstateFortune(tax_return=tax_return)
                db.session.add(declaration)
                db.session.flush()
            for field in HEADER_FIELDS:
                value = values[field]
                if field in ("previous_deadline", "current_deadline") and value:
                    value = date.fromisoformat(value)
                setattr(declaration, field, value)
            # Remove dependent debts before replacing properties with stable client IDs.
            declaration.debts.clear()
            db.session.flush()
            declaration.assets.clear()
            declaration.donations.clear()
            db.session.flush()
            declaration.assets = [
                IfiAsset(position=i, **row) for i, row in enumerate(values["assets"])
            ]
            db.session.flush()
            declaration.debts = [
                IfiDebt(position=i, **row) for i, row in enumerate(values["debts"])
            ]
            declaration.donations = [
                IfiDonation(
                    position=i, **{**row, "payment_date": date.fromisoformat(row["payment_date"])}
                )
                for i, row in enumerate(values["donations"])
            ]
            db.session.commit()
        return jsonify(declaration.to_dict() if declaration else empty_declaration())
    except (ValueError, KeyError) as error:
        return jsonify(error=str(error)), 400
    except SQLAlchemyError:
        current_app.logger.exception("Could not save IFI declaration")
        return jsonify(error="Could not save IFI declaration. Please try again."), 500
    finally:
        if request.method == "PUT":
            db.session.rollback()
