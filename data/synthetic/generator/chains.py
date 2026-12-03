from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from data.synthetic.generator.entities import (
    DISTRICTS,
    STATES,
    TEHSILS,
    UNIT_FACTORS_SQM,
    VILLAGES,
    FictionalPerson,
    make_chronological_dates,
    make_khasra_no,
    make_khewat_no,
    make_parcel_areas,
    make_person,
    make_shares,
)


@dataclass
class OwnerEntry:
    """Owner share entry in ground truth and template rendering."""

    person: FictionalPerson
    name_display: str
    father_or_spouse: str
    share_num: int
    share_den: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize owner share entry."""
        return {
            "name_raw": self.name_display,
            "name_en": self.person.name_en,
            "father_or_spouse": self.father_or_spouse,
            "share_num": self.share_num,
            "share_den": self.share_den,
        }


@dataclass
class KhasraParcel:
    """Individual khasra parcel entry."""

    khasra_no: str
    area: float
    remark: str


@dataclass
class SyntheticDocument:
    """In-memory representation of one synthetic land record document."""

    doc_id: str
    chain_id: str
    doc_type: str  # "jamabandi" | "mutation" | "sale_deed"
    script: str  # "en" | "hi" | "pa"
    state: str
    district: str
    tehsil: str
    village: str
    khewat_no: str
    khasra_no: str
    total_area: float
    area_unit: str
    area_unit_label: str
    area_sqm: float
    acquisition_date: str
    issue_date: str
    record_year: str
    mutation_no: str | None
    mutation_date: str | None
    deed_no: str | None
    deed_date: str | None
    seller_en: str | None
    seller_display: str | None
    buyer_en: str | None
    buyer_display: str | None
    previous_owner_en: str | None
    previous_owner_display: str | None
    officer_name: str
    order_note: str
    owners: list[OwnerEntry]
    khasra_parcels: list[KhasraParcel]
    overwrite_field: str | None = None
    overwrite_old_value: str | None = None
    extra_claims: list[dict[str, Any]] = field(default_factory=list)

    def to_ground_truth(self, split: str, degradation_level: str) -> dict[str, Any]:
        """Serialize canonical ground truth JSON for the generated document."""
        return {
            "doc_id": self.doc_id,
            "chain_id": self.chain_id,
            "split": split,
            "doc_type": self.doc_type,
            "script": self.script,
            "degradation_level": degradation_level,
            "state": self.state,
            "district": self.district,
            "tehsil": self.tehsil,
            "village": self.village,
            "khewat_no": self.khewat_no,
            "khasra_no": self.khasra_no,
            "total_area": self.total_area,
            "area_unit": self.area_unit,
            "area_sqm": round(self.area_sqm, 4),
            "acquisition_date": self.acquisition_date,
            "issue_date": self.issue_date,
            "mutation_no": self.mutation_no,
            "mutation_date": self.mutation_date,
            "deed_no": self.deed_no,
            "deed_date": self.deed_date,
            "seller": self.seller_en,
            "buyer": self.buyer_en,
            "previous_owner": self.previous_owner_en,
            "owners": [owner.to_dict() for owner in self.owners],
            "khasra_parcels": [
                {"khasra_no": p.khasra_no, "area": p.area, "remark": p.remark}
                for p in self.khasra_parcels
            ],
            "conflicting_claims": self.extra_claims,
        }


def _build_owners(
    rng: random.Random,
    script: str,
    primary_person: FictionalPerson | None = None,
) -> list[OwnerEntry]:
    shares = make_shares(rng)
    owners: list[OwnerEntry] = []
    for idx, (num, den) in enumerate(shares):
        person = primary_person if (idx == 0 and primary_person is not None) else make_person(rng)
        owners.append(
            OwnerEntry(
                person=person,
                name_display=person.display_name(script),
                father_or_spouse=person.display_father(script),
                share_num=num,
                share_den=den,
            )
        )
    return owners


def generate_chain(chain_index: int, rng: random.Random) -> list[SyntheticDocument]:
    """Generate a linked 3-document chain: Jamabandi -> Mutation -> Sale Deed."""
    chain_id = f"chain_{chain_index:04d}"
    scripts = ["en", "hi", "pa"]
    base_script = scripts[chain_index % len(scripts)]

    state_loc = rng.choice(STATES)
    district_loc = rng.choice(DISTRICTS)
    tehsil_loc = rng.choice(TEHSILS)
    village_loc = rng.choice(VILLAGES)

    khewat_no = make_khewat_no(rng)
    num_parcels = rng.randint(1, 3)
    total_area, parcel_areas = make_parcel_areas(rng, num_parcels)
    khasra_nos = [make_khasra_no(rng) for _ in range(num_parcels)]
    primary_khasra = khasra_nos[0]

    area_unit = rng.choice(list(UNIT_FACTORS_SQM.keys()))
    factor_sqm, unit_loc = UNIT_FACTORS_SQM[area_unit]
    area_sqm = total_area * factor_sqm

    acq_date, mut_date, deed_date = make_chronological_dates(rng)
    mutation_no = f"M-{rng.randint(1000, 9999)}"
    deed_no = f"SD-{rng.randint(10000, 99999)}"

    jamabandi_primary = make_person(rng)
    mutation_primary = make_person(rng)
    sale_buyer = make_person(rng)
    officer_person = make_person(rng)

    def build_parcels(script: str) -> list[KhasraParcel]:
        remark_text = {"en": "Irrigated", "hi": "सिंचित", "pa": "ਸਿੰਚਿਤ"}[script]
        return [
            KhasraParcel(khasra_no=kno, area=area, remark=remark_text)
            for kno, area in zip(khasra_nos, parcel_areas, strict=True)
        ]

    # Document 1: Jamabandi
    j_script = base_script
    j_owners = _build_owners(rng, j_script, primary_person=jamabandi_primary)
    jamabandi = SyntheticDocument(
        doc_id=f"{chain_id}_01_jamabandi",
        chain_id=chain_id,
        doc_type="jamabandi",
        script=j_script,
        state=state_loc.for_script(j_script),
        district=district_loc.for_script(j_script),
        tehsil=tehsil_loc.for_script(j_script),
        village=village_loc.for_script(j_script),
        khewat_no=khewat_no,
        khasra_no=primary_khasra,
        total_area=total_area,
        area_unit=area_unit,
        area_unit_label=unit_loc.for_script(j_script),
        area_sqm=area_sqm,
        acquisition_date=acq_date.isoformat(),
        issue_date=(acq_date).isoformat(),
        record_year=f"{acq_date.year}-{acq_date.year + 1}",
        mutation_no=None,
        mutation_date=None,
        deed_no=None,
        deed_date=None,
        seller_en=None,
        seller_display=None,
        buyer_en=None,
        buyer_display=None,
        previous_owner_en=None,
        previous_owner_display=None,
        officer_name=officer_person.display_name(j_script),
        order_note="",
        owners=j_owners,
        khasra_parcels=build_parcels(j_script),
    )

    # Document 2: Mutation (transfers from jamabandi_primary -> mutation_primary + co-owners)
    m_script = scripts[(chain_index + 1) % len(scripts)] if rng.random() < 0.3 else base_script
    m_owners = _build_owners(rng, m_script, primary_person=mutation_primary)
    order_note_map = {
        "en": f"Sanctioned transfer from {jamabandi_primary.name_en} to {mutation_primary.name_en}",
        "hi": f"{jamabandi_primary.name_hi} से {mutation_primary.name_hi} को नामांतरण स्वीकृत",
        "pa": f"{jamabandi_primary.name_pa} ਤੋਂ {mutation_primary.name_pa} ਨੂੰ ਇੰਤਕਾਲ ਮਨਜ਼ੂਰ",
    }
    mutation = SyntheticDocument(
        doc_id=f"{chain_id}_02_mutation",
        chain_id=chain_id,
        doc_type="mutation",
        script=m_script,
        state=state_loc.for_script(m_script),
        district=district_loc.for_script(m_script),
        tehsil=tehsil_loc.for_script(m_script),
        village=village_loc.for_script(m_script),
        khewat_no=khewat_no,
        khasra_no=primary_khasra,
        total_area=total_area,
        area_unit=area_unit,
        area_unit_label=UNIT_FACTORS_SQM[area_unit][1].for_script(m_script),
        area_sqm=area_sqm,
        acquisition_date=acq_date.isoformat(),
        issue_date=mut_date.isoformat(),
        record_year=str(mut_date.year),
        mutation_no=mutation_no,
        mutation_date=mut_date.isoformat(),
        deed_no=None,
        deed_date=None,
        seller_en=None,
        seller_display=None,
        buyer_en=None,
        buyer_display=None,
        previous_owner_en=jamabandi_primary.name_en,
        previous_owner_display=jamabandi_primary.display_name(m_script),
        officer_name=officer_person.display_name(m_script),
        order_note=order_note_map[m_script],
        owners=m_owners,
        khasra_parcels=build_parcels(m_script),
    )

    # Document 3: Sale Deed (seller = mutation_primary, buyer = sale_buyer)
    s_script = scripts[(chain_index + 2) % len(scripts)] if rng.random() < 0.3 else base_script
    s_owners = _build_owners(rng, s_script, primary_person=sale_buyer)
    sale_deed = SyntheticDocument(
        doc_id=f"{chain_id}_03_sale_deed",
        chain_id=chain_id,
        doc_type="sale_deed",
        script=s_script,
        state=state_loc.for_script(s_script),
        district=district_loc.for_script(s_script),
        tehsil=tehsil_loc.for_script(s_script),
        village=village_loc.for_script(s_script),
        khewat_no=khewat_no,
        khasra_no=primary_khasra,
        total_area=total_area,
        area_unit=area_unit,
        area_unit_label=UNIT_FACTORS_SQM[area_unit][1].for_script(s_script),
        area_sqm=area_sqm,
        acquisition_date=mut_date.isoformat(),
        issue_date=deed_date.isoformat(),
        record_year=str(deed_date.year),
        mutation_no=None,
        mutation_date=None,
        deed_no=deed_no,
        deed_date=deed_date.isoformat(),
        seller_en=mutation_primary.name_en,
        seller_display=mutation_primary.display_name(s_script),
        buyer_en=sale_buyer.name_en,
        buyer_display=sale_buyer.display_name(s_script),
        previous_owner_en=None,
        previous_owner_display=None,
        officer_name=officer_person.display_name(s_script),
        order_note="",
        owners=s_owners,
        khasra_parcels=build_parcels(s_script),
    )

    return [jamabandi, mutation, sale_deed]
