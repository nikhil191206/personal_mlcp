"""atlas/v2/extract_rules.py: one rule set per field (sachi.md next stage, task 2 and 3)."""
import pytest

from atlas.v2 import extract_rules as R


def values(field_id, sentence):
    return [v for v, _, _ in R.find(field_id, sentence)]


# ---------- location: the cut-off bug and the "City, Country" preference ----------

@pytest.mark.parametrize("sentence, expected", [
    ("Aeris Example Ltd is based in Leamington Spa, Warwickshire, UK.", ["Leamington Spa, Warwickshire, UK"]),
    ("The company is headquartered in Espoo, Finland, and has offices in Berlin.", ["Espoo, Finland"]),
    ("HQ is in Eindhoven, the Netherlands.", ["Eindhoven, the Netherlands"]),
    ("It is headquartered in The Hague, Netherlands.", ["The Hague, Netherlands"]),
    ("We are based in Frankfurt am Main, Germany.", ["Frankfurt am Main, Germany"]),
    ("The firm is located in Cambridge, which is known for its university.", ["Cambridge"]),
])
def test_location_is_cut_at_the_end_of_the_phrase(sentence, expected):
    assert values("location", sentence) == expected


@pytest.mark.parametrize("sentence", [
    "Our teams are based in UK, Germany and the US.",         # was cut off as "UK, Germany an"
    "The company is headquartered in Warwickshire.",         # a county alone is not a location
    "We are located in Europe.",
    "The firm is based in Oxfordshire.",
])
def test_location_rejects_cut_off_regions_and_country_lists(sentence):
    assert values("location", sentence) == []


def test_location_value_is_always_written_in_the_sentence():
    sentence = "Vaporsorb Systems K.K. is based in Osaka, Japan."
    for value, start, end in R.find("location", sentence):
        assert sentence[start:end] == value


def test_clean_location_rules():
    assert R.clean_location("Espoo, Finland.") == "Espoo, Finland"
    assert R.clean_location("The Hague, Netherlands") == "The Hague, Netherlands"
    assert R.clean_location("Our Espoo") == "Espoo"
    assert R.clean_location("UK, Germany") is None
    assert R.clean_location("Warwickshire") is None
    assert R.clean_location("Surrey County") is None
    assert R.clean_location("North America") is None


# ---------- company block ----------

def test_founded_needs_a_founding_word():
    assert values("founded", "Founded in 2015 in Delft.") == ["2015"]
    assert values("founded", "The company was established in 2012.") == ["2012"]
    assert values("founded", "In business since 2019, we build compressors.") == ["2019"]
    assert values("founded", "The product was launched in 2023.") == []
    assert values("founded", "Since 2012, we have grown quickly.") == []
    assert values("founded", "Founded in 2999.") == []


def test_employees_keep_ranges_and_reject_years():
    assert values("employees", "We have 48 employees.") == ["48"]
    assert values("employees", "The company employs 1,200 people.") == ["1,200"]
    assert values("employees", "11-50 employees") == ["11-50"]
    assert values("employees", "Over 50 to 100 employees work here.") == ["50 to 100"]
    assert values("employees", "a team of 120 engineers") == ["120"]
    assert values("employees", "We employ 2020 employees.") == []
    assert values("employees", "1000 people attended the fair.") == []


def test_company_type_is_the_phrase_as_written():
    assert values("company_type", "A spin-off from a technical university.") == ["spin-off"]
    assert values("company_type", "The company is listed on the Tokyo Stock Exchange.") == [
        "listed on the Tokyo Stock Exchange"]
    assert values("company_type", "Brinecell is a privately held company.") == ["privately held"]
    assert values("company_type", "A joint venture of two utilities.") == ["joint venture"]


# ---------- money block ----------

def test_money_values_keep_their_currency_and_scale():
    assert values("investment", "The startup raised €10 million in a Series A round.") == ["€10 million"]
    assert values("investment", "It secured a £2.5m grant.") == ["£2.5m"]
    assert values("investment", "Total funding of $12 million has been secured.") == ["$12 million"]
    assert values("investment", "They raised a lot of money.") == []
    assert values("investment", "It raised 12 apples.") == []
    assert values("revenue", "Annual revenue of €2.4 million in 2025.") == ["€2.4 million"]
    assert values("revenue", "Revenue reached $3m last year.") == ["$3m"]
    assert values("revenue", "The firm generated EUR 5 million in revenue.") == ["EUR 5 million"]
    assert values("revenue", "Sales of 100 units were made.") == []


def test_a_money_range_stays_a_range():
    assert values("investment", "It raised €2 to 3 million from angels.") == ["€2 to 3 million"]


def test_investment_phase_and_investors():
    assert values("investment_phase", "The company closed a Series A round.")[0] == "Series A"
    assert values("investment_phase", "A pre-seed investment came first.") == ["pre-seed"]
    assert values("investment_phase", "Seeds are planted in spring.") == []
    assert values("investors", "The round was led by Alpha Ventures, Beta Capital and Gamma Fund.") == [
        "Alpha Ventures, Beta Capital and Gamma Fund"]
    assert values("investors", "It is backed by Breakthrough Energy Ventures.") == ["Breakthrough Energy Ventures"]
    assert values("investors", "The round was led by an investor.") == []


def test_looking_for_needs_a_partner_or_funding_word():
    assert values("looking_for", "We are looking for pilot partners to scale the technology.") == [
        "looking for pilot partners to scale the technology"]
    assert values("looking_for", "Seeking investors for the next round.") == ["Seeking investors for the next round"]
    assert values("looking_for", "We are looking for ways to improve.") == []


# ---------- product block ----------

def test_products():
    assert values("main_product", "Our main product is the HyPress 700, a solid-state hydrogen compressor.") == [
        "the HyPress 700, a solid-state hydrogen compressor"]
    assert values("main_product", "The company develops solid-state hydrogen compressors that run oil-free.") == [
        "solid-state hydrogen compressors"]
    assert values("main_product", "We also offer purifiers and dryers.") == []        # that is other_products
    assert values("other_products", "The company also offers purifiers, dryers and heat exchangers.") == [
        "purifiers, dryers and heat exchangers"]
    assert values("target_market", "The company targets the steel, cement and chemical industries.") == [
        "steel, cement and chemical industries"]
    assert values("target_market", "We focus on thinking differently.") == []
    assert values("customers", "Customers include Shell, Air Liquide and Linde.") == ["Shell, Air Liquide and Linde"]
    assert values("customers", "The system was delivered to Vattenfall.") == ["Vattenfall"]


def test_products_in_operation_and_capacity():
    assert values("products_in_operation", "Twelve units are in operation in Finland.") == ["Twelve units"]
    assert values("products_in_operation", "Two pilot units are in operation, one in Spain.") == ["Two pilot units"]
    assert values("products_in_operation", "The firm has installed 3 demonstration units.") == ["3 demonstration units"]
    assert values("production_capacity", "Production capacity of 200 units per year.") == ["200 units per year"]
    assert values("production_capacity", "The factory can produce up to 500 units per year.") == ["500 units per year"]
    assert values("production_capacity", "Manufacturing capacity of 10 MW per year.") == ["10 MW per year"]


def test_a_planned_capacity_is_not_a_fact():
    assert values("production_capacity", "A production capacity of 300 units per year is planned.") == []
    assert values("production_capacity", "We will reach a production capacity of 300 units per year.") == []


# ---------- IP block ----------

def test_patents_count_granted_ones_only():
    assert values("patent_count", "We hold 15 granted patents.") == ["15"]
    assert values("patent_count", "Our patent portfolio of 40 covers three families.") == ["40"]
    assert values("patent_count", "We have 12 patent families.") == ["12"]
    assert values("patent_count", "There are 7 pending patent applications.") == []
    assert values("patent_count", "The firm has 9 patents pending.") == []


def test_ip_people_are_roles_not_names():
    assert values("ip_people", "The team includes an in-house patent attorney.") == ["in-house patent attorney"]
    assert values("ip_people", "A dedicated IP team protects the designs.") == ["dedicated IP team"]
    assert values("ip_people", "The technology is licensed from a university.") == []


# ---------- technology block ----------

def test_efficiency_keeps_ranges_units_and_labels():
    assert values("efficiency", "Round-trip efficiency of 70% at full load.") == ["70%"]
    assert values("efficiency", "The efficiency is 90 to 95% at full load.") == ["90 to 95%"]
    assert values("efficiency", "A 90% efficiency is reached.") == ["90%"]
    assert values("efficiency", "The unit reaches a COP of 4.5.") == ["COP of 4.5"]
    assert values("efficiency", "Energy consumption of 5 kWh/kg is typical.") == ["5 kWh/kg"]
    assert values("efficiency", "Efficiency improved a lot.") == []
    assert values("efficiency", "The efficiency of 90 is high.") == []                # no unit, no value


def test_materials_need_a_material_word():
    assert values("materials", "The electrodes are made of platinum and carbon.") == ["platinum and carbon"]
    assert values("materials", "It uses a ceramic membrane to separate gases.") == ["ceramic membrane"]
    assert values("materials", "The housing is made from recycled content.") == []


def test_operating_conditions_keep_units_ranges_and_minus_signs():
    assert values("operating_conditions", "It operates at pressures up to 700 bar and temperatures of -20 to 60 °C.") == [
        "700 bar", "-20 to 60 °C"]
    assert values("operating_conditions", "Operating pressure is 5 to 12 bar.") == ["5 to 12 bar"]
    assert values("operating_conditions", "It operates with 12 clamps.") == []
    assert values("operating_conditions", "The meeting is at 700 bar of ice cream.") == []   # no operating context


def test_lifetime_and_maintenance():
    assert values("lifetime", "A design life of 25 years is expected.") == ["25 years"]
    assert values("lifetime", "Lifetime of over 80,000 hours.") == ["80,000 hours"]
    assert values("lifetime", "It is designed to last 20 years.") == ["20 years"]
    assert values("lifetime", "A 10-year lifetime is targeted.") == ["10-year lifetime"]
    assert values("lifetime", "The lifetime is long.") == []
    assert values("maintenance", "The system is maintenance-free.") == ["maintenance-free"]
    assert values("maintenance", "A service interval of 8000 hours applies.") == ["service interval of 8000 hours"]
    assert values("maintenance", "The unit is serviced every 12 months.") == ["serviced every 12 months"]


def test_operating_principle():
    assert values("operating_principle", "The device works by compressing hydrogen across a membrane.") == [
        "compressing hydrogen across a membrane"]
    assert values("operating_principle", "It is based on the principle of metal hydride absorption.") == [
        "metal hydride absorption"]
    assert values("operating_principle", "It works fine.") == []


# ---------- cost block ----------

def test_costs_are_split_between_product_and_running_cost():
    assert values("product_cost", "The price is €250,000 per unit.") == ["€250,000 per unit"]
    assert values("product_cost", "Capex of $1,200/kW is expected.") == ["$1,200/kW"]
    assert values("product_cost", "It costs about $3 million.") == ["$3 million"]
    assert values("product_cost", "The operating cost of €5000 per year is low.") == []
    assert values("running_cost", "Operating costs of €5,000 per year.") == ["€5,000 per year"]
    assert values("running_cost", "OPEX of $20/MWh.") == ["$20/MWh"]
    assert values("running_cost", "The maintenance cost of EUR 1000 per year.") == ["EUR 1000 per year"]
    assert values("running_cost", "The price is €250,000 per unit.") == []


def test_every_rule_field_is_a_real_field_and_personal_fields_have_no_rule():
    from atlas.v2 import fields as F
    assert set(R.RULE_FIELDS) <= set(F.FIELD_IDS)
    assert not set(R.RULE_FIELDS) & F.PERSONAL_FIELD_IDS
    assert not {f.field_id for f in F.FIELDS if f.filled_by == "assessment"} & set(R.RULE_FIELDS)


def test_a_sector_sentence_is_not_about_the_company():
    assert not R.about_company("The hydrogen sector in Europe employs 5000 people.", "Kelvora Compression")
    assert R.about_company("Kelvora employs 64 people.", "Kelvora Compression")
    assert R.about_company("We employ 64 people.", "Kelvora Compression")
    assert R.about_company("Founded in 2017.", "Kelvora Compression")
