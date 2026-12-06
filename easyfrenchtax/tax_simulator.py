from collections import defaultdict, namedtuple
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any

from .capital_gains import calculate_capital_gains
from .donations import DONATION_BOXES, calculate_donations
from .income_tax import calculate_income_tax, cap_family_quotient
from .investment_income import LIFE_SHARE, calculate_investments
from .monetary import required_monetary_amount
from .rental_income import calculate_furnished_rental_income, calculate_rental_income
from .tax_credits import calculate_daycare_credit, calculate_home_services_credit


class TaxInfoFlag(Enum):
    FEE_REBATE_INCOME_1 = "[1] Hit ceiling for fees rebate on income"
    FEE_REBATE_INCOME_2 = "[2] Hit ceiling for fees rebate on income"
    MARGINAL_TAX_RATE = "Marginal tax rate"
    FAMILY_QUOTIENT_CAPPING = "Capped family quotient benefices"
    CHILD_DAYCARE_CREDIT_CAPPING = "Capped child daycare tax credit"
    HOME_SERVICES_CREDIT_CAPPING = "Capped home services tax credit"
    GLOBAL_FISCAL_ADVANTAGES = "Global fiscal advantages"
    CHARITY_75P = "Charity donation resulting in 75% reduction"
    CHARITY_66P = "Charity donation resulting in 66% reduction"
    RENTAL_DEFICIT_CARRYOVER = "Rental income deficit to carry-over next years"


class TaxField(Enum):
    # Input fields
    MARRIED = "married"
    NB_CHILDREN = "nb_children"
    CHILD_1_BIRTHYEAR = "child_1_birthyear"
    CHILD_2_BIRTHYEAR = "child_2_birthyear"
    CHILD_3_BIRTHYEAR = "child_3_birthyear"
    CHILD_4_BIRTHYEAR = "child_4_birthyear"
    CHILD_5_BIRTHYEAR = "child_5_birthyear"
    CHILD_6_BIRTHYEAR = "child_6_birthyear"
    SALARY_1_1AJ = "salary_1_1AJ"
    SALARY_2_1BJ = "salary_2_1BJ"
    EXERCISE_GAIN_1_1TT = "exercise_gain_1_1TT"
    EXERCISE_GAIN_2_1UT = "exercise_gain_2_1UT"
    TAXABLE_ACQUISITION_GAIN_1TZ = "taxable_acquisition_gain_1TZ"
    ACQUISITION_GAIN_REBATES_1UZ = "acquisition_gain_rebates_1UZ"
    ACQUISITION_GAIN_50P_REBATES_1WZ = "acquisition_gain_50p_rebates_1WZ"
    FIXED_INCOME_INTERESTS_ALREADY_TAXED_2BH = "fixed_income_interests_already_taxed_2BH"
    FIXED_INCOME_INTERESTS_2TR = "fixed_income_interests_2TR"
    INTEREST_TAX_ALREADY_PAID_2CK = "interest_tax_already_paid_2CK"
    DIVIDENDS_2DC = "dividends_2DC"
    LIFE_INSURANCE_2CH = "life_insurance_2CH"
    LIFE_INSURANCE_2DH = "life_insurance_2DH"
    LIFE_INSURANCE_2YY = "life_insurance_2YY"
    LIFE_INSURANCE_2ZZ = "life_insurance_2ZZ"
    INCOME_ALREADY_SOCIALLY_TAXED_2DF = "income_already_socially_taxed_2DF"
    LIFE_INSURANCE_2BH_SHARE = "life_insurance_2bh_share"
    CAPITAL_GAIN_3VG = "capital_gain_3VG"
    CAPITAL_LOSS_3VH = "capital_loss_3VH"
    PROPERTY_GAIN_3VZ = "property_gain_3VZ"
    REAL_RENTAL_PROFIT_4BA = "real_rental_profit_4BA"
    REAL_RENTAL_INCOME_DEFICIT_4BB = "real_rental_income_deficit_4BB"
    RENTAL_INCOME_GLOBAL_DEFICIT_4BC = "rental_income_global_deficit_4BC"
    PREVIOUS_RENTAL_INCOME_DEFICIT_4BD = "previous_rental_income_deficit_4BD"
    SIMPLIFIED_RENTAL_INCOME_4BE = "simplified_rental_income_4BE"
    WOODCUT_INCOME_1_5HD = "woodcut_income_1_5HD"
    WOODCUT_INCOME_2_5ID = "woodcut_income_2_5ID"
    WOODCUT_INCOME_3_5JD = "woodcut_income_3_5JD"
    LMNP_MICRO_INCOME_1_5ND = "lmnp_micro_income_1_5nd"
    LMNP_MICRO_INCOME_2_5OD = "lmnp_micro_income_2_5od"
    LMNP_MICRO_INCOME_3_5PD = "lmnp_micro_income_3_5pd"
    PER_TRANSFERS_1_6NS = "per_transfers_1_6NS"
    PER_TRANSFERS_2_6NT = "per_transfers_2_6NT"
    # TODO add PERO contributions (work mandatory retirement plan) 6QS/6QT/6QU
    SME_CAPITAL_SUBSCRIPTION_7CF = "sme_capital_subscription_7CF"
    SME_CAPITAL_SUBSCRIPTION_7CH = "sme_capital_subscription_7CH"
    HOME_SERVICES_7DB = "home_services_7DB"
    CHILDREN_DAYCARE_FEES_7GA = "children_daycare_fees_7GA"
    CHILDREN_DAYCARE_FEES_7GB = "children_daycare_fees_7GB"
    CHILDREN_DAYCARE_FEES_7GC = "children_daycare_fees_7GC"
    CHILDREN_DAYCARE_FEES_7GD = "children_daycare_fees_7GD"
    CHILDREN_DAYCARE_FEES_7GE = "children_daycare_fees_7GE"
    CHILDREN_DAYCARE_FEES_7GF = "children_daycare_fees_7GF"
    CHILDREN_DAYCARE_FEES_7GG = "children_daycare_fees_7GG"
    CHARITY_DONATION_7UD = "charity_donation_7UD"
    CHARITY_DONATION_7UF = "charity_donation_7UF"
    CHARITY_DONATION_7VA = "charity_donation_7VA"
    CHARITY_DONATION_7VC = "charity_donation_7VC"
    CHARITY_DONATION_7UH = "charity_donation_7UH"
    CHARITY_DONATION_7UJ = "charity_donation_7UJ"
    CHARITY_DONATION_7UQ = "charity_donation_7UQ"
    CHARITY_DONATION_7VM = "charity_donation_7VM"
    # Intermediate results
    NB_CHILDREN_LT_6YO = "nb_children_lt_6yo"
    RENTAL_INCOME_RESULT = "rental_income_result"
    TAXABLE_LMNP_INCOME = "taxable_lmnp_income"
    AGRICULTURAL_INCOME = "agricultural_income"
    DEDUCTION_10P_1 = "deduction_10p_1"
    DEDUCTION_10P_2 = "deduction_10p_2"
    TAXABLE_INVESTMENT_INCOME = "taxable_investment_income"
    INVESTMENT_INCOME_TAX = "investment_income_tax"
    SIMPLE_TAX_RIGHT = "simple_tax_right"
    TAX_BEFORE_REDUCTIONS = "tax_before_reductions"
    CHARITY_REDUCTION = "charity_reduction"
    CHARITY_REDUCTION_APPLIED = "charity_reduction_applied"
    SME_SUBSCRIPTION_REDUCTION = "sme_subscription_reduction"
    CHILDREN_DAYCARE_TAXCREDIT = "children_daycare_taxcredit"
    HOME_SERVICES_TAXCREDIT = "home_services_taxcredit"
    CAPITAL_GAIN_TAX = "capital_gain_tax"
    # Output fields
    YEAR = "year"
    HOUSEHOLD_SHARES = "household_shares"
    RENTAL_DEFICIT_CARRYOVER = "rental_deficit_carryover"
    TOTAL_NET_INCOME = "total_net_income"
    TAXABLE_INCOME = "taxable_income"
    REFERENCE_FISCAL_INCOME = "reference_fiscal_income"
    NET_TAXES = "net_taxes"
    NET_SOCIAL_TAXES = "net_social_taxes"


# Lots of parameters evolve year after year (inflation, political decisions, etc.)
# This dictionary gathers all variable parameters.
TaxParameters = namedtuple("TaxParameters", [
    # Source: https://www.service-public.fr/particuliers/vosdroits/F2705
    "family_quotient_benefices_capping",
    # https://www.service-public.fr/particuliers/vosdroits/F1419
    "slices_thresholds", "slices_rates",
    # https://www.impots.gouv.fr/particulier/questions/comment-puis-je-beneficier-de-la-deduction-forfaitaire-de-10
    "fees_10p_deduction_ceiling", "fees_10p_deduction_floor"
])
year_tax_parameters: dict[int, TaxParameters] = {
    2021: TaxParameters(
        family_quotient_benefices_capping=1570,
        slices_thresholds=[10084, 25710, 73516, 158122],
        slices_rates=[0.11, 0.30, 0.41, 0.45],
        fees_10p_deduction_ceiling=12652,
        fees_10p_deduction_floor=442

    ),
    2022: TaxParameters(
        family_quotient_benefices_capping=1592,
        slices_thresholds=[10225, 26070, 74545, 160336],
        slices_rates=[0.11, 0.30, 0.41, 0.45],
        fees_10p_deduction_ceiling=12829,
        fees_10p_deduction_floor=448
    ),
    2023: TaxParameters(
        family_quotient_benefices_capping=1678,
        slices_thresholds=[10777, 27478, 78570, 168994],
        slices_rates=[0.11, 0.30, 0.41, 0.45],
        fees_10p_deduction_ceiling=13522,
        fees_10p_deduction_floor=472
    ),
    2024: TaxParameters(
        family_quotient_benefices_capping=1759,
        slices_thresholds=[11294, 28797, 82341, 177106],
        slices_rates=[0.11, 0.30, 0.41, 0.45],
        fees_10p_deduction_ceiling=14171,
        fees_10p_deduction_floor=495
    ),
    2025: TaxParameters(
        family_quotient_benefices_capping=1791,
        slices_thresholds=[11497, 29315, 83823, 180294], # https://www.service-public.fr/particuliers/vosdroits/F1419
        slices_rates=[0.11, 0.30, 0.41, 0.45],
        fees_10p_deduction_ceiling=14426, # https://www.service-public.fr/particuliers/vosdroits/F1989
        fees_10p_deduction_floor=504
    ),
}


def tax_round(v: float, places: int = 0) -> float:
    # python rounds half to even (bankers rounding), we need to tax_round half up
    q = Decimal(10) ** (-places)
    return float(Decimal(v).quantize(q, rounding=ROUND_HALF_UP))


class TaxSimulator:
    parameters: TaxParameters
    flags: dict[TaxInfoFlag, str]
    debug: bool
    state: dict[TaxField, Any]

    def __init__(self, statement_year: int, tax_input: dict[TaxField, Any], debug: bool = False,
                 *, donation_carryforwards=None, investment_statements=None,
                 capital_loss_carryforwards=None):
        if statement_year in year_tax_parameters:
            self.parameters = year_tax_parameters[statement_year]
        else:
            # TODO FIXME
            self.parameters = year_tax_parameters[2022]
        self.flags = {}
        self.debug = debug
        self.state = defaultdict(int, tax_input)
        self.state[TaxField.YEAR] = statement_year
        self.donation_carryforwards = donation_carryforwards
        self.process_family_information()
        self.compute_investment_income(investment_statements)
        self.compute_capital_gains(capital_loss_carryforwards)
        self.compute_rental_income()
        self.compute_furnished_rentals()
        self.compute_net_income()
        self.compute_taxable_income()
        self.compute_flat_rate_taxes()
        self.compute_reference_fiscal_income()
        self.compute_tax_before_reductions()
        self.compute_tax_reductions()
        self.compute_tax_credits()
        self.compute_capital_taxes()
        self.compute_net_taxes()
        self.compute_social_taxes()

    def process_family_information(self):
        # See https://www.service-public.fr/particuliers/vosdroits/F2705 and
        # https://www.service-public.fr/particuliers/vosdroits/F2702
        # /!\ extra half-shares and shared custody are not taken into account
        base_shares = 2 if self.state[TaxField.MARRIED] else 1
        nb_children_1 = min(self.state[TaxField.NB_CHILDREN], 2)
        nb_children_2 = max(0, self.state[TaxField.NB_CHILDREN] - nb_children_1)
        self.state[TaxField.HOUSEHOLD_SHARES] = base_shares + nb_children_1 * 0.5 + nb_children_2
        # counting children aged less than 6 years old, if not provided
        if TaxField.NB_CHILDREN_LT_6YO not in self.state:
            nb_children_lt_6yo = 0
            for child_birthyear_key in [TaxField.CHILD_1_BIRTHYEAR,
                                        TaxField.CHILD_2_BIRTHYEAR,
                                        TaxField.CHILD_3_BIRTHYEAR,
                                        TaxField.CHILD_4_BIRTHYEAR,
                                        TaxField.CHILD_5_BIRTHYEAR,
                                        TaxField.CHILD_6_BIRTHYEAR]:
                if child_birthyear_key in self.state:
                    # counting from year-1, (i.e. if declaring in 2022, checking age on Jan 1st 2021)
                    if self.state[TaxField.YEAR] - 1 - self.state[child_birthyear_key] <= 6:
                        nb_children_lt_6yo += 1
            self.state[TaxField.NB_CHILDREN_LT_6YO] = nb_children_lt_6yo

    def compute_rental_income(self):
        result = calculate_rental_income(
            self.state[TaxField.SIMPLIFIED_RENTAL_INCOME_4BE],
            self.state[TaxField.REAL_RENTAL_PROFIT_4BA],
            self.state[TaxField.REAL_RENTAL_INCOME_DEFICIT_4BB],
            self.state[TaxField.RENTAL_INCOME_GLOBAL_DEFICIT_4BC],
            self.state[TaxField.PREVIOUS_RENTAL_INCOME_DEFICIT_4BD],
        )
        self.state[TaxField.RENTAL_INCOME_RESULT] = result.taxable_income
        if result.deficit_carryover:
            self.state[TaxField.RENTAL_DEFICIT_CARRYOVER] = result.deficit_carryover
            self.flags[TaxInfoFlag.RENTAL_DEFICIT_CARRYOVER] = f"{result.deficit_carryover}€"

    def compute_furnished_rentals(self):
        incomes = self.state[TaxField.LMNP_MICRO_INCOME_1_5ND] \
                  + self.state[TaxField.LMNP_MICRO_INCOME_2_5OD] \
                  + self.state[TaxField.LMNP_MICRO_INCOME_3_5PD]
        self.state[TaxField.TAXABLE_LMNP_INCOME] = calculate_furnished_rental_income(incomes)

    def compute_agricultural_income(self):
        # IMPORTANT: these 3 fields about woodcut income (5HD/5ID/5JD) are very poory explained. The decision to gather
        # them into an "agricultural income" that is taxed progressively like an income tax comes from checking the
        # official french tax simulator. THIS MIGHT BE COMPLETELY WRONG.
        incomes = self.state[TaxField.WOODCUT_INCOME_1_5HD] \
                  + self.state[TaxField.WOODCUT_INCOME_2_5ID] \
                  + self.state[TaxField.WOODCUT_INCOME_3_5JD]
        self.state[TaxField.AGRICULTURAL_INCOME] = incomes

    def compute_net_income(self):
        incomes_1 = self.state[TaxField.SALARY_1_1AJ] + self.state[TaxField.EXERCISE_GAIN_1_1TT]
        incomes_2 = self.state[TaxField.SALARY_2_1BJ] + self.state[TaxField.EXERCISE_GAIN_2_1UT]
        # capped at 12652e (in 2021), see:
        # https://www.impots.gouv.fr/portail/particulier/questions/comment-puis-je-beneficier-de-la-deduction-forfaitaire-de-10
        fees_10p_floor = self.parameters.fees_10p_deduction_floor
        fees_10p_ceiling = self.parameters.fees_10p_deduction_ceiling
        incomes_1_10p = tax_round(incomes_1 * 0.1)
        fee_deduction_1 = min(incomes_1, max(min(incomes_1_10p, fees_10p_ceiling), fees_10p_floor))
        self.state[TaxField.DEDUCTION_10P_1] = fee_deduction_1
        if incomes_1_10p > fees_10p_ceiling:
            tax_increment = round(incomes_1_10p - fees_10p_ceiling)
            self.flags[TaxInfoFlag.FEE_REBATE_INCOME_1] = f"taxable income += {tax_increment}€"
        net_income = incomes_1 - fee_deduction_1
        if self.state[TaxField.MARRIED]:
            incomes_2_10p = tax_round(incomes_2 * 0.1)
            fee_deduction_2 = min(incomes_2, max(min(incomes_2_10p, fees_10p_ceiling), fees_10p_floor))
            self.state[TaxField.DEDUCTION_10P_2] = fee_deduction_2
            if incomes_2_10p > fees_10p_ceiling:
                tax_increment = round(incomes_2_10p - fees_10p_ceiling)
                self.flags[TaxInfoFlag.FEE_REBATE_INCOME_2] = f"taxable income += {tax_increment}€"
            net_income += incomes_2 - fee_deduction_2
        self.state[TaxField.TOTAL_NET_INCOME] = net_income + self.state[TaxField.RENTAL_INCOME_RESULT] \
            + self.state[TaxField.TAXABLE_LMNP_INCOME] + self.state[TaxField.AGRICULTURAL_INCOME] \
            + self.investments["progressive_income"]

    def compute_taxable_income(self):
        # TODO take capping into account
        total_per = self.state[TaxField.PER_TRANSFERS_1_6NS] + self.state[TaxField.PER_TRANSFERS_2_6NT]
        self.state[TaxField.TAXABLE_INCOME] = self.state[TaxField.TOTAL_NET_INCOME] - total_per
        self.state[TaxField.TAXABLE_INCOME] += self.state[TaxField.TAXABLE_ACQUISITION_GAIN_1TZ]  # Taxable part of RSUs

    def maybe_print(self, *args):
        if self.debug:
            print(*args)

    def compute_investment_income(self, statements=None):
        fields = {
            "2TR": TaxField.FIXED_INCOME_INTERESTS_2TR,
            "2BH": TaxField.FIXED_INCOME_INTERESTS_ALREADY_TAXED_2BH,
            "2CK": TaxField.INTEREST_TAX_ALREADY_PAID_2CK,
            "2DC": TaxField.DIVIDENDS_2DC, "2CH": TaxField.LIFE_INSURANCE_2CH,
            "2DH": TaxField.LIFE_INSURANCE_2DH, "2YY": TaxField.LIFE_INSURANCE_2YY,
            "2ZZ": TaxField.LIFE_INSURANCE_2ZZ, "2DF": TaxField.INCOME_ALREADY_SOCIALLY_TAXED_2DF,
        }
        if statements is None:
            statements = [{box: self.state.get(field) for box, field in fields.items()}]
            statements[0][LIFE_SHARE] = self.state.get(TaxField.LIFE_INSURANCE_2BH_SHARE)
        self.investments = calculate_investments(
            self.state[TaxField.YEAR], statements, married=self.state[TaxField.MARRIED],
        )
        for box, field in fields.items():
            value = self.investments["totals"][box]
            if value or field in self.state:
                self.state[field] = value

    def compute_flat_rate_taxes(self):
        # Retain the historical default-valued inputs in the public state.
        self.state[TaxField.FIXED_INCOME_INTERESTS_2TR]
        self.state[TaxField.FIXED_INCOME_INTERESTS_ALREADY_TAXED_2BH]
        self.state[TaxField.TAXABLE_INVESTMENT_INCOME] = self.investments["pfu_income"]
        self.state[TaxField.INVESTMENT_INCOME_TAX] = tax_round(self.state[TaxField.TAXABLE_INVESTMENT_INCOME] * 0.128)

    def compute_reference_fiscal_income(self):
        # Already taxed at disposal: report once in RFR, outside every tax base.
        property_gain = float(required_monetary_amount(
            self.state.get(TaxField.PROPERTY_GAIN_3VZ, 0), "3VZ",
            decimal_places=None, max_amount=None,
        ))
        self.state[TaxField.REFERENCE_FISCAL_INCOME] = max(self.state[TaxField.TOTAL_NET_INCOME] \
                                                           + self.state[TaxField.TAXABLE_INVESTMENT_INCOME] \
                                                           + self.investments["totals"]["2DH"] \
                                                           + self.capital_gains["taxable_gain"],
                                                           0) + property_gain

    def _compute_income_tax(self, household_shares):
        result = calculate_income_tax(
            self.state[TaxField.TAXABLE_INCOME],
            household_shares,
            self.parameters.slices_thresholds,
            self.parameters.slices_rates,
            trace=self.maybe_print,
        )
        return result.tax, result.marginal_tax_rate

    # computes the actual progressive tax
    def compute_tax_before_reductions(self):
        capping_parameter = self.parameters.family_quotient_benefices_capping
        household_shares = self.state[TaxField.HOUSEHOLD_SHARES]
        tax_with_family_quotient, marginal_tax_rate = self._compute_income_tax(household_shares)
        self.flags[TaxInfoFlag.MARGINAL_TAX_RATE] = f"{round(marginal_tax_rate * 100)}%"
        household_shares_without_family_quotient = 2 if self.state[TaxField.MARRIED] else 1
        tax_without_family_quotient, _ = self._compute_income_tax(household_shares_without_family_quotient)
        result = cap_family_quotient(
            tax_with_family_quotient,
            tax_without_family_quotient,
            household_shares,
            household_shares_without_family_quotient,
            capping_parameter,
            trace=self.maybe_print,
        )
        if result.additional_tax is not None:
            self.flags[TaxInfoFlag.FAMILY_QUOTIENT_CAPPING] = f"tax += {tax_round(result.additional_tax, 2)}€"
        self.state[TaxField.SIMPLE_TAX_RIGHT] = tax_round(result.tax)  # "Droits simples" in French
        self.state[TaxField.TAX_BEFORE_REDUCTIONS] = self.state[TaxField.SIMPLE_TAX_RIGHT] + self.state[
            TaxField.INVESTMENT_INCOME_TAX]

    # Computes all tax reductions. Currently supported:
    # * donations (7UD)
    # * PME capital subscription (7CF, 7CH)
    def compute_tax_reductions(self):
        self.donations = calculate_donations(
            self.state[TaxField.YEAR],
            {box: self.state[TaxField(f"charity_donation_{box}")] for box in DONATION_BOXES},
            self.state[TaxField.TAXABLE_INCOME],
            self.state[TaxField.SIMPLE_TAX_RIGHT],
            self.donation_carryforwards,
        )
        self.state[TaxField.CHARITY_REDUCTION] = self.donations["summary"]["potential_reduction"]
        self.state[TaxField.CHARITY_REDUCTION_APPLIED] = self.donations["summary"]["applied_reduction"]
        eligible_75 = sum(b["eligible"] for b in self.donations["buckets"] if b["rate"] == 0.75)
        eligible_66 = self.donations["buckets"][-1]["eligible"]
        self.flags[TaxInfoFlag.CHARITY_75P] = f"{eligible_75}€"
        self.flags[TaxInfoFlag.CHARITY_66P] = f"{eligible_66}€"

        # Subscription to PME capital: in 2020 there are 2 segments: before and after Aug.10th (with different reduction
        # rates). See:
        # https://www.impots.gouv.fr/portail/particulier/questions/si-jinvestis-dans-une-entreprise-ai-je-droit-une-reduction-dimpot
        subscription_capping = 100000 if self.state[TaxField.MARRIED] else 50000
        pme_capital_subscription_before = min(self.state[TaxField.SME_CAPITAL_SUBSCRIPTION_7CF], subscription_capping)
        pme_capital_subscription_after = min(self.state[TaxField.SME_CAPITAL_SUBSCRIPTION_7CH],
                                             subscription_capping - pme_capital_subscription_before)
        self.state[TaxField.SME_SUBSCRIPTION_REDUCTION] = pme_capital_subscription_before * 0.18 \
            + pme_capital_subscription_after * 0.25

    def compute_tax_credits(self):
        nb_children_lt_6yo = self.state[TaxField.NB_CHILDREN_LT_6YO]
        # Only declared fields count as children; do not create missing defaultdict keys.
        fees = [
            self.state[key]
            for key in (
                TaxField.CHILDREN_DAYCARE_FEES_7GA,
                TaxField.CHILDREN_DAYCARE_FEES_7GB,
                TaxField.CHILDREN_DAYCARE_FEES_7GC,
                TaxField.CHILDREN_DAYCARE_FEES_7GD,
                TaxField.CHILDREN_DAYCARE_FEES_7GE,
                TaxField.CHILDREN_DAYCARE_FEES_7GF,
                TaxField.CHILDREN_DAYCARE_FEES_7GG,
            )
            if key in self.state
        ]
        daycare = calculate_daycare_credit(fees, nb_children_lt_6yo)
        self.flags[TaxInfoFlag.CHILD_DAYCARE_CREDIT_CAPPING] = (
            f"capped to {daycare.capped_fees}€ "
            f"(originally {daycare.capped_fees + daycare.excess_fees}€)"
        )
        self.state[TaxField.CHILDREN_DAYCARE_TAXCREDIT] = daycare.credit

        nb_children = self.state[TaxField.NB_CHILDREN]
        home_services = self.state[TaxField.HOME_SERVICES_7DB]
        home = calculate_home_services_credit(home_services, nb_children)
        if home.capped:
            self.flags[TaxInfoFlag.HOME_SERVICES_CREDIT_CAPPING] = (
                f"capped to {home.limit}€ (originally {home_services}€)"
            )
        self.state[TaxField.HOME_SERVICES_TAXCREDIT] = home.credit

    def compute_capital_gains(self, opening_balances=None):
        self.capital_gains = calculate_capital_gains(
            self.state[TaxField.YEAR], self.state[TaxField.CAPITAL_GAIN_3VG],
            self.state.get(TaxField.CAPITAL_LOSS_3VH, 0), opening_balances,
        )

    def compute_capital_taxes(self):
        # simple, flat tax based (opting for progressive tax with box "2OP" is not supported in this simulator)
        self.state[TaxField.CAPITAL_GAIN_TAX] = self.capital_gains["taxable_gain"] * 0.128

    def compute_net_taxes(self):
        # Tax reductions and credits are in part capped ("Plafonnement des niches fiscales")
        # https://www.service-public.fr/particuliers/vosdroits/F31179
        all_taxes_before_capping = self.state[TaxField.TAX_BEFORE_REDUCTIONS] \
                                   - self.state[TaxField.CHARITY_REDUCTION_APPLIED]
        taxes_with_reduction_before_capping = all_taxes_before_capping - self.state[TaxField.SME_SUBSCRIPTION_REDUCTION]
        partial_taxes_2 = max(taxes_with_reduction_before_capping, 0) - self.state[TaxField.CHILDREN_DAYCARE_TAXCREDIT]\
            - self.state[TaxField.HOME_SERVICES_TAXCREDIT]

        fiscal_advantages = all_taxes_before_capping - partial_taxes_2
        if fiscal_advantages > 10000:
            self.flags[TaxInfoFlag.GLOBAL_FISCAL_ADVANTAGES] = f"capped to 10'000€ (originally {fiscal_advantages}€)"
            net_taxes_after_global_capping = all_taxes_before_capping - 10000
        else:
            self.flags[TaxInfoFlag.GLOBAL_FISCAL_ADVANTAGES] = f"{fiscal_advantages}€" + \
                                                               f" (uncapped, {10000 - fiscal_advantages}€ from ceiling)"
            net_taxes_after_global_capping = partial_taxes_2

        net_taxes = net_taxes_after_global_capping + self.state[TaxField.CAPITAL_GAIN_TAX] - self.state[
            TaxField.INTEREST_TAX_ALREADY_PAID_2CK]
        self.state[TaxField.NET_TAXES] = tax_round(net_taxes - self.investments["life_insurance_credit"], 2)

    def compute_social_taxes(self):
        investment_social = self.investments["social"]
        investment_base = (investment_social["ordinary_base"]
                           + investment_social["life_insurance_base"]
                           + investment_social["unallocated_base"])
        csg_crds_base = self.capital_gains["taxable_gain"] \
                        + self.state[TaxField.TAXABLE_ACQUISITION_GAIN_1TZ] \
                        + self.state[TaxField.ACQUISITION_GAIN_REBATES_1UZ] \
                        + self.state[TaxField.ACQUISITION_GAIN_50P_REBATES_1WZ] \
                        + investment_base \
                        + max(self.state[TaxField.RENTAL_INCOME_RESULT], 0) \
                        + self.state[TaxField.TAXABLE_LMNP_INCOME]
        activity_income_crds_base = self.state[TaxField.EXERCISE_GAIN_1_1TT] + self.state[TaxField.EXERCISE_GAIN_2_1UT]
        salary_contrib_10p_base = self.state[TaxField.EXERCISE_GAIN_1_1TT] + self.state[TaxField.EXERCISE_GAIN_2_1UT]

        # Ordinary investment and securities rates are separate from rental,
        # life-insurance and employee-share contributions.
        extra_investment_csg = investment_social["ordinary_base"] * (investment_social["ordinary_rate"] - 0.172)
        extra_securities_csg = self.capital_gains["taxable_gain"] * (self.capital_gains["social_rate"] - 0.172)
        csg_crds_taxes = tax_round((csg_crds_base + activity_income_crds_base) * 0.097 + extra_investment_csg + extra_securities_csg)
        solidarity_75_taxes = tax_round(csg_crds_base * 0.075)
        salary_contrib_10p = salary_contrib_10p_base * 0.1
        self.state[TaxField.NET_SOCIAL_TAXES] = csg_crds_taxes + solidarity_75_taxes + salary_contrib_10p
