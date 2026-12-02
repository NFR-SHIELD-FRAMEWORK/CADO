"""Check compliance.ttl and shapes.ttl: no T-Box individuals, SHACL on good and bad A-Boxes,
OWL RL inheritance and the clashes left to the reasoner.

Usage: python tests/check_compliance.py [ontology_files directory]
Requirements: pip install -r tests/requirements.txt
"""
import sys
from pathlib import Path

import owlrl
from pyshacl import validate
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from cases import BAD_OWL, BAD_SHACL, GOOD, PREFIXES

base = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "ontology_files"
CADO = Namespace("http://www.semanticweb.org/container-ontologies/2024/")
CMP = Namespace("https://nfr-shield-framework.github.io/ontology/compliance/")
ERR = Namespace("http://www.daml.org/2002/03/agents/agent-ont#")
SH_MSG = URIRef("http://www.w3.org/ns/shacl#resultMessage")


def tbox_and_abox(extra: str) -> Graph:
    g = Graph()
    g.parse(base / "tbox/entity.ttl")
    g.parse(base / "tbox/compliance.ttl")
    g.parse(base / "abox/instances_microservice.ttl")
    g.parse(data=extra, format="turtle")
    return g


def reason(g: Graph) -> list[str]:
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics, axiomatic_triples=False, datatype_axioms=False).expand(g)
    return [str(o) for o in g.objects(None, ERR.error)]


failures = 0

tbox = Graph().parse(base / "tbox/compliance.ttl")
individuals = set(tbox.subjects(RDF.type, OWL.NamedIndividual))
typed_by_module_class = {s for s, o in tbox.subject_objects(RDF.type) if str(o).startswith(str(CMP))}
print(f"T-Box individuals: {len(individuals | typed_by_module_class)}")
failures += bool(individuals | typed_by_module_class)
standards = sorted(c for c in tbox.subjects(CMP.repository_key, None)
                   if (c, RDFS.subClassOf, CMP.minimum_severity) not in tbox)
print(f"standard classes with a repository key: {len(standards)}")
failures += len(standards) != 14

shapes = Graph().parse(base / "tbox/shapes.ttl")
conforms, _, text = validate(tbox_and_abox(GOOD), shacl_graph=shapes, inference="none")
print(f"\ngood A-Box: conforms={conforms}")
if not conforms:
    failures += 1
    print(text)

for name, body in BAD_SHACL.items():
    conforms, report, _ = validate(tbox_and_abox(PREFIXES + body), shacl_graph=shapes, inference="none")
    failures += conforms
    print(f"SHACL rejects '{name}': {not conforms}")
    for m in sorted({str(m) for m in report.objects(None, SH_MSG)}):
        print(f"      {m[:150]}")

for name, body in BAD_OWL.items():
    conforms, _, _ = validate(tbox_and_abox(PREFIXES + body), shacl_graph=shapes, inference="none")
    errors = reason(tbox_and_abox(PREFIXES + body))
    failures += not errors
    print(f"'{name}': passes SHACL={conforms}, reasoner finds a clash={bool(errors)}")

g = tbox_and_abox(GOOD)
errors = reason(g)
print(f"\nOWL RL errors on the good A-Box: {errors or 'none'}")
failures += bool(errors)

key = {c: str(k) for c, k in g.subject_objects(CMP.repository_key)}
severity_classes = {c for c in g.subjects(RDFS.subClassOf, CMP.minimum_severity) if c in key}


def requirements_of(unit):
    out = set()
    for req in g.objects(unit, CMP.hasComplianceRequirement):
        types = set(g.objects(req, RDF.type))
        sev = [key[t] for t in types & severity_classes]
        for t in types:
            if t in key and t not in severity_classes:
                out.add(key[t] + (f" ≥ {sev[0]}" if sev else ""))
    return sorted(out)


expected = {
    "Api_Pod": ["nsa-cisa ≥ high", "pss-baseline", "pss-restricted", "soc2 ≥ medium"],
    "Cache_Pod": ["custom", "nsa-cisa ≥ high"],
    "Edge_Pod": ["nsa-cisa ≥ high"],
    "Api_Container": ["pci-dss"],
    "Cache_Container": [],
}
for unit, want in expected.items():
    got = requirements_of(CADO[unit])
    print(f"   {unit}: {got}")
    if got != want:
        failures += 1
        print(f"   MISMATCH, expected {want}")

wordpress = Graph()
for f in ("tbox/entity.ttl", "tbox/compliance.ttl", "abox/instances.ttl"):
    wordpress.parse(base / f)
conforms, _, text = validate(wordpress, shacl_graph=shapes, inference="none")
print(f"\nWordPress example passes the shapes: {conforms}")
if not conforms:
    failures += 1
    print(text)

query = (base.parent / "queries/compliance-matrix.rq").read_text()
print("\ncompliance matrix (CADO/queries/compliance-matrix.rq):")
rows = list(g.query(query))
for r in rows:
    print(f"   {r.kind!s:9} {r.namespace or '-'!s:5} {r.label!s:15} {r.name or '-'!s:17} {r.standard!s:15} {r.minSeverity or '-'}")
failures += len(rows) != 9

print(f"\nFAILURES: {failures}")
sys.exit(1 if failures else 0)
