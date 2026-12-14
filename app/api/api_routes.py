from datetime import date
from decimal import Decimal, InvalidOperation

from flask import abort, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from easyfrenchtax.donations import donation_rules
from easyfrenchtax.monetary import required_monetary_amount

from .. import db
from ..family.donation_types import DONATION_TYPE_CODES, donation_metadata
from ..family.ifu_fields import IFU_FIELD_GROUPS, IFU_FIELD_KEYS
from ..family.models import (
    DonationCarryforward,
    DonationStatement,
    Family,
    FamilyMember,
    IfuStatement,
    IncomeStatement,
    TaxReturn,
)
from ..service.tax_service import TaxEstimationError, estimate_tax
from ..settings import VALID_NUMBER_LOCALES, VALID_THEMES, read_settings, write_settings
from ..stocks.models import Stock
from . import api
from .stock_transactions import stock_write


@api.route("/api/settings", methods=["GET", "PUT"])
def settings():
    if request.method == "GET":
        return jsonify(read_settings())

    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or not data
        or set(data) - {"theme", "number_locale"}
    ):
        return jsonify({"error": "Invalid settings"}), 400

    for key, valid_values in (("theme", VALID_THEMES), ("number_locale", VALID_NUMBER_LOCALES)):
        if key in data and (not isinstance(data[key], str) or data[key] not in valid_values):
            return jsonify({"error": f"Invalid {key}"}), 400

    try:
        saved = {**read_settings(), **data}
        write_settings(saved)
    except OSError:
        current_app.logger.exception("Failed to save settings")
        return jsonify({"error": "Failed to save settings"}), 500
    return jsonify(saved)


@api.after_request
def after_request(response):
    # response.headers['Access-Control-Allow-Origin'] = '*'
    print("Response headers:")
    for k, v in response.headers.items():
        print(f"{k}: {v}")
    return response

@api.before_request
def log_request():
    print(f">>> Flask sees request to: {request.path} from {request.origin}")


def family_or_404(family_id):
    family = Family.query.get(family_id)
    if not family:
        abort(404)
    if family.is_archived:
        return None
    return family


TAX_RETURN_CONFIGURATION_FIELDS = (
    "has_income_statements",
    "has_donation_statements",
    "has_investment_statements",
    "has_stock_statements",
    "has_real_estate_fortune",
)

INCOME_STATEMENT_AMOUNT_FIELDS = (
    "known_employment_income",
    "income_tax_withheld",
    "supplementary_pension_contributions",
)


def tax_return_configuration(data, existing=None):
    if not isinstance(data, dict):
        raise ValueError("Tax return data must be an object")

    configuration = {}
    for field in TAX_RETURN_CONFIGURATION_FIELDS:
        value = data.get(field, getattr(existing, field) if existing else False)
        if not isinstance(value, bool):
            raise ValueError(f"{field} must be a boolean")
        configuration[field] = value
    return configuration


def active_tax_return_or_404(tax_return_id):
    tax_return = TaxReturn.query.get(tax_return_id)
    if not tax_return:
        abort(404)
    if tax_return.is_archived or tax_return.family.is_archived:
        return None
    return tax_return


def income_statement_from_payload(data, tax_return):
    if not isinstance(data, dict):
        raise ValueError("Income statement data must be an object")

    taxpayer_role = data.get("taxpayer_role")
    allowed_roles = {"taxpayer1"}
    if tax_return.family.taxpayer2:
        allowed_roles.add("taxpayer2")
    if taxpayer_role not in allowed_roles:
        raise ValueError("Select a taxpayer in this family")

    employer_name = data.get("employer_name")
    if not isinstance(employer_name, str) or not employer_name.strip():
        raise ValueError("Employer name is required")

    amounts = {}
    for field in INCOME_STATEMENT_AMOUNT_FIELDS:
        value = data.get(field)
        if value is None or value == "":
            amounts[field] = None
            continue
        if isinstance(value, bool):
            raise ValueError(f"{field} must be a non-negative monetary amount")
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError) as error:
            raise ValueError(f"{field} must be a non-negative monetary amount") from error
        if not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2:
            raise ValueError(f"{field} must be a non-negative monetary amount with at most two decimals")
        amounts[field] = amount

    if not any(amount is not None for amount in amounts.values()):
        raise ValueError("Enter at least one monetary amount")

    return IncomeStatement(
        taxpayer_role=taxpayer_role,
        employer_name=employer_name.strip(),
        **amounts,
    )


def donation_statement_from_payload(data, tax_return, existing_statement=None):
    if not isinstance(data, dict):
        raise ValueError("Donation statement data must be an object")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Donation name is required")
    donation_type = data.get("donation_type")
    if donation_type not in DONATION_TYPE_CODES:
        raise ValueError("Select a valid donation type")

    amount = required_monetary_amount(data.get("amount"), "Donation amount")
    if existing_statement is not None and amount and any(
        allocation.amount > 0 for allocation in existing_statement.ifi_allocations
    ):
        raise ValueError("This receipt is allocated to IFI; remove its IFI allocation before claiming it for income tax")
    period = data.get("payment_period")
    if period is None and existing_statement is not None and existing_statement.donation_type == donation_type:
        period = existing_statement.payment_period
    period = donation_rules(tax_return.year).resolve_period(donation_type, period)

    return DonationStatement(
        name=name.strip(),
        amount=amount,
        donation_type=donation_type,
        payment_period=period,
    )


def ifu_statement_from_payload(data):
    if not isinstance(data, dict):
        raise ValueError("IFU statement data must be an object")

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("IFU title is required")

    amounts = {}
    for field in IFU_FIELD_KEYS:
        value = data.get(field)
        if value is None or value == "":
            amounts[field] = None
            continue
        amounts[field] = required_monetary_amount(value, field)

    # An allocation describes another amount; it cannot constitute an IFU by itself.
    if not any(amount is not None for key, amount in amounts.items() if key.startswith("box_")):
        raise ValueError("Enter at least one IFU amount")
    return IfuStatement(title=title.strip(), **amounts)


def member_from_payload(payload, role, position):
    if not isinstance(payload, dict):
        raise ValueError("Each family member must be an object")

    first_name = payload.get("first_name")
    last_name = payload.get("last_name")
    date_of_birth = payload.get("date_of_birth")
    if not all(isinstance(value, str) and value.strip() for value in (first_name, last_name, date_of_birth)):
        raise ValueError("Each family member needs a first name, last name, and date of birth")

    try:
        birth_date = date.fromisoformat(date_of_birth)
    except ValueError as error:
        raise ValueError("Dates of birth must use the YYYY-MM-DD format") from error

    return FamilyMember(
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        date_of_birth=birth_date,
        role=role,
        position=position,
    )


def members_from_payload(data):
    if not isinstance(data, dict):
        raise ValueError("Family data must be an object")

    taxpayer1 = data.get("taxpayer1")
    if not taxpayer1:
        raise ValueError("Taxpayer 1 is required")

    members = [member_from_payload(taxpayer1, "taxpayer1", 1)]
    taxpayer2 = data.get("taxpayer2")
    if taxpayer2 is not None:
        members.append(member_from_payload(taxpayer2, "taxpayer2", 1))

    children = data.get("children", [])
    if not isinstance(children, list):
        raise ValueError("Children must be a list")
    if len(children) > 6:
        raise ValueError("A family can have at most six children")
    members.extend(member_from_payload(child, "child", index) for index, child in enumerate(children, start=1))
    return members


@api.route("/api/families")
def get_families():
    archived = request.args.get("archived", "false").lower() == "true"
    families = Family.query.filter_by(is_archived=archived).order_by(Family.id.desc()).all()
    return jsonify([family.to_dict() for family in families])


@api.route("/api/families", methods=["POST"])
def create_family():
    try:
        members = members_from_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    family = Family(members=members)
    db.session.add(family)
    db.session.commit()
    return jsonify(family.to_dict()), 201


@api.route("/api/families/<int:family_id>")
def get_family(family_id):
    family = family_or_404(family_id)
    if family is None:
        return jsonify({"error": "Family is archived"}), 410
    return jsonify(family.to_dict())


@api.route("/api/families/<int:family_id>", methods=["PUT"])
def update_family(family_id):
    family = family_or_404(family_id)
    if family is None:
        return jsonify({"error": "Family is archived"}), 410

    try:
        members = members_from_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    family.members.clear()
    db.session.flush()
    family.members = members
    db.session.commit()
    return jsonify(family.to_dict())


@api.route("/api/families/<int:family_id>", methods=["DELETE"])
def archive_family(family_id):
    family = Family.query.get(family_id)
    if not family:
        abort(404)
    if family.is_archived:
        return jsonify({"error": "Family is already archived"}), 410

    family.is_archived = True
    db.session.commit()
    return jsonify({"message": "Family archived successfully"})


def stock_fields_from_payload(data):
    if not isinstance(data, dict):
        raise ValueError("Stock data must be an object")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Stock name is required")
    name = name.strip()
    if len(name) > 256:
        raise ValueError("Stock name must be at most 256 characters")

    symbol = data.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("Ticker symbol is required")
    symbol = symbol.strip().upper()
    if len(symbol) > 16 or any(character.isspace() for character in symbol):
        raise ValueError("Ticker symbol must be at most 16 characters without spaces")
    return {"name": name, "symbol": symbol}


@api.route("/api/families/<int:family_id>/stocks", methods=["GET", "POST"])
def family_stocks(family_id):
    family = family_or_404(family_id)
    if family is None:
        return jsonify({"error": "Family is archived"}), 410

    if request.method == "GET":
        archived = request.args.get("archived", "false").lower() == "true"
        stocks = (
            Stock.query.filter_by(family_id=family.id, is_archived=archived)
            .order_by(Stock.name, Stock.id)
            .all()
        )
        return jsonify([stock.to_dict() for stock in stocks])

    try:
        fields = stock_fields_from_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    stock = Stock(family_id=family.id, **fields)
    db.session.add(stock)
    db.session.commit()
    return jsonify(stock.to_dict()), 201


@api.route("/api/stocks/<int:stock_id>", methods=["PUT", "DELETE"])
def manage_stock(stock_id):
    try:
        with stock_write(stock_id):
            stock = db.session.get(Stock, stock_id)
            if not stock:
                abort(404)
            if stock.family.is_archived:
                return jsonify({"error": "Family is archived"}), 410

            if request.method == "DELETE" and request.args.get("permanent") == "true":
                if not stock.is_archived:
                    return jsonify({"error": "Archive the stock before permanently deleting it"}), 409
                # Remove allocations before their lots: lot foreign keys use RESTRICT.
                stock.sales.clear()
                db.session.flush()
                db.session.delete(stock)
                db.session.commit()
                return "", 204

            if stock.is_archived:
                return jsonify({"error": "Stock is archived"}), 410
            if request.method == "DELETE":
                stock.is_archived = True
                db.session.commit()
                return jsonify({"message": "Stock archived successfully"})

            try:
                fields = stock_fields_from_payload(request.get_json(silent=True))
            except ValueError as error:
                return jsonify({"error": str(error)}), 400

            stock.name = fields["name"]
            stock.symbol = fields["symbol"]
            db.session.commit()
            return jsonify(stock.to_dict())
    except SQLAlchemyError:
        current_app.logger.exception("Could not update stock")
        return jsonify({"error": "Could not update the stock. Please try again."}), 500


@api.route("/api/stocks/<int:stock_id>/restore", methods=["POST"])
def restore_stock(stock_id):
    try:
        with stock_write(stock_id):
            stock = db.session.get(Stock, stock_id)
            if not stock:
                abort(404)
            if stock.family.is_archived:
                return jsonify({"error": "Family is archived"}), 410
            if not stock.is_archived:
                return jsonify({"error": "Stock is already active"}), 409
            stock.is_archived = False
            db.session.commit()
            return jsonify(stock.to_dict())
    except SQLAlchemyError:
        current_app.logger.exception("Could not restore stock")
        return jsonify({"error": "Could not restore the stock. Please try again."}), 500


@api.route("/api/families/<int:family_id>/tax-returns")
def get_tax_returns(family_id):
    family = family_or_404(family_id)
    if family is None:
        return jsonify({"error": "Family is archived"}), 410
    archived = request.args.get("archived", "false").lower() == "true"
    tax_returns = (
        TaxReturn.query.filter_by(family_id=family.id, is_archived=archived)
        .order_by(TaxReturn.year.desc())
        .all()
    )
    return jsonify([tax_return.to_dict() for tax_return in tax_returns])


@api.route("/api/families/<int:family_id>/tax-returns", methods=["POST"])
def create_tax_return(family_id):
    family = family_or_404(family_id)
    if family is None:
        return jsonify({"error": "Family is archived"}), 410

    data = request.get_json(silent=True)
    year = data.get("year") if isinstance(data, dict) else None
    if isinstance(year, bool) or not isinstance(year, int):
        return jsonify({"error": "Tax return year must be an integer"}), 400
    if TaxReturn.query.filter_by(family_id=family.id, year=year).first():
        return jsonify({"error": "A tax return already exists for this year"}), 409

    try:
        configuration = tax_return_configuration(data)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    tax_return = TaxReturn(family_id=family.id, year=year, **configuration)
    db.session.add(tax_return)
    db.session.commit()
    return jsonify(tax_return.to_dict()), 201


@api.route("/api/tax-returns/<int:tax_return_id>", methods=["PUT"])
def update_tax_return(tax_return_id):
    tax_return = TaxReturn.query.get(tax_return_id)
    if not tax_return:
        abort(404)
    if tax_return.is_archived or tax_return.family.is_archived:
        return jsonify({"error": "Tax return is archived"}), 410

    try:
        configuration = tax_return_configuration(request.get_json(silent=True), existing=tax_return)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    for field, value in configuration.items():
        setattr(tax_return, field, value)
    db.session.commit()
    return jsonify(tax_return.to_dict())


@api.route("/api/tax-returns/<int:tax_return_id>", methods=["DELETE"])
def archive_tax_return(tax_return_id):
    tax_return = TaxReturn.query.get(tax_return_id)
    if not tax_return:
        abort(404)
    if tax_return.is_archived:
        return jsonify({"error": "Tax return is already archived"}), 410
    if tax_return.family.is_archived:
        return jsonify({"error": "Family is archived"}), 410

    tax_return.is_archived = True
    db.session.commit()
    return jsonify({"message": "Tax return archived successfully"})


@api.route("/api/tax-returns/<int:tax_return_id>/estimation")
def get_tax_return_estimation(tax_return_id):
    try:
        return jsonify(estimate_tax(tax_return_id))
    except TaxEstimationError as error:
        return jsonify({"error": str(error)}), error.status_code


@api.route("/api/tax-returns/<int:tax_return_id>/income-statements")
def get_income_statements(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    return jsonify([statement.to_dict() for statement in tax_return.income_statements])


@api.route("/api/tax-returns/<int:tax_return_id>/income-statements", methods=["POST"])
def create_income_statement(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not tax_return.has_income_statements:
        return jsonify({"error": "Income statements are not enabled for this tax return"}), 409

    try:
        statement = income_statement_from_payload(request.get_json(silent=True), tax_return)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    tax_return.income_statements.append(statement)
    db.session.commit()
    return jsonify(statement.to_dict()), 201


def active_income_statement_or_404(income_statement_id):
    statement = IncomeStatement.query.get(income_statement_id)
    if not statement:
        abort(404)
    if statement.tax_return.is_archived or statement.tax_return.family.is_archived:
        return None
    return statement


@api.route("/api/income-statements/<int:income_statement_id>", methods=["PUT"])
def update_income_statement(income_statement_id):
    statement = active_income_statement_or_404(income_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not statement.tax_return.has_income_statements:
        return jsonify({"error": "Income statements are not enabled for this tax return"}), 409

    try:
        updated_statement = income_statement_from_payload(
            request.get_json(silent=True), statement.tax_return
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    statement.taxpayer_role = updated_statement.taxpayer_role
    statement.employer_name = updated_statement.employer_name
    for field in INCOME_STATEMENT_AMOUNT_FIELDS:
        setattr(statement, field, getattr(updated_statement, field))
    db.session.commit()
    return jsonify(statement.to_dict())


@api.route("/api/income-statements/<int:income_statement_id>", methods=["DELETE"])
def delete_income_statement(income_statement_id):
    statement = active_income_statement_or_404(income_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    db.session.delete(statement)
    db.session.commit()
    return jsonify({"message": "Income statement deleted successfully"})


@api.route("/api/donation-types")
def get_donation_types():
    filing_year = request.args.get("filing_year", type=int)
    if filing_year is None:
        return jsonify({"error": "Provide a filing_year"}), 400
    try:
        return jsonify(donation_metadata(filing_year))
    except ValueError as error:
        return jsonify({"error": str(error)}), 422


@api.route("/api/tax-returns/<int:tax_return_id>/donation-statements")
def get_donation_statements(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    return jsonify([statement.to_dict() for statement in tax_return.donation_statements])


@api.route("/api/tax-returns/<int:tax_return_id>/donation-statements", methods=["POST"])
def create_donation_statement(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not tax_return.has_donation_statements:
        return jsonify({"error": "Donation statements are not enabled for this tax return"}), 409

    try:
        statement = donation_statement_from_payload(request.get_json(silent=True), tax_return)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    tax_return.donation_statements.append(statement)
    db.session.commit()
    return jsonify(statement.to_dict()), 201


def active_donation_statement_or_404(donation_statement_id):
    statement = DonationStatement.query.get(donation_statement_id)
    if not statement:
        abort(404)
    if statement.tax_return.is_archived or statement.tax_return.family.is_archived:
        return None
    return statement


@api.route("/api/donation-statements/<int:donation_statement_id>", methods=["PUT"])
def update_donation_statement(donation_statement_id):
    statement = active_donation_statement_or_404(donation_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not statement.tax_return.has_donation_statements:
        return jsonify({"error": "Donation statements are not enabled for this tax return"}), 409

    try:
        updated_statement = donation_statement_from_payload(
            request.get_json(silent=True),
            statement.tax_return,
            existing_statement=statement,
        )
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    statement.name = updated_statement.name
    statement.amount = updated_statement.amount
    statement.donation_type = updated_statement.donation_type
    statement.payment_period = updated_statement.payment_period
    db.session.commit()
    return jsonify(statement.to_dict())


@api.route("/api/donation-statements/<int:donation_statement_id>", methods=["DELETE"])
def delete_donation_statement(donation_statement_id):
    statement = active_donation_statement_or_404(donation_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    db.session.delete(statement)
    db.session.commit()
    return jsonify({"message": "Donation statement deleted successfully"})


@api.route("/api/tax-returns/<int:tax_return_id>/donation-carryforwards", methods=["GET", "PUT"])
def donation_carryforwards(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if request.method == "GET":
        return jsonify([balance.to_dict() for balance in tax_return.donation_carryforwards])
    if not tax_return.has_donation_statements:
        return jsonify({"error": "Donation statements are not enabled for this tax return"}), 409
    data = request.get_json(silent=True)
    try:
        donation_rules(tax_return.year)
        if not isinstance(data, list) or len(data) > 5:
            raise ValueError("Provide up to five carryforward balances")
        validated = {}
        income_year = tax_return.year - 1
        for row in data:
            if not isinstance(row, dict) or set(row) != {"origin_income_year", "amount"}:
                raise ValueError("Provide an origin_income_year and amount for each balance")
            year = row["origin_income_year"]
            if type(year) is not int or not income_year - 5 <= year < income_year:
                raise ValueError("Origins must be one of the preceding five payment years")
            if year in validated:
                raise ValueError("Duplicate carryforward origin year")
            validated[year] = required_monetary_amount(row["amount"], "Carryforward amount")
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    existing = {balance.origin_income_year: balance for balance in tax_return.donation_carryforwards}
    balances = []
    for year, amount in sorted(validated.items()):
        balance = existing.get(year) or DonationCarryforward(origin_income_year=year)
        balance.amount = amount
        balances.append(balance)
    tax_return.donation_carryforwards[:] = balances
    db.session.commit()
    return jsonify([balance.to_dict() for balance in tax_return.donation_carryforwards])


@api.route("/api/ifu-fields")
def get_ifu_fields():
    return jsonify(IFU_FIELD_GROUPS)


@api.route("/api/tax-returns/<int:tax_return_id>/ifu-statements")
def get_ifu_statements(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    return jsonify([statement.to_dict() for statement in tax_return.ifu_statements])


@api.route("/api/tax-returns/<int:tax_return_id>/ifu-statements", methods=["POST"])
def create_ifu_statement(tax_return_id):
    tax_return = active_tax_return_or_404(tax_return_id)
    if tax_return is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not tax_return.has_investment_statements:
        return jsonify({"error": "Investment statements are not enabled for this tax return"}), 409

    try:
        statement = ifu_statement_from_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    tax_return.ifu_statements.append(statement)
    db.session.commit()
    return jsonify(statement.to_dict()), 201


def active_ifu_statement_or_404(ifu_statement_id):
    statement = IfuStatement.query.get(ifu_statement_id)
    if not statement:
        abort(404)
    if statement.tax_return.is_archived or statement.tax_return.family.is_archived:
        return None
    return statement


@api.route("/api/ifu-statements/<int:ifu_statement_id>", methods=["PUT"])
def update_ifu_statement(ifu_statement_id):
    statement = active_ifu_statement_or_404(ifu_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    if not statement.tax_return.has_investment_statements:
        return jsonify({"error": "Investment statements are not enabled for this tax return"}), 409

    try:
        updated_statement = ifu_statement_from_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    statement.title = updated_statement.title
    for field in IFU_FIELD_KEYS:
        setattr(statement, field, getattr(updated_statement, field))
    db.session.commit()
    return jsonify(statement.to_dict())


@api.route("/api/ifu-statements/<int:ifu_statement_id>", methods=["DELETE"])
def delete_ifu_statement(ifu_statement_id):
    statement = active_ifu_statement_or_404(ifu_statement_id)
    if statement is None:
        return jsonify({"error": "Tax return is archived"}), 410
    db.session.delete(statement)
    db.session.commit()
    return jsonify({"message": "IFU statement deleted successfully"})
