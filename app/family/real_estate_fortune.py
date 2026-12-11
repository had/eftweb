"""Annual IFI snapshots, independent of the live property inventory."""

from app import db


class RealEstateFortune(db.Model):
    __tablename__ = "real_estate_fortunes"
    id = db.Column(db.Integer, primary_key=True)
    tax_return_id = db.Column(
        db.Integer, db.ForeignKey("tax_returns.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    previous_deadline = db.Column(db.Date)
    current_deadline = db.Column(db.Date)
    donation_window_confirmed = db.Column(db.Boolean, nullable=False, default=False)
    deadline_context = db.Column(db.String(256), nullable=False, default="")
    debt_limit_exception_reason = db.Column(db.String(1000), nullable=False, default="")
    tax_return = db.relationship("TaxReturn", back_populates="real_estate_fortune")
    assets = db.relationship("IfiAsset", cascade="all, delete-orphan", order_by="IfiAsset.position")
    debts = db.relationship("IfiDebt", cascade="all, delete-orphan", order_by="IfiDebt.position")
    donations = db.relationship(
        "IfiDonation", cascade="all, delete-orphan", order_by="IfiDonation.position"
    )

    def to_dict(self):
        return {
            "reviewed": self.reviewed,
            "previous_deadline": (
                self.previous_deadline.isoformat() if self.previous_deadline else None
            ),
            "current_deadline": (
                self.current_deadline.isoformat() if self.current_deadline else None
            ),
            "donation_window_confirmed": self.donation_window_confirmed,
            "deadline_context": self.deadline_context,
            "debt_limit_exception_reason": self.debt_limit_exception_reason,
            "assets": [row.to_dict() for row in self.assets],
            "debts": [row.to_dict() for row in self.debts],
            "donations": [row.to_dict() for row in self.donations],
        }


class IfiAsset(db.Model):
    __tablename__ = "ifi_assets"
    __table_args__ = (
        db.CheckConstraint("value >= 0 AND value < 1000000000000", name="ck_ifi_asset_value"),
        db.CheckConstraint(
            "property_kind IS NULL OR property_kind IN ('built', 'unbuilt')",
            name="ck_ifi_property_kind",
        ),
        db.UniqueConstraint("declaration_id", "source_property_id", name="uq_ifi_source_property"),
        db.UniqueConstraint("declaration_id", "id", name="uq_ifi_asset_owner"),
        db.Index(
            "uq_ifi_principal_home",
            "declaration_id",
            unique=True,
            sqlite_where=db.text("is_principal_home = 1"),
            postgresql_where=db.text("is_principal_home = true"),
        ),
    )
    id = db.Column(db.String(64), primary_key=True)
    declaration_id = db.Column(
        db.Integer, db.ForeignKey("real_estate_fortunes.id", ondelete="CASCADE"), nullable=False
    )
    position = db.Column(db.Integer, nullable=False)
    source_property_id = db.Column(
        db.Integer, db.ForeignKey("real_estate_properties.id", ondelete="SET NULL")
    )
    source_property = db.relationship("RealEstateProperty", backref="ifi_snapshots")
    name = db.Column(db.String(256), nullable=False)
    value = db.Column(db.Numeric(14, 2), nullable=False)
    is_principal_home = db.Column(db.Boolean, nullable=False)
    property_kind = db.Column(db.String(16), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "source_property_id": self.source_property_id,
            "name": self.name,
            "value": format(self.value, ".2f"),
            "is_principal_home": self.is_principal_home,
            "property_kind": self.property_kind,
        }


class IfiDebt(db.Model):
    __tablename__ = "ifi_debts"
    __table_args__ = (
        db.ForeignKeyConstraint(
            ["declaration_id", "asset_id"],
            ["ifi_assets.declaration_id", "ifi_assets.id"],
            name="fk_ifi_debt_asset",
        ),
        db.CheckConstraint(
            "outstanding_amount >= 0 AND outstanding_amount < 1000000000000 AND eligible_amount >= 0 AND eligible_amount <= outstanding_amount",
            name="ck_ifi_debt_amount",
        ),
    )
    id = db.Column(db.String(64), primary_key=True)
    declaration_id = db.Column(
        db.Integer, db.ForeignKey("real_estate_fortunes.id", ondelete="CASCADE"), nullable=False
    )
    position = db.Column(db.Integer, nullable=False)
    asset_id = db.Column(db.String(64), nullable=False)
    asset = db.relationship(
        "IfiAsset", primaryjoin="IfiDebt.asset_id == IfiAsset.id", foreign_keys=[asset_id]
    )
    description = db.Column(db.String(256), nullable=False)
    category = db.Column(db.String(32), nullable=False)
    outstanding_amount = db.Column(db.Numeric(14, 2), nullable=False)
    eligible_amount = db.Column(db.Numeric(14, 2), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "description": self.description,
            "category": self.category,
            "outstanding_amount": format(self.outstanding_amount, ".2f"),
            "eligible_amount": format(self.eligible_amount, ".2f"),
        }


class IfiDonation(db.Model):
    __tablename__ = "ifi_donations"
    __table_args__ = (
        db.CheckConstraint("amount >= 0 AND amount < 1000000000000", name="ck_ifi_donation_amount"),
        db.CheckConstraint(
            "recipient_location IS NULL OR recipient_location IN ('france', 'europe')",
            name="ck_ifi_recipient_location",
        ),
    )
    id = db.Column(db.String(64), primary_key=True)
    declaration_id = db.Column(
        db.Integer, db.ForeignKey("real_estate_fortunes.id", ondelete="CASCADE"), nullable=False
    )
    position = db.Column(db.Integer, nullable=False)
    recipient = db.Column(db.String(256), nullable=False)
    recipient_location = db.Column(db.String(16), nullable=True)
    payment_date = db.Column(db.Date, nullable=False)
    receipt_reference = db.Column(db.String(256), nullable=False, default="")
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    income_donation_id = db.Column(
        db.Integer, db.ForeignKey("donation_statements.id", ondelete="SET NULL")
    )
    income_donation = db.relationship("DonationStatement", backref="ifi_allocations")

    def to_dict(self):
        return {
            "id": self.id,
            "recipient": self.recipient,
            "recipient_location": self.recipient_location,
            "payment_date": self.payment_date.isoformat(),
            "receipt_reference": self.receipt_reference,
            "amount": format(self.amount, ".2f"),
            "income_donation_id": self.income_donation_id,
        }
