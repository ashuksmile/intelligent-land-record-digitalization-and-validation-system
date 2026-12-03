from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction


@dataclass(frozen=True)
class LocalizedText:
    """Parallel English, Hindi (Devanagari), and Punjabi (Gurmukhi) representation."""

    en: str
    hi: str
    pa: str

    def for_script(self, script: str) -> str:
        """Return text in the requested script ('en', 'hi', or 'pa')."""
        if script == "hi":
            return self.hi
        if script == "pa":
            return self.pa
        return self.en


LABELS: dict[str, dict[str, str]] = {
    "en": {
        "synthetic_banner": "SYNTHETIC TEST RECORD — NO REAL PERSONAL DATA",
        "title_jamabandi": "JAMABANDI / FARD REGISTER",
        "jamabandi_subtitle": "Record of Rights (Fictional Sample)",
        "title_mutation": "MUTATION / INTKAL REGISTER",
        "mutation_subtitle": "Transfer Entry (Fictional Sample)",
        "title_sale_deed": "REGISTERED SALE DEED EXTRACT",
        "deed_subtitle": "Conveyance Summary (Fictional Sample)",
        "state": "State",
        "district": "District",
        "tehsil": "Tehsil",
        "village": "Village",
        "khewat_no": "Khewat No.",
        "khasra_no": "Khasra No.",
        "total_area": "Total Area",
        "acquisition_date": "Acquisition Date",
        "owner_name": "Owner Name",
        "father_or_spouse": "Father / Spouse",
        "share": "Share",
        "parcel_area": "Parcel Area",
        "remarks": "Remarks",
        "seal_office": "REVENUE OFFICE",
        "seal_tehsildar": "TEHSILDAR SEAL",
        "seal_registrar": "SUB-REGISTRAR",
        "patwari_sign": "Patwari",
        "revenue_officer": "Revenue Officer",
        "sub_registrar": "Sub-Registrar",
        "issue_date": "Issue Date",
        "mutation_no": "Mutation No.",
        "mutation_date": "Mutation Date",
        "previous_owners": "Previous Owner",
        "new_owners": "New Owner(s)",
        "sanction_order": "Sanction Order",
        "deed_no": "Deed No.",
        "deed_date": "Deed Date",
        "seller": "Seller (Vendor)",
        "buyer": "Buyer (Vendee)",
        "share_transferred": "Share Transferred",
        "buyer_share_holders": "Buyer Share Holders",
        "synthetic_watermark": "DECISION SUPPORT TEST FIXTURE — NOT A LEGAL DOCUMENT",
    },
    "hi": {
        "synthetic_banner": "कृत्रिम परीक्षण अभिलेख — कोई वास्तविक व्यक्तिगत डेटा नहीं",
        "title_jamabandi": "जमाबंदी / फर्द रजिस्टर",
        "jamabandi_subtitle": "अधिकार अभिलेख (काल्पनिक नमूना)",
        "title_mutation": "दाखिल-खारिज / इंतकाल रजिस्टर",
        "mutation_subtitle": "हस्तांतरण प्रविष्टि (काल्पनिक नमूना)",
        "title_sale_deed": "पंजीकृत विक्रय विलेख सार",
        "deed_subtitle": "हस्तांतरण विवरण (काल्पनिक नमूना)",
        "state": "राज्य",
        "district": "जिला",
        "tehsil": "तहसील",
        "village": "ग्राम",
        "khewat_no": "खेवट संख्या",
        "khasra_no": "खसरा संख्या",
        "total_area": "कुल क्षेत्रफल",
        "acquisition_date": "अधिग्रहण तिथि",
        "owner_name": "भूमि स्वामी का नाम",
        "father_or_spouse": "पिता / पति का नाम",
        "share": "हिस्सा",
        "parcel_area": "खसरा क्षेत्रफल",
        "remarks": "टिप्पणी",
        "seal_office": "राजस्व कार्यालय",
        "seal_tehsildar": "तहसीलदार मुहर",
        "seal_registrar": "उप-निबंधक",
        "patwari_sign": "पटवारी",
        "revenue_officer": "राजस्व अधिकारी",
        "sub_registrar": "उप-निबंधक",
        "issue_date": "जारी तिथि",
        "mutation_no": "इंतकाल संख्या",
        "mutation_date": "इंतकाल तिथि",
        "previous_owners": "पूर्व स्वामी",
        "new_owners": "नवीन स्वामी",
        "sanction_order": "स्वीकृति आदेश",
        "deed_no": "विलेख संख्या",
        "deed_date": "विलेख तिथि",
        "seller": "विक्रेता",
        "buyer": "क्रेता",
        "share_transferred": "हस्तांतरित हिस्सा",
        "buyer_share_holders": "क्रेता हिस्सेदार",
        "synthetic_watermark": "केवल परीक्षण हेतु — कानूनी दस्तावेज़ नहीं",
    },
    "pa": {
        "synthetic_banner": "ਨਕਲੀ ਟੈਸਟ ਰਿਕਾਰਡ — ਕੋਈ ਅਸਲ ਨਿੱਜੀ ਡੇਟਾ ਨਹੀਂ",
        "title_jamabandi": "ਜਮਾਂਬੰਦੀ / ਫਰਦ ਰਜਿਸਟਰ",
        "jamabandi_subtitle": "ਹੱਕਾਂ ਦਾ ਰਿਕਾਰਡ (ਕਾਲਪਨਿਕ ਨਮੂਨਾ)",
        "title_mutation": "ਇੰਤਕਾਲ ਰਜਿਸਟਰ",
        "mutation_subtitle": "ਤਬਾਦਲਾ ਇੰਦਰਾਜ (ਕਾਲਪਨਿਕ ਨਮੂਨਾ)",
        "title_sale_deed": "ਰਜਿਸਟਰਡ ਬੈਨਾਮਾ ਸਾਰ",
        "deed_subtitle": "ਵਿਕਰੀ ਵੇਰਵਾ (ਕਾਲਪਨਿਕ ਨਮੂਨਾ)",
        "state": "ਰਾਜ",
        "district": "ਜ਼ਿਲ੍ਹਾ",
        "tehsil": "ਤਹਿਸੀਲ",
        "village": "ਪਿੰਡ",
        "khewat_no": "ਖੇਵਟ ਨੰਬਰ",
        "khasra_no": "ਖਸਰਾ ਨੰਬਰ",
        "total_area": "ਕੁੱਲ ਰਕਬਾ",
        "acquisition_date": "ਪ੍ਰਾਪਤੀ ਮਿਤੀ",
        "owner_name": "ਮਾਲਕ ਦਾ ਨਾਮ",
        "father_or_spouse": "ਪਿਤਾ / ਪਤੀ",
        "share": "ਹਿੱਸਾ",
        "parcel_area": "ਖਸਰਾ ਰਕਬਾ",
        "remarks": "ਟਿੱਪਣੀ",
        "seal_office": "ਮਾਲ ਦਫ਼ਤਰ",
        "seal_tehsildar": "ਤਹਿਸੀਲਦਾਰ ਮੋਹਰ",
        "seal_registrar": "ਸਬ-ਰਜਿਸਟਰਾਰ",
        "patwari_sign": "ਪਟਵਾਰੀ",
        "revenue_officer": "ਮਾਲ ਅਧਿਕਾਰੀ",
        "sub_registrar": "ਸਬ-ਰਜਿਸਟਰਾਰ",
        "issue_date": "ਜਾਰੀ ਮਿਤੀ",
        "mutation_no": "ਇੰਤਕਾਲ ਨੰਬਰ",
        "mutation_date": "ਇੰਤਕਾਲ ਮਿਤੀ",
        "previous_owners": "ਪਿਛਲਾ ਮਾਲਕ",
        "new_owners": "ਨਵੇਂ ਮਾਲਕ",
        "sanction_order": "ਮਨਜ਼ੂਰੀ ਹੁਕਮ",
        "deed_no": "ਦਸਤਾਵੇਜ਼ ਨੰਬਰ",
        "deed_date": "ਦਸਤਾਵੇਜ਼ ਮਿਤੀ",
        "seller": "ਵੇਚਣ ਵਾਲਾ",
        "buyer": "ਖਰੀਦਦਾਰ",
        "share_transferred": "ਤਬਦੀਲ ਹਿੱਸਾ",
        "buyer_share_holders": "ਖਰੀਦਦਾਰ ਹਿੱਸੇਦਾਰ",
        "synthetic_watermark": "ਸਿਰਫ਼ ਟੈਸਟ ਲਈ — ਕਾਨੂੰਨੀ ਦਸਤਾਵੇਜ਼ ਨਹੀਂ",
    },
}


GIVEN_NAMES: list[LocalizedText] = [
    LocalizedText("Aarav", "आरव", "ਆਰਵ"),
    LocalizedText("Harpreet", "हरप्रीत", "ਹਰਪ੍ਰੀਤ"),
    LocalizedText("Meera", "मीरा", "ਮੀਰਾ"),
    LocalizedText("Gurdev", "गुरुदेव", "ਗੁਰਦੇਵ"),
    LocalizedText("Kavita", "कविता", "ਕਵਿਤਾ"),
    LocalizedText("Rajinder", "राजिंदर", "ਰਾਜਿੰਦਰ"),
    LocalizedText("Simran", "सिमरन", "ਸਿਮਰਨ"),
    LocalizedText("Vikram", "विक्रम", "ਵਿਕਰਮ"),
    LocalizedText("Sukhbir", "सुखबीर", "ਸੁਖਬੀਰ"),
    LocalizedText("Nandini", "नंदिनी", "ਨੰਦਿਨੀ"),
    LocalizedText("Balwinder", "बलविंदर", "ਬਲਵਿੰਦਰ"),
    LocalizedText("Prakash", "प्रकाश", "ਪ੍ਰਕਾਸ਼"),
]

SURNAMES: list[LocalizedText] = [
    LocalizedText("Sharma", "शर्मा", "ਸ਼ਰਮਾ"),
    LocalizedText("Gill", "गिल", "ਗਿੱਲ"),
    LocalizedText("Verma", "वर्मा", "ਵਰਮਾ"),
    LocalizedText("Sandhu", "संधू", "ਸੰਧੂ"),
    LocalizedText("Patel", "पटेल", "ਪਟੇਲ"),
    LocalizedText("Dhillon", "ढिल्लों", "ਢਿੱਲੋਂ"),
    LocalizedText("Mehta", "मेहता", "ਮਹਿਤਾ"),
    LocalizedText("Sidhu", "सिद्धू", "ਸਿੱਧੂ"),
    LocalizedText("Chauhan", "चौहान", "ਚੌਹਾਨ"),
    LocalizedText("Bains", "बैंस", "ਬੈਂਸ"),
]

STATES: list[LocalizedText] = [
    LocalizedText("Punjab (Sample)", "पंजाब (नमूना)", "ਪੰਜਾਬ (ਨਮੂਨਾ)"),
    LocalizedText("Haryana (Sample)", "हरियाणा (नमूना)", "ਹਰਿਆਣਾ (ਨਮੂਨਾ)"),
]

DISTRICTS: list[LocalizedText] = [
    LocalizedText("Suryapur", "सूर्यपुर", "ਸੂਰਜਪੁਰ"),
    LocalizedText("Kishangarh", "किशनगढ़", "ਕਿਸ਼ਨਗੜ੍ਹ"),
    LocalizedText("Harinagar", "हरिनगर", "ਹਰੀਨਗਰ"),
    LocalizedText("Chandigarh-Mock", "चंडीगढ़-मॉक", "ਚੰਡੀਗੜ੍ਹ-ਮਾਕ"),
]

TEHSILS: list[LocalizedText] = [
    LocalizedText("Tejpur", "तेजपुर", "ਤੇਜਪੁਰ"),
    LocalizedText("Nirmalgarh", "निर्मलगढ़", "ਨਿਰਮਲਗੜ੍ਹ"),
    LocalizedText("Amritnagar", "अमृतनगर", "ਅੰਮ੍ਰਿਤਨਗਰ"),
]

VILLAGES: list[LocalizedText] = [
    LocalizedText("Rampura Kalan", "रामपुरा कलां", "ਰਾਮਪੁਰਾ ਕਲਾਂ"),
    LocalizedText("Sukhchainpur", "सुखचैनपुर", "ਸੁਖਚੈਨਪੁਰ"),
    LocalizedText("Dhanpur", "धनपुर", "ਧਨਪੁਰ"),
    LocalizedText("Fatehpur Mock", "फतेहपुर मॉक", "ਫਤਿਹਪੁਰ ਮਾਕ"),
    LocalizedText("Bhimpur", "भीमपुर", "ਭੀਮਪੁਰ"),
]

UNIT_FACTORS_SQM: dict[str, tuple[float, LocalizedText]] = {
    "kanal": (505.8570528, LocalizedText("Kanal", "कनाल", "ਕਨਾਲ")),
    "marla": (25.29285264, LocalizedText("Marla", "मरला", "ਮਰਲਾ")),
    "bigha": (2529.285264, LocalizedText("Bigha", "बीघा", "ਬੀਘਾ")),
}

SHARE_PARTITIONS: list[list[tuple[int, int]]] = [
    [(1, 1)],
    [(1, 2), (1, 2)],
    [(1, 3), (2, 3)],
    [(1, 2), (1, 4), (1, 4)],
    [(1, 3), (1, 3), (1, 3)],
    [(2, 5), (2, 5), (1, 5)],
    [(1, 4), (1, 4), (1, 4), (1, 4)],
]


@dataclass
class FictionalPerson:
    """Synthetic person with multilingual name variants."""

    name_en: str
    name_hi: str
    name_pa: str
    father_en: str
    father_hi: str
    father_pa: str

    def display_name(self, script: str) -> str:
        """Return person name in the target script."""
        return {"en": self.name_en, "hi": self.name_hi, "pa": self.name_pa}.get(
            script, self.name_en
        )

    def display_father(self, script: str) -> str:
        """Return father/spouse name in the target script."""
        return {"en": self.father_en, "hi": self.father_hi, "pa": self.father_pa}.get(
            script, self.father_en
        )


def make_person(rng: random.Random) -> FictionalPerson:
    """Generate a deterministic fictional person with parallel scripts."""
    g = rng.choice(GIVEN_NAMES)
    s = rng.choice(SURNAMES)
    fg = rng.choice(GIVEN_NAMES)
    return FictionalPerson(
        name_en=f"{g.en} {s.en}",
        name_hi=f"{g.hi} {s.hi}",
        name_pa=f"{g.pa} {s.pa}",
        father_en=f"{fg.en} {s.en}",
        father_hi=f"{fg.hi} {s.hi}",
        father_pa=f"{fg.pa} {s.pa}",
    )


def make_shares(rng: random.Random) -> list[tuple[int, int]]:
    """Pick a share partition whose fractions sum strictly to 1."""
    partition = rng.choice(SHARE_PARTITIONS)
    assert sum(Fraction(n, d) for n, d in partition) == Fraction(1, 1)
    return list(partition)


def make_khasra_no(rng: random.Random) -> str:
    """Generate a valid regional khasra identifier."""
    rect = rng.randint(1, 180)
    killa = rng.randint(1, 25)
    if rng.random() < 0.35:
        sub = rng.randint(1, 4)
        return f"{rect}/{killa}/{sub}"
    return f"{rect}/{killa}"


def make_khewat_no(rng: random.Random) -> str:
    """Generate a valid regional khewat identifier."""
    base = rng.randint(10, 999)
    if rng.random() < 0.25:
        return f"{base}/{rng.randint(1, 9)}"
    return str(base)


def make_parcel_areas(rng: random.Random, num_parcels: int) -> tuple[float, list[float]]:
    """Generate parcel areas and their exact total rounded to 2 decimals."""
    parcels = [round(rng.uniform(1.5, 16.0), 2) for _ in range(num_parcels)]
    total = round(sum(parcels), 2)
    return total, parcels


def make_chronological_dates(rng: random.Random) -> tuple[date, date, date]:
    """Generate strictly ordered acquisition -> mutation -> deed dates in the past."""
    acq = date(rng.randint(2012, 2019), rng.randint(1, 12), rng.randint(1, 28))
    mut = acq + timedelta(days=rng.randint(45, 700))
    deed = mut + timedelta(days=rng.randint(60, 900))
    cap = date(2026, 6, 1)
    if deed > cap:
        deed = cap - timedelta(days=rng.randint(5, 60))
        mut = min(mut, deed - timedelta(days=15))
        acq = min(acq, mut - timedelta(days=15))
    return acq, mut, deed
