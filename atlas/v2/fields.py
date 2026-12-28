"""The Version 2 report fields: one entry for every question on the Atlas Copco template (new_format_MSA_V2.png).

Owner: Sachi. The field_ids and their blocks are fixed by 00_PARENT.md section 4.5, so every module can use them now.

    FIELDS               all 41 fields, in template order (block by block, top to bottom)
    BLOCKS               the six block ids (the names in parent 4.5), in template order
    BLOCK_LABELS         block id -> the label printed on the template
    BLOCK_ATTACHMENTS    block id -> the "Attachments:" hint printed in that block, if it has one
    FIELD_IDS            the field_ids, in template order
    PERSONAL_FIELD_IDS   fields that hold personal data; they stay TO_COMPLETE until Atlas Copco confirms (rule 3)
    TO_COMPLETE          the text shown for any field without a source
    PAGE                 the other printed parts of the page (title, logo and picture places, TRL scale, version table)
    get(field_id), by_block(block), research_field_ids(), template_lines(block)

Each Field has
    line       the template line, word for word, as it is printed (several fields can share one line)
    question   the part of that line this field answers, word for word
    type       text | year | count | money | list | url
    personal   True for personal data
    filled_by  research (extract and review, from sources) | assessment (assess.py drafts it, is_draft = True)
               | links (collected links)

The template's own spelling and punctuation are kept on purpose (for example "Does proposed solution ... has"),
so the report prints exactly what Atlas Copco wrote. The TRL is not a field: it is Assessment.trl in the contract,
shown on the TRL scale. The `maturity` field is the template's text question about how developed the technology is.

This module imports nothing from atlas.models or atlas.v2.models, touches no storage and makes no network calls.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

TO_COMPLETE = "to complete"

Block = Literal[
    "Business and ownership",
    "Products, markets, finances",
    "Technology",
    "Assessment by Atlas Copco",
    "Value for Atlas Copco",
    "Links",
]
FieldType = Literal["text", "year", "count", "money", "list", "url"]
FilledBy = Literal["research", "assessment", "links"]

BLOCKS: tuple[str, ...] = (
    "Business and ownership",
    "Products, markets, finances",
    "Technology",
    "Assessment by Atlas Copco",
    "Value for Atlas Copco",
    "Links",
)
TYPES: tuple[str, ...] = ("text", "year", "count", "money", "list", "url")

BLOCK_LABELS: dict[str, str] = {
    "Business and ownership": "Business Description and Ownership structure",
    "Products, markets, finances": "Products, markets and finances",
    "Technology": "Technology /product/ service description",
    "Assessment by Atlas Copco": "Technology assessment by Atlas Copco",
    "Value for Atlas Copco": "Value for Atlas Copco",
    "Links": "Links and attachments",
}
BLOCK_ATTACHMENTS: dict[str, str] = {
    "Business and ownership": "Pitch decks, financial statements, company brochures…",
    "Technology": "Process scheme, technical information sheet, performance data, drawings…",
    "Links": "Patents, company info, technical explanation, internal reports ….",
}
PAGE: dict = {
    "title": "Startup/company name",
    "logo": "Company Logo",
    "product_picture": "Picture of the product",
    "trl_scale": "TRL scale",
    "version_columns": ("Document version", "Modifications", "Name, surname and role", "Date"),
    "version_hints": ("Document version (e.g. Original, Ver 1…)", "List of modifications made (to the original document)",
                      "Name, surname and position/role of reviewers and report writers", "Report publishing date"),
    "group_logo": "Atlas Copco Group",
}


class Field(BaseModel):
    """One question on the template."""
    model_config = ConfigDict(frozen=True)

    field_id: str
    block: Block
    line: str
    question: str
    type: FieldType = "text"
    personal: bool = False
    filled_by: FilledBy = "research"


_B1, _B2, _B3, _B4, _B5, _B6 = BLOCKS

# Template lines that hold more than one question.
_L_FROM = "Where is startup from (city country)? When was it founded?"
_L_MONEY = "What is yearly revenue, total investments? What is startup’s investment phase)"


def _f(field_id, block, line, question=None, type_="text", personal=False, filled_by="research") -> Field:
    return Field(field_id=field_id, block=block, line=line, question=question or line, type=type_,
                 personal=personal, filled_by=filled_by)


FIELDS: tuple[Field, ...] = (
    # Business Description and Ownership structure
    _f("location", _B1, _L_FROM, "Where is startup from (city country)?"),
    _f("founded", _B1, _L_FROM, "When was it founded?", "year"),
    _f("company_type", _B1, "What is a company type? (e.g. spin-off, stock market listed, private)"),
    _f("ceo", _B1, "Who is CEO?", personal=True),
    _f("employees", _B1, "How many employees?", type_="count"),
    _f("revenue", _B1, _L_MONEY, "What is yearly revenue", "money"),
    _f("investment", _B1, _L_MONEY, "total investments?", "money"),
    _f("investment_phase", _B1, _L_MONEY, "What is startup’s investment phase"),
    _f("investors", _B1, "Who are investors?", type_="list"),
    _f("products_in_operation", _B1, "How many products in operation? Where?"),
    _f("looking_for", _B1,
       "What are they looking for (e.g. investment, strategic partnership, applications…). When?"),
    _f("patent_count", _B1, "How many patents under company name?", type_="count"),
    _f("ip_people", _B1, "Are there any company employees with strong IP background?"),
    # Products, markets and finances
    _f("main_product", _B2, "What is their main product?"),
    _f("other_products", _B2, "Are there other products available?", type_="list"),
    _f("target_market", _B2, "What is the target market (mentioned by the company and own opinion)"),
    _f("customers", _B2, "Who are customers/clients (company names)?", type_="list"),
    _f("product_cost", _B2, "Product cost?", type_="money"),
    _f("running_cost", _B2, "Product OPEX, maintenance, license cost?", type_="money"),
    _f("production_capacity", _B2, "Production capacity (e.g. units/year)?", type_="count"),
    # Technology /product/ service description
    _f("operating_principle", _B3, "Short description of operating principles (focus on the novelty)"),
    _f("efficiency", _B3, "What is efficiency?"),
    _f("materials", _B3, "What are materials used?"),
    _f("operating_conditions", _B3,
       "Operating conditions range (e.g. temperature, pressure, flow, working fluids, humidity…)?"),
    _f("lifetime", _B3, "What is expected product lifetime?"),
    _f("maintenance", _B3, "What are product service/maintenance requirements?"),
    # Technology assessment by Atlas Copco
    _f("advantages", _B4, "What are technology/product main advantages (strong points)?", filled_by="assessment"),
    _f("competitive_advantage", _B4, "What is main competitive advantage (compared to similar products)?",
       filled_by="assessment"),
    _f("business_model", _B4, "Does proposed solution/technology/product has strong/weak business model behind?",
       filled_by="assessment"),
    _f("business_conditions", _B4, "Under which conditions would this solution have good business potential "
       "(e.g. low material price, high energy cost etc.)?", filled_by="assessment"),
    _f("competitors", _B4, "Who are competitors and what is their position "
       "(e.g. market position, IP, development level…)?", type_="list", filled_by="assessment"),
    _f("disadvantages", _B4, "What are technology/product main disadvantages (weak points)?", filled_by="assessment"),
    _f("weakness_fixable", _B4, "Could technology weak points be easily resolved (with AC or external expertise)?",
       filled_by="assessment"),
    _f("maturity", _B4, "Is the technology well developed or in initial testing phase with a lot of uncertainties?",
       filled_by="assessment"),
    # Value for Atlas Copco
    _f("collaboration_view", _B5, "What is company’s/startup’s view on collaboration? "
       "Are they proposing or looking for something?", filled_by="assessment"),
    _f("collaboration_point", _B5, "What do we see as potential collaboration point?", filled_by="assessment"),
    _f("threat_or_opportunity", _B5,
       "Does this technology represent market threat or opportunity for our existing products?",
       filled_by="assessment"),
    _f("ac_products_fit", _B5, "Could we provide some AC products to improve their solution?", filled_by="assessment"),
    # Links and attachments
    _f("website", _B6, "Link to company website", type_="url", filled_by="links"),
    _f("contact", _B6, "Name, position and contact mail of the person who you were in contact with",
       personal=True, filled_by="links"),
    _f("attachments", _B6, BLOCK_ATTACHMENTS["Links"], type_="list", filled_by="links"),
)

FIELD_IDS: tuple[str, ...] = tuple(f.field_id for f in FIELDS)
PERSONAL_FIELD_IDS: frozenset[str] = frozenset(f.field_id for f in FIELDS if f.personal)
_BY_ID = {f.field_id: f for f in FIELDS}


def get(field_id: str) -> Field:
    """The field with this id. Raises KeyError naming the valid ids, so a typo shows up at once."""
    try:
        return _BY_ID[field_id]
    except KeyError:
        raise KeyError(f"unknown field_id {field_id!r}; valid ids: {', '.join(FIELD_IDS)}") from None


def by_block(block: str) -> list[Field]:
    """The fields of one block, in template order. Raises KeyError for an unknown block id."""
    if block not in BLOCKS:
        raise KeyError(f"unknown block {block!r}; valid blocks: {', '.join(BLOCKS)}")
    return [f for f in FIELDS if f.block == block]


def template_lines(block: str) -> list[str]:
    """The printed question lines of one block, in order, each once. The Links block's attachments hint is
    printed apart (BLOCK_ATTACHMENTS), so it is not one of its lines."""
    out: list[str] = []
    for f in by_block(block):
        if f.line not in out and f.line != BLOCK_ATTACHMENTS.get(block):
            out.append(f.line)
    return out


def research_field_ids() -> list[str]:
    """Fields the planner should look for in sources: filled by research or links, and not personal data."""
    return [f.field_id for f in FIELDS if f.filled_by in ("research", "links") and not f.personal]


# Fields with one true current value. Two different values in two sources is a conflict only for these.
# Every other research field can hold several correct values (several investors, products, operating limits,
# funding rounds over time), so different values there are listed together, not flagged.
SINGLE_VALUE_IDS: frozenset[str] = frozenset({"location", "founded", "employees", "patent_count", "website"})


def is_single_value(field_id: str) -> bool:
    return field_id in SINGLE_VALUE_IDS
