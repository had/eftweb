"""Annual declaration amounts, independent of statement-group switches."""

from flask import current_app, jsonify, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.family.models import IncomeStatement, TaxReturn
from easyfrenchtax.monetary import required_monetary_amount

from . import api

ANNUAL_AMOUNT_FIELDS = ("box_3vz", "box_4ba")


def serialize_amounts(tax_return):
    return {
        field: IncomeStatement.amount_to_dict(getattr(tax_return, field))
        for field in ANNUAL_AMOUNT_FIELDS
    }


@api.route("/api/tax-returns/<int:tax_return_id>/annual-amounts", methods=["GET", "PUT"])
def annual_amounts(tax_return_id):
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
        if request.method == "PUT":
            data = request.get_json(silent=True)
            if not isinstance(data, dict) or set(data) - set(ANNUAL_AMOUNT_FIELDS):
                raise ValueError("Provide an object containing supported annual amounts")
            # Validate all supplied values before updating; omitted keys retain
            # their saved values as other annual fields are added in later chunks.
            values = {
                field: None if value in (None, "") else required_monetary_amount(value, field)
                for field, value in data.items()
            }
            for field, value in values.items():
                setattr(tax_return, field, value)
            db.session.commit()
        return jsonify(serialize_amounts(tax_return))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except SQLAlchemyError:
        current_app.logger.exception("Could not save annual tax return amounts")
        return jsonify(error="Could not save annual amounts. Please try again."), 500
    finally:
        if request.method == "PUT":
            db.session.rollback()
