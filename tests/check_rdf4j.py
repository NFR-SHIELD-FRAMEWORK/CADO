"""Check shapes.ttl in RDF4J's SHACL engine (ShaclSail) on the cases of check_compliance.py.

RDF4J ignores SHACL features it does not support without telling the client, so the shapes
must give here the same answers as with pySHACL. The script creates a throwaway in-memory
repository with SHACL validation, loads entity.ttl, compliance.ttl and the shapes the way
scripts/load_tbox.py does, then writes each A-Box case into one graph and records whether
RDF4J accepts or rejects it. Each case is also validated with pySHACL, and the two answers
are compared. The repository is deleted at the end.

Usage: RDF4J_URL=http://localhost:8080/rdf4j-server python tests/check_rdf4j.py
Requirements: pip install -r tests/requirements.txt
"""
import os
import sys
import uuid
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, URIRef

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "scripts"))

from cases import BAD_OWL, BAD_SHACL, GOOD, PREFIXES  # noqa: E402
from load_tbox import SAIL_TYPES, SHAPE_GRAPH, Rdf4jClient, combined_turtle, read_ontology  # noqa: E402

URL = os.environ.get("RDF4J_URL", "http://localhost:8080/rdf4j-server").rstrip("/")
REPO = f"shacl-check-{uuid.uuid4().hex[:8]}"
ABOX_GRAPH = "urn:example:architect"
SH_MSG = URIRef("http://www.w3.org/ns/shacl#resultMessage")
tbox_dir = root / "ontology_files/tbox"
abox_dir = root / "ontology_files/abox"

tbox_files = [read_ontology(tbox_dir / name) for name in ("entity.ttl", "compliance.ttl")]
shapes_file = read_ontology(tbox_dir / "shapes.ttl")
shapes = Graph().parse(shapes_file.path)


def abox(example: str, extra: str = "") -> Graph:
    g = Graph().parse(abox_dir / example)
    if extra:
        g.parse(data=extra, format="turtle")
    return g


def pyshacl_messages(a: Graph) -> list[str] | None:
    """None if pySHACL accepts the A-Box with the T-Box, else its result messages."""
    data = Graph()
    for f in tbox_files:
        data.parse(f.path)
    data += a
    conforms, report, _ = validate(data, shacl_graph=shapes, inference="none")
    return None if conforms else sorted({str(m)[:120] for m in report.objects(None, SH_MSG)})


client = Rdf4jClient(URL)


def rdf4j_messages(a: Graph) -> list[str] | None:
    """None if RDF4J accepts the A-Box, else the lines of its validation report."""
    try:
        client.replace_graph(REPO, ABOX_GRAPH, a.serialize(format="turtle").encode("utf-8"), "the A-Box")
    except RuntimeError as exc:
        if "rejected by SHACL validation" not in str(exc):
            raise
        return [line.strip()[:160] for line in str(exc).splitlines()[1:]]
    client.session.delete(f"{URL}/repositories/{REPO}/rdf-graphs/service", params={"graph": ABOX_GRAPH},
                          timeout=60).raise_for_status()
    return None


cases = [("shop A-Box with requirements", abox("instances_microservice.ttl", GOOD), True),
         ("WordPress example", abox("instances.ttl"), True)]
cases += [(name, abox("instances_microservice.ttl", PREFIXES + body), False) for name, body in BAD_SHACL.items()]
cases += [(f"{name} (left to the reasoner)", abox("instances_microservice.ttl", PREFIXES + body), True)
          for name, body in BAD_OWL.items()]

client.wait_until_up(60)
print(f"RDF4J at {URL}, version {client.session.get(f'{URL}/protocol', timeout=10).text.strip()} of the protocol")
client.create_repository(REPO, SAIL_TYPES["memory"], shacl=True)
failures = 0
try:
    for f in tbox_files:
        client.replace_graph(REPO, f.iri, f.path.read_bytes(), f.path.name)
    client.replace_graph(REPO, SHAPE_GRAPH, combined_turtle([shapes_file]), "the shapes")
    print(f"repository {REPO}: {client.size(REPO)} T-Box statements, shapes loaded\n")

    for name, a, should_pass in cases:
        ours, theirs = rdf4j_messages(a), pyshacl_messages(a)
        same = (ours is None) == (theirs is None)
        right = (ours is None) == should_pass
        failures += not (same and right)
        verdict = "accepts" if ours is None else "rejects"
        flag = "" if same and right else "   <-- MISMATCH" + ("" if same else " with pySHACL")
        print(f"RDF4J {verdict} '{name}'{flag}")
        for line in ours or []:
            print(f"      rdf4j:   {line}")
        if not same:
            for line in theirs or ["(accepts)"]:
                print(f"      pyshacl: {line}")
finally:
    client.session.delete(f"{URL}/repositories/{REPO}", timeout=60)

print(f"\nFAILURES: {failures}")
sys.exit(1 if failures else 0)
