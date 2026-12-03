from __future__ import annotations

from datetime import date

from app.agents.validation import ValidationAgent
from app.mcp_server.server import tool_fuzzy_name_match, tool_legal_rag_search, tool_unit_converter
from app.schemas.land_record import Field, LandRecord, OwnerShare, absent_field
from app.tools.legal_rag import legal_rag_search
from app.tools.record_lookup import InMemoryRecordStore


def _make_sale_deed(seller_name: str) -> LandRecord:
    return LandRecord(
        doc_type="sale_deed",
        state=Field[str](value="Punjab (Sample)", confidence=0.98),
        district=Field[str](value="Suryapur", confidence=0.98),
        tehsil=Field[str](value="Tejpur", confidence=0.98),
        village=Field[str](value="Rampura", confidence=0.98),
        khasra_no=Field[str](value="64/8", confidence=0.98),
        khewat_no=Field[str](value="418", confidence=0.98),
        total_area=Field[float](value=4.0, confidence=0.98),
        area_unit=Field[str](value="kanal", confidence=0.98),
        area_sqm=Field[float](value=2023.43, confidence=0.98),
        owners=[
            OwnerShare(
                name_raw=Field[str](value="Simran Gill", confidence=0.95),
                name_en=Field[str](value="Simran Gill", confidence=0.95),
                father_or_spouse=Field[str](value="Harpreet Gill", confidence=0.95),
                share_num=Field[int](value=1, confidence=0.95),
                share_den=Field[int](value=1, confidence=0.95),
            )
        ],
        mutation_no=absent_field(),
        mutation_date=absent_field(),
        seller=Field[str](value=seller_name, confidence=0.95),
        buyer=Field[str](value="Simran Gill", confidence=0.95),
        deed_date=Field[date](value=date(2023, 5, 10), confidence=0.98),
        acquisition_date=Field[date](value=date(2020, 1, 15), confidence=0.98),
    )


def test_legal_rag_retrieves_citations() -> None:
    """Verify legal_rag_search returns cited passages for mutation and sale deed queries."""
    passages = legal_rag_search("seller must match owner of record sale deed", top_k=2)
    assert len(passages) >= 1
    assert passages[0].source.endswith(".md")
    assert passages[0].score > 0.0


def test_validation_agent_cross_doc_and_r10() -> None:
    """Verify R05 chain break and R10 RAG citation are produced by ValidationAgent."""
    prior_jamabandi = _make_sale_deed("Aarav Sharma").model_copy(
        update={
            "doc_type": "jamabandi",
            "owners": [
                OwnerShare(
                    name_raw=Field[str](value="Aarav Sharma", confidence=0.98),
                    name_en=Field[str](value="Aarav Sharma", confidence=0.98),
                    father_or_spouse=Field[str](value="Prakash Sharma", confidence=0.98),
                    share_num=Field[int](value=1, confidence=0.98),
                    share_den=Field[int](value=1, confidence=0.98),
                )
            ],
        }
    )
    store = InMemoryRecordStore()
    store.add(prior_jamabandi, chain_id="chain_0001")
    related = store.lookup(chain_id="chain_0001")

    bad_deed = _make_sale_deed("Impostor Verma")
    agent = ValidationAgent(reference_date=date(2026, 12, 31))
    issues = agent.validate(bad_deed, related_records=related)
    assert any(iss.rule_id == "R05" for iss in issues)
    assert any(iss.rule_id == "R10" and iss.source_citation is not None for iss in issues)


def test_mcp_tools_callable() -> None:
    """Verify FastMCP tool wrappers execute deterministically."""
    assert tool_unit_converter(1.0, "kanal") > 500.0
    match = tool_fuzzy_name_match("Aarav Sharma", "Aarav Sharma")
    assert match["matched"] is True
    rag = tool_legal_rag_search("jamabandi share sum", top_k=1)
    assert len(rag) == 1
