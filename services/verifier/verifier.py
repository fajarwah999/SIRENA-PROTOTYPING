from services.tools.catalog_tools import CATALOG
MAX_RETRY = 2

def verify(draft, catalog=None):
    """Kembalikan buku pada draft yang tidak cocok dengan katalog (RB-02)."""
    catalog = CATALOG if catalog is None else catalog
    bad = []
    for d in draft:
        c = catalog.get(d["biblio_id"])
        if not c or c["call_number"] != d["call_number"] or c.get("title", d.get("title")) != d.get("title"):
            bad.append(d)
    return bad
